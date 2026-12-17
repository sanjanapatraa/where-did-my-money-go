"""One call from raw statement to every insight the dashboard needs."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import db
from .categoriser import categorise, load_or_train
from .forecast import backtest, forecast_next
from .personality import spending_personality


@dataclass
class Analysis:
    txns: pd.DataFrame
    insights: dict[str, pd.DataFrame]
    forecast: dict
    backtest: dict
    personality: dict


def analyse(statement: pd.DataFrame, model=None) -> Analysis:
    txns = categorise(statement, model or load_or_train())
    con = db.build_db(txns)
    try:
        insights = db.run_all(con)
    finally:
        con.close()
    return Analysis(txns, insights, forecast_next(txns), backtest(txns), spending_personality(txns))
