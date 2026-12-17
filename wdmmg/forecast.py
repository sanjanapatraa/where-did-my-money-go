"""Next-month spend forecasting with a global gradient-boosting model.

One model is trained across 4,500 real bank accounts (Berka PKDD'99) on scale-free features: every series
is divided by its own recent level, so the same model works for CZK accounts in 1998 and INR statements
today. Quantile models give an 80% prediction interval.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "forecaster.joblib"
FEATURES = ["lag1", "lag2", "lag3", "lag6", "lag12", "mean3", "mean6", "std6", "min6", "max6", "trend6",
            "target_month", "n_hist"]


def make_features(series: np.ndarray, target_month: int) -> dict | None:
    """Features for forecasting the value right after `series` (scaled by the series' 6-month mean)."""
    n = len(series)
    if n < 3:
        return None
    hist6 = series[-6:]
    scale = hist6.mean()
    if scale <= 0:
        return None
    s = series / scale
    f = {
        "lag1": s[-1], "lag2": s[-2], "lag3": s[-3],
        "lag6": s[-6] if n >= 6 else np.nan, "lag12": s[-12] if n >= 12 else np.nan,
        "mean3": s[-3:].mean(), "mean6": s[-6:].mean(), "std6": s[-6:].std(),
        "min6": s[-6:].min(), "max6": s[-6:].max(),
        "trend6": np.polyfit(np.arange(len(s[-6:])), s[-6:], 1)[0] if n >= 4 else 0.0,
        "target_month": target_month, "n_hist": min(n, 24),
    }
    return {"features": f, "scale": scale}


def training_frame(monthly: pd.DataFrame, value: str = "outflow", until: str | None = None,
                   min_hist: int = 6) -> pd.DataFrame:
    """Rows = (account, target month) pairs with features computed only from strictly earlier months."""
    rows = []
    for acc, g in monthly.groupby("account_id", sort=False):
        g = g.sort_values("month")
        months = pd.PeriodIndex(g["month"], freq="M")
        vals = g[value].to_numpy(float)
        for i in range(min_hist, len(vals)):
            if until is not None and str(months[i]) > until:
                break
            fx = make_features(vals[:i], months[i].month)
            if fx is None:
                continue
            rows.append({"account_id": acc, "month": str(months[i]), "y": vals[i] / fx["scale"],
                         "actual": vals[i], "scale": fx["scale"], "naive": vals[i - 1],
                         "snaive": vals[i - 12] if i >= 12 else np.nan, "ma3": vals[i - 3:i].mean(), "median6": float(np.median(vals[max(0, i - 6):i])),
                         **fx["features"]})
    return pd.DataFrame(rows)


class SpendForecaster:
    """Point forecast (squared error) + 10%/90% quantiles, all HistGradientBoosting."""

    def __init__(self, models: dict):
        self.models = models

    @classmethod
    def load(cls) -> "SpendForecaster":
        return cls(joblib.load(MODEL_PATH))

    def predict_next(self, series: np.ndarray, last_month: pd.Period) -> dict | None:
        nxt = last_month + 1
        fx = make_features(np.asarray(series, float), nxt.month)
        if fx is None:
            return None
        X = pd.DataFrame([fx["features"]])[FEATURES]
        out = {k: float(max(0.0, m.predict(X)[0]) * fx["scale"]) for k, m in self.models.items()}
        lo, hi = sorted([out["q10"], out["q90"]])
        return {"month": str(nxt), "point": out["point"], "low": min(lo, out["point"]),
                "high": max(hi, out["point"])}


def monthly_spend(txns: pd.DataFrame, spend_categories: list[str]) -> pd.Series:
    """Monthly spend (complete months only) from a categorised statement."""
    d = txns[(txns["direction"] == "debit") & (txns["category"].isin(spend_categories))]
    if d.empty:
        return pd.Series(dtype=float)
    s = d.groupby(d["date"].dt.to_period("M"))["amount"].sum()
    s = s.reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"), fill_value=0.0)
    first, last = txns["date"].min(), txns["date"].max()
    if first.day > 3 and len(s) > 1:
        s = s.iloc[1:]
    if last.day < last.days_in_month - 3 and len(s) > 1:
        s = s.iloc[:-1]
    return s


def forecast_categories(txns: pd.DataFrame, total: float, spend_categories: list[str], months: int = 3) -> dict:
    """Split the total forecast by each category's share of the last `months` months."""
    d = txns[(txns["direction"] == "debit") & (txns["category"].isin(spend_categories))]
    recent = d[d["date"] >= d["date"].max() - pd.DateOffset(months=months)]
    share = recent.groupby("category")["amount"].sum()
    share = share / share.sum() if share.sum() else share
    return (share * total).sort_values(ascending=False).to_dict()
