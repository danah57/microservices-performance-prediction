-- Products, orders and the first catalogue.
CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'USD'
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_name TEXT NOT NULL,
    email TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    total NUMERIC(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- unit_price is stored because product prices can change after an order is placed.
CREATE TABLE order_items (
    order_id UUID NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products (id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL,
    PRIMARY KEY (order_id, product_id)
);

INSERT INTO products (id, name, category, description, price) VALUES
    (1, 'Canvas backpack', 'Carry', 'Water-resistant canvas with a padded sleeve that fits a 15-inch laptop.', 49.90),
    (2, 'Steel water bottle', 'Carry', 'Double-walled steel. Keeps 750 ml cold for a day or hot for half of one.', 19.99),
    (3, 'Desk lamp', 'Home', 'Adjustable arm, three brightness levels and USB power.', 34.50),
    (4, 'Wireless mouse', 'Desk', 'Quiet buttons and a battery that lasts about a year.', 24.00),
    (5, 'Notebook set', 'Desk', 'Three A5 notebooks with dotted pages that lie flat.', 12.75),
    (6, 'Travel mug', 'Carry', 'A 400 ml mug with a leak-proof lid that opens one-handed.', 16.40),
    (7, 'Headphones', 'Desk', 'Over-ear and foldable, with 30 hours of playback per charge.', 79.00),
    (8, 'Potted plant', 'Home', 'A low-light snake plant in a clay pot. Water it every two weeks.', 22.30);
