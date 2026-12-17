"""Explainable unusual-transaction detection (unsupervised).

Three independent, human-readable checks; a transaction is flagged when any fires:
  1. Amount outlier within its category: robust z-score on log(amount) using median and MAD
     (z > 3.5, Iglewicz & Hoaglin's recommended cut-off), with at least 8 transactions of history.
  2. Possible duplicate charge: same merchant and same amount within 2 days.
  3. New merchant, big ticket: first time this merchant appears and the amount is above the
     account's 95th-percentile spend.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def detect(txns: pd.DataFrame, spend_categories: list[str]) -> pd.DataFrame:
    d = txns[(txns["direction"] == "debit") & (txns["category"].isin(spend_categories))].copy()
    if d.empty:
        return d.assign(reason=[], score=[])
    d = d.sort_values("date")
    reasons: dict[int, list[str]] = {}
    scores: dict[int, float] = {}

    logamt = np.log(d["amount"])
    for cat, g in logamt.groupby(d["category"]):
        if len(g) < 8:
            continue
        med = g.median()
        mad = max((g - med).abs().median(), 0.10)  # floor: fixed charges (rent) have MAD ~ 0
        z = 0.6745 * (g - med) / mad
        typical = float(np.exp(med))
        big = d.loc[g.index, "amount"] >= 2 * typical  # and at least double the typical ticket
        for idx, zi in z[(z > 3.5) & big].items():
            reasons.setdefault(idx, []).append(f"{d.at[idx, 'amount'] / typical:.1f}x your typical {cat} spend")
            scores[idx] = max(scores.get(idx, 0), float(zi))

    for _, g in d.groupby(["merchant", "amount"]):
        if len(g) < 2:
            continue
        gaps = g["date"].diff().dt.days
        for idx in gaps[gaps <= 2].index:
            reasons.setdefault(idx, []).append("same merchant and amount charged twice within 2 days")
            scores[idx] = max(scores.get(idx, 0), 4.0)

    p95 = d["amount"].quantile(0.95)
    first_seen = ~d["merchant"].duplicated()
    start = d["date"].min() + pd.Timedelta(days=60)  # everything is "new" in the first two months
    for idx in d.index[first_seen & (d["amount"] > p95) & (d["date"] > start)]:
        reasons.setdefault(idx, []).append("first payment to this merchant, in your top 5% of spends")
        scores[idx] = max(scores.get(idx, 0), 3.6)

    if not reasons:
        return d.iloc[0:0].assign(reason=[], score=[])
    out = d.loc[list(reasons)].copy()
    out["reason"] = ["; ".join(reasons[i]) for i in out.index]
    out["score"] = [round(scores[i], 2) for i in out.index]
    return out.sort_values("date", ascending=False)
