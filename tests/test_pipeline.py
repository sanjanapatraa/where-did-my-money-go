import io
from pathlib import Path

import pandas as pd
import pytest

from wdmmg import db
from wdmmg.categoriser import clean
from wdmmg.parser import read_csv, read_pdf
from wdmmg.pipeline import analyse

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def result():
    return analyse(read_csv(DATA / "sample_statement.csv"))


def test_clean_strips_noise():
    assert clean("UPI/123456789012/ZOMATO/HDFC/Payment") == "zomato"


def test_parser_handles_bank_formats():
    hdfc = pd.DataFrame({"Date": ["01/02/26", "03/02/26"], "Narration": ["UPI-SWIGGY", "SALARY"],
                         "Withdrawal Amt.": ["450.00", ""], "Deposit Amt.": ["", "50,000.00"]})
    out = read_csv(io.StringIO(hdfc.to_csv(index=False)))
    assert list(out["direction"]) == ["debit", "credit"]
    assert out["date"].iloc[0] == pd.Timestamp("2026-02-01")  # day-first
    signed = pd.DataFrame({"Transaction Date": ["2026-03-05"], "Description": ["UBER"], "Amount": ["-212.50"]})
    out = read_csv(io.StringIO(signed.to_csv(index=False)))
    assert out["amount"].iloc[0] == 212.5 and out["direction"].iloc[0] == "debit"


def test_pdf_parser():
    df = read_pdf(DATA / "sample_statement.pdf")
    assert len(df) > 100
    assert {"debit", "credit"} <= set(df["direction"])


def test_categoriser_accuracy_on_sample(result):
    t = result.txns[result.txns["direction"] == "debit"]
    assert (t["category"] == t["true_category"]).mean() > 0.95


def test_every_query_runs(result):
    for name, frame in result.insights.items():
        assert not frame.empty, name
    ms = result.insights["monthly_summary"]
    assert ms["mom_change_pct"].iloc[0] != ms["mom_change_pct"].iloc[0]  # first month has no LAG (NaN)
    assert ms["mom_change_pct"].iloc[1:].notna().all()


def test_forecast_beats_naive(result):
    assert result.backtest["mape"] < result.backtest["naive_mape"]
    assert result.forecast["total"] > 0


def test_personality(result):
    assert result.personality["label"]
