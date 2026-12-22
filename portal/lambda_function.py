import os, ssl, json, time, hmac, boto3
from botocore.config import Config
import pg8000.native

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pharmacy Expiry Rescue</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f7f5;color:#14302a;font:16px/1.5 'Atkinson Hyperlegible',system-ui,sans-serif}
header{background:#0f5c4a;color:#fff;padding:28px 16px 72px}
.wrap{max-width:960px;margin:auto}
h1{margin:0;font-size:2rem}
header p{margin:4px 0 0;color:#cfe8df}
main{max-width:992px;margin:-48px auto 32px;padding:0 16px}
.panel{background:#fff;border:1px solid #d5e3de;border-radius:12px;padding:16px;margin-bottom:16px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input{font:inherit;padding:9px;border:1px solid #9db8b0;border-radius:8px;max-width:100%}
button{font:inherit;font-weight:700;padding:10px 16px;border-radius:8px;border:2px solid #0f5c4a;background:#0f5c4a;color:#fff;cursor:pointer}
button.alt{background:#fff;color:#0f5c4a}
button:disabled{opacity:.5;cursor:wait}
button:focus-visible,input:focus-visible{outline:3px solid #e0a100;outline-offset:2px}
#msg{min-height:24px;margin:8px 0 0}
#sum{font-size:1.35rem;margin:0}
.item{display:grid;grid-template-columns:1fr 2fr 130px;gap:16px;align-items:center;padding:14px 0;border-top:1px solid #e3ece9}
.item small{display:block;color:#557069}
.track{height:18px;border-radius:4px;background:#2e9477;overflow:hidden;display:flex;justify-content:flex-end}
.left{height:100%;background:repeating-linear-gradient(45deg,#c62f3b 0 6px,#e46a73 6px 12px)}
.num{text-align:right;font-weight:700}
.risk .num{color:#b3202d}
@media(max-width:600px){.item{grid-template-columns:1fr;gap:6px}.num{text-align:left}}
</style></head><body>
<header><div class="wrap"><h1>Pharmacy Expiry Rescue</h1>
<p>See which batches may expire before they sell, while there is still time to act.</p></div></header>
<main>
<section class="panel">
<div class="bar"><input id="key" type="password" placeholder="Access key" aria-label="Access key">
<button id="go">Show stock</button></div>
<div class="bar" style="margin-top:12px"><input id="file" type="file" accept=".csv" aria-label="CSV file">
<button class="alt" id="up">Upload CSV</button><button class="alt" id="mail">Send email alert</button></div>
<p id="msg" role="status"></p>
</section>
<section class="panel"><p id="sum">Enter your access key to see the stock.</p>
<p>Green is expected to sell before expiry. Red stripes are likely to be left over, based on the last 30 days of sales.</p>
<div id="list"></div></section>
</main>
<script>
const $=id=>document.getElementById(id);
const say=t=>$('msg').textContent=t;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
async function api(action){const r=await fetch('/',{method:'POST',headers:{'x-key':$('key').value},body:JSON.stringify({action})});
if(r.status===401)throw Error('That access key is not correct.');if(!r.ok)throw Error('Request failed ('+r.status+'). Try again.');return r.json()}
async function load(){const d=await api('list');d.sort((a,b)=>(b[4]>0)-(a[4]>0));
$('list').replaceChildren();let risk=0,units=0;
for(const [name,batch,qty,exp,left] of d){if(left>0){risk++;units+=left}
const days=Math.round((new Date(exp)-new Date(new Date().toISOString().slice(0,10)))/864e5);
const item=el('div',left>0?'item risk':'item');
const who=el('div');who.append(el('strong','',name),el('small','','Batch '+batch+', '+qty+' in stock'),
el('small','',days<0?'Expired on '+exp:'Expires '+exp+' ('+days+' days)'));
const track=el('div','track');const red=el('div','left');red.style.width=(qty?Math.min(100,left/qty*100):0)+'%';track.append(red);
item.append(who,track,el('div','num',left>0?left+' may be unsold':'On track'));$('list').append(item)}
$('sum').textContent=!d.length?'No stock yet. Upload a CSV to begin.':risk?risk+' of '+d.length+' batches at risk, about '+units+' units':'All '+d.length+' batches are on track';
say('Stock updated.')}
function run(btn,fn){btn.onclick=async()=>{btn.disabled=true;say('Working...');try{await fn()}catch(e){say(e.message)}btn.disabled=false}}
run($('go'),load);
run($('up'),async()=>{const f=$('file').files[0];if(!f)return say('Choose a CSV file first.');
const d=await api('upload');const r=await fetch(d.url,{method:'PUT',body:f});if(!r.ok)throw Error('Upload failed. Try again.');
say('Uploaded. Importing...');await new Promise(done=>setTimeout(done,6000));await load()});
run($('mail'),async()=>{const d=await api('alert');say(d.sent?'Email alert sent for '+d.sent+' batches.':'Nothing at risk, so no email was sent.')});
$('key').onkeydown=e=>{if(e.key==='Enter')$('go').click()};
</script></body></html>"""

SQL = """
SELECT m.name, b.batch_number, b.quantity, b.expiry_date::text,
  GREATEST(CEIL(b.quantity - COALESCE(s.total,0)/30.0 * GREATEST(b.expiry_date - CURRENT_DATE, 0)), 0)::int
FROM batches b JOIN medicines m ON m.id = b.medicine_id
LEFT JOIN (SELECT medicine_id, SUM(quantity) AS total FROM sales
  WHERE sold_on >= CURRENT_DATE - 30 AND sold_on < CURRENT_DATE
  GROUP BY medicine_id) s ON s.medicine_id = b.medicine_id
ORDER BY b.expiry_date
"""

def stock():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    db = pg8000.native.Connection("postgres", host=os.environ["DB_HOST"],
        password=os.environ["DB_PASSWORD"], database="pharmacy", ssl_context=ctx)
    try:
        return db.run(SQL)
    finally:
        db.close()

def send_alert():
    lines = [f"{r[0]} batch {r[1]}: about {r[4]} units may be unsold by {r[3]}" for r in stock() if r[4] > 0]
    if lines:
        boto3.client("sns").publish(TopicArn=os.environ["TOPIC_ARN"],
            Subject="Pharmacy expiry alert", Message=chr(10).join(lines))
    return {"sent": len(lines)}

def reply(body, kind="application/json", code=200):
    return {"statusCode": code, "headers": {"content-type": kind}, "body": body}

def lambda_handler(event, context):
    if "requestContext" not in event:
        return send_alert()
    if event["requestContext"]["http"]["method"] == "GET":
        return reply(PAGE, "text/html")
    if not hmac.compare_digest(event["headers"].get("x-key", "").encode(), os.environ["ACCESS_KEY"].encode()):
        return reply("{}", code=401)
    action = json.loads(event["body"])["action"]
    if action == "upload":
        s3 = boto3.client("s3", region_name="ap-southeast-2",
            endpoint_url="https://s3.ap-southeast-2.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
        url = s3.generate_presigned_url("put_object", ExpiresIn=300,
            Params={"Bucket": "pharmacy-uploads-ag", "Key": f"uploads/{int(time.time())}.csv"})
        return reply(json.dumps({"url": url}))
    return reply(json.dumps(send_alert() if action == "alert" else stock()))
