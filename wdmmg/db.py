"""Load categorised transactions into SQLite and run the named insight queries."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def load_queries() -> dict[str, str]:
    text = (SQL_DIR / "insights.sql").read_text()
    blocks = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    return {blocks[i]: blocks[i + 1].strip() for i in range(1, len(blocks), 2)}


QUERIES = load_queries()


def build_db(df: pd.DataFrame, path: str = ":memory:") -> sqlite3.Connection:
    con = sqlite3.connect(path, check_same_thread=False)
    con.executescript((SQL_DIR / "schema.sql").read_text())
    rows = pd.DataFrame({
        "txn_date": df["date"].dt.strftime("%Y-%m-%d"),
        "month": df["date"].dt.strftime("%Y-%m"),
        "description": df["description"],
        "merchant": df["merchant"],
        "category": df["category"],
        "amount": df["amount"].astype(float),
        "direction": df["direction"],
        "confidence": df["confidence"],
    })
    rows.to_sql("transactions", con, if_exists="append", index=False)
    con.commit()
    return con


def run(con: sqlite3.Connection, name: str) -> pd.DataFrame:
    return pd.read_sql_query(QUERIES[name], con)


def run_all(con: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    return {name: run(con, name) for name in QUERIES}
