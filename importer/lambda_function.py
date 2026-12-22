import csv, io, os, ssl, boto3
from datetime import date
from urllib.parse import unquote_plus
import pg8000.native

s3 = boto3.client("s3")

def lambda_handler(event, context):
    rec = event["Records"][0]["s3"]
    key = unquote_plus(rec["object"]["key"])
    body = s3.get_object(Bucket=rec["bucket"]["name"], Key=key)["Body"].read()
    rows = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    db = pg8000.native.Connection("postgres", host=os.environ["DB_HOST"],
        password=os.environ["DB_PASSWORD"], database="pharmacy", ssl_context=ctx)
    good = bad = 0
    try:
        db.run("BEGIN")
        for line, r in enumerate(rows, start=2):
            try:
                name = r["medicine"].strip()
                qty = int(r["quantity"])
                is_stock = "batch_number" in r
                day = date.fromisoformat(r["expiry_date" if is_stock else "sold_on"].strip())
                batch = r["batch_number"].strip() if is_stock else None
                if not name or qty < 0 or batch == "":
                    raise ValueError("empty or negative value")
            except Exception as e:
                print(f"Skipped line {line}: {e!r}")
                bad += 1
                continue
            mid = db.run("INSERT INTO medicines (name) VALUES (:n) "
                "ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id", n=name)[0][0]
            if is_stock:
                db.run("INSERT INTO batches (medicine_id, batch_number, quantity, expiry_date) "
                    "VALUES (:m, :b, :q, :d) ON CONFLICT (medicine_id, batch_number) "
                    "DO UPDATE SET quantity = :q, expiry_date = :d", m=mid, b=batch, q=qty, d=day)
            else:
                db.run("INSERT INTO sales (medicine_id, quantity, sold_on) VALUES (:m, :q, :d) "
                    "ON CONFLICT (medicine_id, sold_on) DO UPDATE SET quantity = :q", m=mid, q=qty, d=day)
            good += 1
        db.run("COMMIT")
    finally:
        db.close()
    print(f"{key}: imported {good}, skipped {bad}")
