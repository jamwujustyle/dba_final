CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    email TEXT NOT NULL UNIQUE CHECK (email = lower(trim(email)) AND email <> ''),
    role TEXT NOT NULL CHECK (role IN ('student', 'staff')),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    password_hash TEXT,
    CHECK ((role = 'student' AND password_hash IS NULL)
        OR (role = 'staff' AND password_hash IS NOT NULL AND password_hash <> ''))
);

CREATE TABLE categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (trim(name) <> '')
);

CREATE TABLE equipment (
    id INTEGER PRIMARY KEY,
    asset_tag TEXT NOT NULL UNIQUE CHECK (asset_tag = upper(trim(asset_tag)) AND asset_tag <> ''),
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    condition TEXT NOT NULL CHECK (condition IN ('Serviceable', 'Maintenance', 'Retired'))
);

CREATE TABLE loans (
    id INTEGER PRIMARY KEY,
    equipment_id INTEGER NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    borrower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    issuer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    checked_out_at TIMESTAMP NOT NULL,
    due_at TIMESTAMP NOT NULL CHECK (due_at >= checked_out_at),
    returned_at TIMESTAMP CHECK (returned_at >= checked_out_at),
    CHECK (borrower_id <> issuer_id)
);

CREATE UNIQUE INDEX one_open_loan_per_item ON loans(equipment_id)
    WHERE returned_at IS NULL;
CREATE INDEX borrower_history ON loans(borrower_id, checked_out_at);

CREATE VIEW inventory AS
SELECT e.id, e.asset_tag, e.name, e.category_id, c.name AS category, e.condition,
       l.id AS loan_id, u.name AS borrower, l.due_at,
       CASE WHEN l.id IS NOT NULL THEN 'On loan'
            WHEN e.condition = 'Serviceable' THEN 'Available'
            ELSE e.condition END AS status
FROM equipment e
JOIN categories c ON c.id = e.category_id
LEFT JOIN loans l ON l.equipment_id = e.id AND l.returned_at IS NULL
LEFT JOIN users u ON u.id = l.borrower_id;

CREATE VIEW loan_details AS
SELECT l.*, e.asset_tag, e.name AS equipment_name, b.name AS borrower, s.name AS issuer
FROM loans l JOIN equipment e ON e.id = l.equipment_id
JOIN users b ON b.id = l.borrower_id JOIN users s ON s.id = l.issuer_id;

CREATE VIEW category_totals AS
SELECT c.id, c.name, COUNT(l.id) AS loan_count
FROM categories c LEFT JOIN equipment e ON e.category_id = c.id
LEFT JOIN loans l ON l.equipment_id = e.id
GROUP BY c.id, c.name;
