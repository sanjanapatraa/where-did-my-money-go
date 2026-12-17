"""SQLite data layer: schema, statement ingestion, corrections and the named insight queries.

All SQL is parameterised. By default each app session gets a private in-memory database, so uploaded
statements never touch disk (privacy by design); set WDMMG_DB=path/to/file.db to persist locally.
"""
from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

import pandas as pd

from .datasets import INFLOW, SPEND, TAXONOMY

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def load_queries() -> dict[str, str]:
    text = (SQL_DIR / "insights.sql").read_text()
    blocks = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return {blocks[i]: blocks[i + 1].strip() for i in range(1, len(blocks), 2)}


QUERIES = load_queries()


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or os.environ.get("WDMMG_DB", ":memory:")
        self.con = sqlite3.connect(self.path, check_same_thread=False)
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript((SQL_DIR / "schema.sql").read_text())
        self.con.executemany(
            "INSERT OR IGNORE INTO categories(name, is_spend, is_inflow) VALUES (?, ?, ?)",
            [(c, int(c in SPEND), int(c in INFLOW)) for c in TAXONOMY])
        self.con.commit()

    # ---------------------------------------------------------------- statements
    def add_statement(self, txns: pd.DataFrame, filename: str, sha256: str, currency: str) -> int:
        row = self.con.execute("SELECT id FROM statements WHERE sha256 = ?", (sha256,)).fetchone()
        if row:  # same file uploaded again: replace its transactions (labels may have changed)
            sid = row[0]
            self.con.execute("DELETE FROM transactions WHERE statement_id = ?", (sid,))
            self.con.execute("UPDATE statements SET n_rows = ?, currency = ? WHERE id = ?", (len(txns), currency, sid))
        else:
            cur = self.con.execute("INSERT INTO statements(filename, sha256, currency, n_rows) VALUES (?, ?, ?, ?)",
                                   (filename, sha256, currency, len(txns)))
            sid = cur.lastrowid
        rows = zip([sid] * len(txns), txns["date"].dt.strftime("%Y-%m-%d"), txns["date"].dt.strftime("%Y-%m"),
                   txns["description"], txns["merchant"], txns["category"], txns["amount"].astype(float),
                   txns["direction"], txns["confidence"].astype(float), txns["label_source"])
        self.con.executemany(
            "INSERT INTO transactions(statement_id, txn_date, month, description, merchant, category, amount,"
            " direction, confidence, label_source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        self.con.commit()
        return sid

    def delete_statement(self, sid: int) -> None:
        self.con.execute("DELETE FROM statements WHERE id = ?", (sid,))
        self.con.commit()

    # ---------------------------------------------------------------- corrections
    def add_correction(self, merchant_key: str, category: str) -> None:
        if category not in TAXONOMY:
            raise ValueError(f"Unknown category {category!r}")
        self.con.execute("INSERT INTO corrections(merchant_key, category) VALUES (?, ?) "
                         "ON CONFLICT(merchant_key) DO UPDATE SET category = excluded.category, "
                         "created_at = datetime('now')", (merchant_key, category))
        self.con.commit()

    def corrections(self) -> dict[str, str]:
        return dict(self.con.execute("SELECT merchant_key, category FROM corrections").fetchall())

    def clear_corrections(self) -> None:
        self.con.execute("DELETE FROM corrections")
        self.con.commit()

    # ---------------------------------------------------------------- insights
    def run(self, name: str, sid: int) -> pd.DataFrame:
        return pd.read_sql_query(QUERIES[name], self.con, params={"sid": sid})

    def run_all(self, sid: int) -> dict[str, pd.DataFrame]:
        return {name: self.run(name, sid) for name in QUERIES}
