"""Load, harmonise and validate the public labelled transaction datasets.

Sources (all MIT licensed, documented in DATA.md):
  * upi_narrations_*      rc-mathew/upi-transaction-narrations-synthetic (Hugging Face)
                          24,000 Indian bank/UPI narrations (generated) + 217 hand-labelled test rows
  * indian_txn_categorization.csv   Sumeetgpt/indian-transaction-categorization-synthetic (970 rows)
  * us_bank_txn_v2.csv    DoDataThings/us-bank-transaction-categories-v2 (68,000 US narrations)

Every source is mapped onto one 20-class Indian taxonomy (the UPI dataset's own labels).
Rows whose source label has no unambiguous target are dropped, not guessed.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"

TAXONOMY = [
    "Food & dining", "Groceries", "Shopping", "Travel & transport", "Bills & utilities",
    "Entertainment & subscriptions", "Health", "Rent", "Insurance", "Loan EMI", "Credit card payment",
    "Investments", "Cash withdrawal", "Bank charges & penalties", "Transfer out", "Transfer in",
    "Salary", "Refund & cashback", "Interest & dividend", "Other",
]
# Categories that count as "spending" on the dashboard (money consumed, not moved).
SPEND = ["Food & dining", "Groceries", "Shopping", "Travel & transport", "Bills & utilities",
         "Entertainment & subscriptions", "Health", "Rent", "Insurance", "Bank charges & penalties",
         "Cash withdrawal", "Other"]
INFLOW = ["Salary", "Refund & cashback", "Interest & dividend", "Transfer in"]

US_MAP = {
    "Restaurants": "Food & dining", "Groceries": "Groceries", "Shopping": "Shopping",
    "Transportation": "Travel & transport", "Travel": "Travel & transport",
    "Entertainment": "Entertainment & subscriptions", "Subscription": "Entertainment & subscriptions",
    "Utilities": "Bills & utilities", "Healthcare": "Health", "Insurance": "Insurance",
    "Mortgage": "Loan EMI", "Rent": "Rent", "Fees": "Bank charges & penalties", "Income": "Salary",
    # Education, Personal Care: no matching class.  Transfer: split by sign below.
}
SUMEET_MAP = {
    "Groceries": "Groceries", "Eating Out": "Food & dining", "Loan Payment": "Loan EMI",
    "Rent & Mortgage": "Rent", "ATM & Cash": "Cash withdrawal", "Medicine & Pharmacy": "Health",
    "Hospital & Medical": "Health", "Transportation & Gas": "Travel & transport", "Travel": "Travel & transport",
    "Shopping & Clothing": "Shopping", "Insurance": "Insurance", "Utilities": "Bills & utilities",
    "Investments & Savings Transfer": "Investments", "Entertainment & Subscriptions": "Entertainment & subscriptions",
    "Salary": "Salary",
    # Income & Deposits, Internal Transfer, Fees & Interest, Education, Personal Care, Kids Activities:
    # ambiguous against the target taxonomy, dropped.
}


def model_text(direction: str | pd.Series, narration: str | pd.Series):
    """The exact string the classifier sees: a direction token followed by the narration."""
    return "[" + direction + "] " + narration


def load_upi(split: str = "train") -> pd.DataFrame:
    f = RAW / ("upi_narrations_train.csv" if split == "train" else "upi_narrations_test_handlabelled.csv")
    d = pd.read_csv(f)
    return pd.DataFrame({"narration": d["narration"], "direction": d["direction"], "category": d["category"],
                         "merchant": d["merchant"], "unseen_merchant": d["unseen_merchant"],
                         "bank_format": d["bank_format"], "source": f"upi_{split}"})


def load_sumeet() -> pd.DataFrame:
    d = pd.read_csv(RAW / "indian_txn_categorization.csv")
    d = d[d["category"].isin(SUMEET_MAP)]
    cat = d["category"].map(SUMEET_MAP)
    return pd.DataFrame({"narration": d["text"], "direction": cat.eq("Salary").map({True: "credit", False: "debit"}),
                         "category": cat, "source": "sumeet"})


def load_us() -> pd.DataFrame:
    d = pd.read_csv(RAW / "us_bank_txn_v2.csv")
    m = d["description"].str.extract(r"^\[(debit|credit)\]\s*(.*)$", flags=re.S)
    d = d.assign(direction=m[0], narration=m[1]).dropna(subset=["direction"])
    cat = d["category"].map(US_MAP)
    is_tr = d["category"].eq("Transfer")
    cat[is_tr] = d.loc[is_tr, "direction"].map({"debit": "Transfer out", "credit": "Transfer in"})
    d = d.assign(category=cat).dropna(subset=["category"])
    return pd.DataFrame({"narration": d["narration"], "direction": d["direction"], "category": d["category"],
                         "source": "us_v2"})


def validate(df: pd.DataFrame) -> pd.DataFrame:
    """Drop empty/duplicate rows and check every label is in the taxonomy."""
    df = df.copy()
    df["narration"] = df["narration"].astype(str).str.strip()
    df = df[df["narration"].str.len().between(2, 300)]
    df = df[df["direction"].isin(["debit", "credit"])]
    bad = set(df["category"]) - set(TAXONOMY)
    if bad:
        raise ValueError(f"Unknown categories after mapping: {bad}")
    return df.drop_duplicates(subset=["narration", "direction", "category"]).reset_index(drop=True)


def training_corpus(include_us: bool = True, include_sumeet: bool = True) -> pd.DataFrame:
    parts = [load_upi("train")]
    if include_sumeet:
        parts.append(load_sumeet())
    if include_us:
        parts.append(load_us())
    return validate(pd.concat(parts, ignore_index=True))


def test_set() -> pd.DataFrame:
    """Hand-labelled, independent evaluation set (never used for training or model selection)."""
    return validate(load_upi("test"))
