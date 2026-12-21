"""Rule layer taken from the dataset's published labelling guide.

Source: rc-mathew/upi-transaction-categoriser-qlora, docs/labelling_guide.md (the annotation guide used to label
both the synthetic training narrations and the hand-labelled test set). Its tie-breakers are, in order:

  1. An explicit word in the narration wins ("RENT", "EMI", "SALARY", "REFUND").
  2. Otherwise the merchant decides the category.
  3. Otherwise the merchant category code (MCC) decides it.  -> left to the model, which sees MCC tokens.

Every keyword and brand below is copied from the guide's category table and tie-breaker text, not from the test
errors. Each rule must also clear a precision bar on the *training* corpus (ml/train_categoriser.py measures it),
so a rule that the training labels contradict is reported and dropped rather than trusted.

`apply_rules` only fills in a label; the model's probabilities are kept so the app can still show the runner-up.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

# (rule name, direction, regex on the upper-cased narration, category). Order matters: first match wins.
EXPLICIT: list[tuple[str, str, str, str]] = [
    ("foreign-currency markup", "debit", r"DCC", "Bank charges & penalties"),
    ("word: ATM", "debit", r"TO ATM|ATW|NWD|CASH WDL", "Cash withdrawal"),
    ("word: REFUND", "credit", r"REFUND|REVERSAL|REVERSED|CASHBACK", "Refund & cashback"),
    ("word: SALARY", "credit", r"SALARY", "Salary"),
    ("word: INTEREST", "credit", r"INT\.PD|INT CR|DIVIDEND", "Interest & dividend"),
    ("word: RENT", "debit", r"RENT", "Rent"),
    ("word: EMI", "debit", r"EMI", "Loan EMI"),
    ("word: bounce charge", "debit", r"RTN CHRGS?|CHRG: ?ECS RTN|ECS RTN|NACH RTN|SMS CHGS|GST @ ?18% ON CHGS",
     "Bank charges & penalties"),
    ("word: CC PAYMENT", "debit", r"CC PAYMENT", "Credit card payment"),
    ("word: investment", "debit", r"SIP|PPF|NPS|MUTUAL FUND|MF PURCHASE", "Investments"),
    ("word: DTH/recharge", "debit", r"DTH|BROADBAND|ELECTRICITY|PREPAID RECHARGE|MOBILE RECHARGE|LPG",
     "Bills & utilities"),
    ("word: FASTag/metro", "debit", r"FASTAG|METRO", "Travel & transport"),
    ("word: pharmacy", "debit", r"PHARMACY|HOSPITAL", "Health"),
]

# Named merchants from the guide's "Includes" column (debits only; a credit from a merchant is usually a refund
# and is left to the model). More specific names come first: Instamart before Swiggy, Amazon Pay bill before Amazon.
MERCHANTS: list[tuple[str, str, str]] = [
    ("INSTAMART", r"INSTAMART", "Groceries"),
    ("Amazon Pay bill", r"AMAZON ?PAY.{0,20}BILL", "Bills & utilities"),
    ("CRED rent", r"CRED.{0,30}RENT", "Rent"),
    ("Swiggy/Zomato", r"SWIGGY|ZOMATO|UBER ?EATS", "Food & dining"),
    ("grocery apps", r"BIG ?BASKET|BLINKIT|ZEPTO|D ?MART|LICIOUS|COUNTRY ?DELIGHT", "Groceries"),
    ("shopping apps", r"AMAZON|FLIPKART|MYNTRA|AJIO|NYKAA", "Shopping"),
    ("ride/rail", r"UBER|OLA ?CABS|RAPIDO|IRCTC|BMTC", "Travel & transport"),
    ("utilities", r"BESCOM|AIRTEL", "Bills & utilities"),
    ("streaming", r"NETFLIX|SPOTIFY|HOTSTAR|BOOK ?MY ?SHOW|GOOGLE ?PLAY", "Entertainment & subscriptions"),
    ("health apps", r"PHARM ?EASY|1MG|PRACTO", "Health"),
    ("brokers", r"ZERODHA|GROWW", "Investments"),
    ("rent apps", r"NO ?BROKER", "Rent"),
    ("LIC", r"LIC", "Insurance"),
    ("lenders", r"BAJAJ FIN|HDFC LTD", "Loan EMI"),
    ("CRED", r"CRED", "Credit card payment"),
]

_EXPLICIT = [(n, d, re.compile(r"(?<![A-Z0-9])(?:" + p + r")(?![A-Z])"), c) for n, d, p, c in EXPLICIT]
_MERCHANTS = [(n, re.compile(r"(?<![A-Z0-9])(?:" + p + r")(?![A-Z])"), c) for n, p, c in MERCHANTS]


def match(narration: str, direction: str) -> tuple[str, str] | tuple[None, None]:
    """(category, rule name) of the first guide rule that fires, else (None, None)."""
    s = str(narration).upper()
    for name, d, rx, cat in _EXPLICIT:
        if d == direction and rx.search(s):
            return cat, name
    if direction == "debit":
        for name, rx, cat in _MERCHANTS:
            if rx.search(s):
                return cat, name
    return None, None


def rule_labels(narrations: pd.Series, directions: pd.Series, allowed: set[str] | None = None) -> pd.DataFrame:
    """Category and rule name per row (None where no rule fires). `allowed` keeps only rules that passed the
    training-precision check stored in the model card."""
    out = [match(n, d) for n, d in zip(narrations, directions)]
    df = pd.DataFrame(out, columns=["category", "rule"], index=narrations.index)
    if allowed is not None:
        df.loc[~df["rule"].isin(allowed), ["category", "rule"]] = None
    return df


def apply_rules(pred: np.ndarray, narrations: pd.Series, directions: pd.Series,
                allowed: set[str] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Override model predictions where a guide rule fires. Returns (labels, fired mask)."""
    r = rule_labels(narrations, directions, allowed)
    fired = r["category"].notna().to_numpy()
    return np.where(fired, r["category"].to_numpy(dtype=object), pred), fired
