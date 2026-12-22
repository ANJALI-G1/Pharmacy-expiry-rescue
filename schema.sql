CREATE TABLE medicines (id SERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE batches (id SERIAL PRIMARY KEY, medicine_id INT NOT NULL REFERENCES medicines(id),
  batch_number TEXT NOT NULL, quantity INT NOT NULL CHECK (quantity >= 0),
  expiry_date DATE NOT NULL, UNIQUE (medicine_id, batch_number));
CREATE TABLE sales (id SERIAL PRIMARY KEY, medicine_id INT NOT NULL REFERENCES medicines(id),
  quantity INT NOT NULL CHECK (quantity >= 0), sold_on DATE NOT NULL, UNIQUE (medicine_id, sold_on));
