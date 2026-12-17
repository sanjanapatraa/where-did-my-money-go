"""Synthetic bank-statement generator (INR), so no real transactions are exposed."""
from __future__ import annotations

import random
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .merchants import BANKS, CITIES, MERCHANTS, PSPS, SUFFIXES, TEMPLATES


def merchant_variant(name: str, rng: random.Random) -> str:
    """Return the merchant name the way a bank might print it."""
    r = rng.random()
    if r < 0.15:
        return name.replace(" ", "")
    if r < 0.25:
        return name[: rng.randint(8, 14)].strip()
    if r < 0.35:
        return name.title()
    return name


def describe(name: str, rng: random.Random) -> str:
    """Wrap a merchant name in realistic statement noise (UPI refs, POS codes, city)."""
    m = merchant_variant(name, rng)
    tpl = rng.choice(TEMPLATES)
    return tpl.format(
        m=m,
        ref=rng.randint(10**11, 10**12 - 1),
        ref6=rng.randint(10**5, 10**6 - 1),
        bank=rng.choice(BANKS),
        city=rng.choice(CITIES),
        psp=rng.choice(PSPS),
        handle=m.lower().replace(" ", "")[:10],
        suffix=rng.choice(SUFFIXES),
    )


def labelled_descriptions(n_per_merchant: int = 12, seed: int = 7) -> pd.DataFrame:
    """Training corpus: noisy descriptions with their merchant and true category."""
    rng = random.Random(seed)
    rows = []
    for cat, merchants in MERCHANTS.items():
        for name, _ in merchants:
            for _ in range(n_per_merchant):
                rows.append({"description": describe(name, rng), "merchant": name, "category": cat})
    return pd.DataFrame(rows)


# Persona: young salaried professional in Bengaluru who orders in a lot.
MONTHLY_PLAN = {
    # category: (mean transactions per month, weekend multiplier)
    "Food & Dining": (22, 1.6),
    "Groceries": (9, 1.3),
    "Travel": (12, 1.0),
    "Shopping": (5, 1.4),
    "Entertainment": (3, 2.0),
    "Health": (2, 1.0),
    "Transfers": (4, 1.0),
}
SEASONAL = {  # month -> multiplier on count, per category
    "Shopping": {10: 2.2, 11: 1.8, 1: 1.3, 8: 1.2},
    "Travel": {5: 1.8, 12: 1.6, 10: 1.4},
    "Food & Dining": {12: 1.3, 10: 1.2},
    "Entertainment": {12: 1.5, 6: 1.3},
}
FIXED_SUBSCRIPTIONS = [("NETFLIX", 649, 5), ("SPOTIFY", 119, 12), ("AMAZON PRIME", 299, 18),
                       ("YOUTUBE PREMIUM", 129, 22), ("CULT FIT", 1499, 2), ("APPLE ICLOUD", 75, 9)]
FIXED_BILLS = [("AIRTEL POSTPAID", (599, 899), 8), ("BESCOM ELECTRICITY", (900, 2600), 14),
               ("ACT FIBERNET", (1059, 1059), 3), ("INDANE GAS", (905, 1105), 20)]


def _amount(rng: np.random.Generator, lo: float, hi: float) -> float:
    # Log-uniform-ish: most purchases sit at the cheaper end of the range.
    v = np.exp(rng.uniform(np.log(lo), np.log(hi)))
    return round(float(v), 2)


def generate_statement(start: date = date(2025, 1, 1), months: int = 24, seed: int = 42,
                       opening_balance: float = 85000.0) -> pd.DataFrame:
    """Generate a statement with columns date, description, debit, credit, balance, true_category."""
    rng = np.random.default_rng(seed)
    prng = random.Random(seed)
    lookup = {cat: m for cat, m in MERCHANTS.items()}
    rows = []
    salary = 98000.0
    y, mo = start.year, start.month
    for i in range(months):
        first = date(y, mo, 1)
        nxt = date(y + (mo == 12), mo % 12 + 1, 1)
        days = (nxt - first).days
        trend = 1 + 0.012 * i  # lifestyle creep: ~1.2% more spending each month
        if mo == 4 and i > 0:
            salary *= 1.08  # annual appraisal
        rows.append((date(y, mo, 1), "NEFT CR-ACME TECHNOLOGIES PVT LTD-SALARY", 0.0, round(salary, 2), "Income"))
        rent_merchant = "NOBROKER RENT" if i < 14 else "CRED RENTPAY"
        rows.append((date(y, mo, 3), describe(rent_merchant, prng), 22000.0 if i < 14 else 24000.0, 0.0, "Rent"))
        rows.append((date(y, mo, 6), describe("SOCIETY MAINTENANCE", prng), 2500.0, 0.0, "Rent"))
        for name, amt, day in FIXED_SUBSCRIPTIONS:
            if name == "CULT FIT" and i >= 15:
                continue  # cancelled the gym
            rows.append((date(y, mo, min(day, days)), describe(name, prng), float(amt), 0.0, "Subscriptions"))
        if i >= 9:
            rows.append((date(y, mo, 25), describe("DISNEY HOTSTAR", prng), 299.0, 0.0, "Subscriptions"))
        for name, (lo, hi), day in FIXED_BILLS:
            rows.append((date(y, mo, min(day, days)), describe(name, prng), _amount(rng, lo, hi) if lo != hi else lo,
                         0.0, "Bills & Utilities"))
        rows.append((date(y, mo, 10), describe("SIP HDFC MF", prng), 5000.0, 0.0, "Transfers"))

        for cat, (mean_n, wk_mult) in MONTHLY_PLAN.items():
            n = rng.poisson(mean_n * trend * SEASONAL.get(cat, {}).get(mo, 1.0))
            weights = np.array([wk_mult if (first + timedelta(d)).weekday() >= 5 else 1.0 for d in range(days)])
            weights /= weights.sum()
            merchants = lookup[cat]
            # Favourite merchants get picked far more often (Zipf-like preference).
            pref = np.array([1 / (k + 1) ** 1.6 for k in range(len(merchants))])
            pref /= pref.sum()
            for _ in range(n):
                d = first + timedelta(int(rng.choice(days, p=weights)))
                name, (lo, hi) = merchants[int(rng.choice(len(merchants), p=pref))]
                rows.append((d, describe(name, prng), _amount(rng, lo, hi), 0.0, cat))
        # Occasional refund / cashback credit
        if rng.random() < 0.5:
            rows.append((first + timedelta(int(rng.integers(0, days))), describe("AMAZON", prng) + " REFUND",
                         0.0, _amount(rng, 200, 2500), "Income"))
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)

    df = pd.DataFrame(rows, columns=["date", "description", "debit", "credit", "true_category"])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date", kind="stable").reset_index(drop=True)
    df["balance"] = (opening_balance + (df["credit"] - df["debit"]).cumsum()).round(2)
    return df[["date", "description", "debit", "credit", "balance", "true_category"]]
