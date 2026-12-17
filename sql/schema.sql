DROP TABLE IF EXISTS transactions;
CREATE TABLE transactions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    txn_date     TEXT    NOT NULL,              -- ISO yyyy-mm-dd
    month        TEXT    NOT NULL,              -- yyyy-mm, for grouping
    description  TEXT    NOT NULL,
    merchant     TEXT,
    category     TEXT    NOT NULL,
    amount       REAL    NOT NULL CHECK (amount > 0),
    direction    TEXT    NOT NULL CHECK (direction IN ('debit', 'credit')),
    confidence   REAL
);
CREATE INDEX idx_txn_month    ON transactions(month);
CREATE INDEX idx_txn_category ON transactions(category);
CREATE INDEX idx_txn_merchant ON transactions(merchant);
