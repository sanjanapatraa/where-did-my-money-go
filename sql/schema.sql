-- Relational model. Every insight on the dashboard is a query over these tables.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS statements (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    filename     TEXT    NOT NULL,
    sha256       TEXT    NOT NULL,
    currency     TEXT    NOT NULL DEFAULT 'INR',
    uploaded_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    n_rows       INTEGER NOT NULL,
    UNIQUE (sha256)
);

CREATE TABLE IF NOT EXISTS categories (
    name      TEXT PRIMARY KEY,
    is_spend  INTEGER NOT NULL CHECK (is_spend IN (0, 1)),   -- money consumed (1) vs moved/earned (0)
    is_inflow INTEGER NOT NULL CHECK (is_inflow IN (0, 1))
);

CREATE TABLE IF NOT EXISTS transactions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id  INTEGER NOT NULL REFERENCES statements(id) ON DELETE CASCADE,
    txn_date      TEXT    NOT NULL,              -- ISO yyyy-mm-dd
    month         TEXT    NOT NULL,              -- yyyy-mm
    description   TEXT    NOT NULL,
    merchant      TEXT    NOT NULL,
    category      TEXT    NOT NULL REFERENCES categories(name),
    amount        REAL    NOT NULL CHECK (amount > 0),
    direction     TEXT    NOT NULL CHECK (direction IN ('debit', 'credit')),
    confidence    REAL    CHECK (confidence BETWEEN 0 AND 1),
    label_source  TEXT    NOT NULL DEFAULT 'model'
);
CREATE INDEX IF NOT EXISTS idx_txn_stmt_month ON transactions(statement_id, month);
CREATE INDEX IF NOT EXISTS idx_txn_category   ON transactions(statement_id, category);
CREATE INDEX IF NOT EXISTS idx_txn_merchant   ON transactions(statement_id, merchant);

-- User teaching: "transactions from this merchant are always <category>".
CREATE TABLE IF NOT EXISTS corrections (
    merchant_key  TEXT PRIMARY KEY,
    category      TEXT NOT NULL REFERENCES categories(name),
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Spend-only view used by most insight queries.
CREATE VIEW IF NOT EXISTS spend AS
SELECT t.* FROM transactions t JOIN categories c ON c.name = t.category
WHERE t.direction = 'debit' AND c.is_spend = 1;
