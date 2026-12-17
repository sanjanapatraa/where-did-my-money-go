"""Next-month spend forecast: per-category linear regression on trend + recent history.

Kept deliberately small (scikit-learn only) so it deploys anywhere; with 1-2 years of
monthly data a linear model beats heavier options like Prophet on backtests.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

EXCLUDE = {"Transfers", "Income"}
FESTIVE = {10, 11, 12}


def monthly_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Months x categories spend table, dropping a trailing partial month."""
    d = df[(df["direction"] == "debit") & (~df["category"].isin(EXCLUDE))].copy()
    d["month"] = d["date"].dt.to_period("M")
    m = d.pivot_table(index="month", columns="category", values="amount", aggfunc="sum", fill_value=0.0)
    if len(m):
        full = pd.period_range(m.index.min(), m.index.max(), freq="M")
        m = m.reindex(full, fill_value=0.0)
        last_day = df["date"].max()
        if last_day.day < last_day.days_in_month - 3 and len(m) > 1:
            m = m.iloc[:-1]
    return m


def _features(series: np.ndarray, months: pd.PeriodIndex) -> tuple[np.ndarray, np.ndarray]:
    X, y = [], []
    for i in range(2, len(series)):
        X.append([i, series[i - 1], series[i - 3:i].mean() if i >= 3 else series[:i].mean(),
                  float(months[i].month in FESTIVE)])
        y.append(series[i])
    return np.array(X), np.array(y)


def _predict_next(series: np.ndarray, months: pd.PeriodIndex) -> float:
    """Forecast the month after `months[-1]` for one category."""
    n = len(series)
    if n < 6:  # too little history to fit: recent average
        return float(series[-3:].mean()) if n else 0.0
    X, y = _features(series, months)
    model = Ridge(alpha=1.0).fit(X, y)
    nxt = months[-1] + 1
    x = [[n, series[-1], series[-3:].mean(), float(nxt.month in FESTIVE)]]
    # Blend with the 3-month mean to keep short-history fits from overshooting.
    return float(max(0.0, 0.7 * model.predict(x)[0] + 0.3 * series[-3:].mean()))


def forecast_next(df: pd.DataFrame) -> dict:
    m = monthly_matrix(df)
    if m.empty:
        return {"month": None, "total": 0.0, "by_category": {}}
    by_cat = {c: _predict_next(m[c].to_numpy(float), m.index) for c in m.columns}
    return {"month": str(m.index[-1] + 1), "total": float(sum(by_cat.values())),
            "by_category": dict(sorted(by_cat.items(), key=lambda kv: -kv[1])), "history": m.sum(axis=1)}


def backtest(df: pd.DataFrame, horizon: int = 6) -> dict:
    """Rolling-origin backtest of total monthly spend: MAPE for the model and a naive baseline."""
    m = monthly_matrix(df)
    if len(m) < 8:
        return {"mape": None, "naive_mape": None, "rows": pd.DataFrame()}
    horizon = min(horizon, len(m) - 6)
    rows = []
    for k in range(len(m) - horizon, len(m)):
        train = m.iloc[:k]
        pred = sum(_predict_next(train[c].to_numpy(float), train.index) for c in m.columns)
        actual = float(m.iloc[k].sum())
        rows.append({"month": str(m.index[k]), "actual": actual, "forecast": pred,
                     "naive": float(train.iloc[-1].sum())})
    r = pd.DataFrame(rows)
    mape = float((abs(r["actual"] - r["forecast"]) / r["actual"]).mean() * 100)
    naive = float((abs(r["actual"] - r["naive"]) / r["actual"]).mean() * 100)
    return {"mape": mape, "naive_mape": naive, "rows": r}
