"""Service layer: one call from an uploaded file to every insight, used by the UI and the tests."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import pandas as pd

from .anomaly import detect
from .categoriser import categorise
from .datasets import INFLOW, SPEND
from .forecast import SpendForecaster, forecast_categories, monthly_spend
from .parser import read_statement
from .personality import spending_personality
from .store import Store


@dataclass
class Analysis:
    statement_id: int
    txns: pd.DataFrame
    insights: dict[str, pd.DataFrame]
    monthly: pd.Series
    forecast: dict | None
    forecast_by_category: dict
    anomalies: pd.DataFrame
    personality: dict
    warnings: list[str] = field(default_factory=list)


def parse_upload(data: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    return read_statement(data, filename), hashlib.sha256(data).hexdigest()


def analyse(statement: pd.DataFrame, sha256: str, filename: str, currency: str, store: Store, model,
            forecaster: SpendForecaster) -> Analysis:
    warnings = []
    txns = categorise(statement, model, store.corrections())
    sid = store.add_statement(txns, filename, sha256, currency)
    insights = store.run_all(sid)
    monthly = monthly_spend(txns, SPEND)
    fc = None
    if len(monthly) >= 3:
        fc = forecaster.predict_next(monthly.to_numpy(), monthly.index[-1])
    else:
        warnings.append("Forecast needs at least 3 complete months of transactions.")
    by_cat = forecast_categories(txns, fc["point"], SPEND) if fc else {}
    low = (txns["confidence"] < 0.45).mean()
    if low > 0.25:
        warnings.append(f"{low:.0%} of transactions have low model confidence: review them in Transactions.")
    return Analysis(sid, txns, insights, monthly, fc, by_cat, detect(txns, SPEND),
                    spending_personality(txns, SPEND, INFLOW), warnings)
