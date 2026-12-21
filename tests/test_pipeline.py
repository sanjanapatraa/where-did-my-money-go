import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from wdmmg.anomaly import detect
from wdmmg.categoriser import categorise, explain, load_model, merchant_key
from wdmmg.datasets import SPEND, TAXONOMY, training_corpus
from wdmmg.datasets import test_set as load_test_set
from wdmmg.forecast import SpendForecaster, make_features, monthly_spend
from wdmmg.parser import StatementError, read_statement
from wdmmg.pipeline import analyse, parse_upload
from wdmmg.store import QUERIES, Store
from wdmmg.textprep import extract_mcc, mcc_group, normalise

ROOT = Path(__file__).resolve().parent.parent
DEMO_IN = ROOT / "data" / "demo" / "illustrative_india.csv"
DEMO_REAL = ROOT / "data" / "demo" / "berka_account_3948.csv"


@pytest.fixture(scope="module")
def model():
    return load_model()


@pytest.fixture(scope="module")
def forecaster():
    return SpendForecaster.load()


def csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode()


# ------------------------------------------------------------------ data
def test_training_corpus_is_clean():
    c = training_corpus()
    assert len(c) > 60_000
    assert set(c["category"]) <= set(TAXONOMY)
    assert not c.duplicated(["narration", "direction", "category"]).any()
    assert set(c["direction"]) == {"debit", "credit"}


def test_test_set_is_disjoint_from_training():
    c, t = training_corpus(), load_test_set()
    overlap = set(zip(c["narration"], c["direction"])) & set(zip(t["narration"], t["direction"]))
    assert not overlap


# ------------------------------------------------------------------ feature engineering
def test_mcc_extraction_and_grouping():
    assert extract_mcc("UPIOUT/618204417735/q512093847@ybl/Paid via /5814") == 5814
    assert extract_mcc("UPI IN/663295018250/poweraccess.payupayments/0000") is None
    assert mcc_group(5814) == "food" and mcc_group(5912) == "health" and mcc_group(4131) == "transport"


def test_normalise_strips_identifiers():
    s = normalise("[debit] UPI-SWIGGY-swiggy.upi@axisbank-UTIB0000100-433812094512-PAYMENT")
    assert s.startswith("dir_debit ch_upi")
    assert "433812094512" not in s and "utib" not in s and "swiggy" in s


def test_merchant_key_is_spacing_insensitive():
    assert merchant_key("BESCOMELECTRICITY") == merchant_key("UPI/1/BESCOM ELECTRICITY/HDFC/Payment")
    assert merchant_key("POS 12345 INDIGO AIRLINES DELHI") == "indigoairlines"


# ------------------------------------------------------------------ parser + security
def test_parser_bank_formats():
    hdfc = pd.DataFrame({"Date": ["01/02/26", "03/02/26"], "Narration": ["UPI-SWIGGY", "SALARY"],
                         "Withdrawal Amt.": ["450.00", ""], "Deposit Amt.": ["", "50,000.00"]})
    out = read_statement(csv_bytes(hdfc), "s.csv")
    assert list(out["direction"]) == ["debit", "credit"]
    assert out["date"].iloc[0] == pd.Timestamp("2026-02-01")
    signed = pd.DataFrame({"Transaction Date": ["2026-03-05"], "Description": ["UBER"], "Amount": ["-212.50"]})
    out = read_statement(csv_bytes(signed), "s.csv")
    assert out["amount"].iloc[0] == 212.5 and out["direction"].iloc[0] == "debit"
    semi = b"Date;Particulars;Debit;Credit\n05-01-2026;ZOMATO;300;\n"
    assert read_statement(semi, "s.csv")["amount"].iloc[0] == 300


@pytest.mark.parametrize("data,name,msg", [
    (b"", "a.csv", "empty"),
    (b"%PDF-1.4 fake", "a.csv", "extension"),
    (b"hello", "a.pdf", "not a PDF"),
    (b"\x00\x01\x02binary", "a.csv", "text CSV"),
    (b"foo,bar\n1,2\n", "a.csv", "date"),
    (b"x" * (10 * 1024 * 1024 + 1), "a.csv", "10 MB"),
])
def test_parser_rejects_bad_uploads(data, name, msg):
    with pytest.raises(StatementError, match=msg):
        read_statement(data, name)


def test_parser_sanitises_control_characters():
    df = pd.DataFrame({"Date": ["2026-01-01"], "Description": ["EVIL\x07\x1bNAME" + "A" * 500], "Amount": ["-5"]})
    out = read_statement(csv_bytes(df), "a.csv")
    assert "\x07" not in out["description"].iloc[0] and len(out["description"].iloc[0]) <= 300


# ------------------------------------------------------------------ categoriser
def test_model_card_meets_reported_metrics():
    card = json.loads((ROOT / "models" / "categoriser_card.json").read_text())
    assert card["test_results"]["overall"]["accuracy"] >= 0.90
    ab = card["ablation_on_test"]
    assert ab["soft_vote_plus_guide_rules (final)"]["macro_f1"] > ab["lr_plus_naive_bayes_soft_vote"]["macro_f1"] \
        > ab["engineered_features_all_data_lr_only"]["macro_f1"] > ab["tfidf_raw_text_upi_only"]["macro_f1"]
    # every kept guide rule earned its place on training labels, never on the test set
    rules = card["guide_rules"]
    assert rules["kept"] and all(rules["train_precision"][r]["smoothed_precision"] >= 0.98 for r in rules["kept"])


def test_guide_rules_follow_tie_breakers():
    from wdmmg.rules import match
    assert match("UPI/1/SWIGGY INSTAMART/x@ybl", "debit")[0] == "Groceries"      # specific name first
    assert match("BY TRANSFER-NEFT IRCTC TKT REFUND", "credit")[0] == "Refund & cashback"  # explicit word wins
    assert match("UPI/1/CRED/cred.rent@axl/RENT", "debit")[0] == "Rent"
    assert match("UPI/1/ZOMATO/zomato@icici", "credit") == (None, None)          # merchant credits left to model
    assert match("UPI/1/CURRENT ACCOUNT/abc@ybl", "debit") == (None, None)       # 'RENT' only as a whole word


def test_model_reproduces_card_accuracy(model):
    t = load_test_set()
    card = json.loads((ROOT / "models" / "categoriser_card.json").read_text())
    s = categorise(t.rename(columns={"narration": "description"}), model, consistent=False)
    acc = (s["category"] == t["category"]).mean()
    assert acc == pytest.approx(card["test_results"]["overall"]["accuracy"], abs=0.005)
    s = categorise(t.rename(columns={"narration": "description"}), model, consistent=False, rules={})
    acc = (s["category"] == t["category"]).mean()
    assert acc == pytest.approx(card["test_results"]["model_only"]["overall"]["accuracy"], abs=0.005)


def test_merchant_consistency_and_rules(model):
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"]),
                       "description": ["CULT FIT BANGALORE", "UPI/1/CULT FIT/HDFC/Payment", "CULTFIT ONLINE"],
                       "amount": [1499.0] * 3, "direction": ["debit"] * 3})
    out = categorise(df, model)
    assert out["category"].nunique() == 1
    out = categorise(df, model, corrections={merchant_key(df["description"][0]): "Health"})
    assert (out.loc[out["merchant_key"] == "cultfit", "category"] == "Health").all()


def test_explanation_points_at_merchant(model):
    cls, table = explain(model, "UPI/434012558731/ZOMATO/zomato@icici/ICICI Bank", "debit")
    assert cls == "Food & dining"
    assert table["feature"].str.contains("zomato").any()


# ------------------------------------------------------------------ store / SQL
def _txns(model):
    stmt, _ = parse_upload(DEMO_IN.read_bytes(), DEMO_IN.name)
    return categorise(stmt, model)


def test_every_query_runs_and_window_functions_work(model):
    st = Store()
    sid = st.add_statement(_txns(model), "x.csv", "abc", "INR")
    res = st.run_all(sid)
    assert set(res) == set(QUERIES)
    for name, frame in res.items():
        assert not frame.empty, name
    ms = res["monthly_summary"]
    assert np.isnan(ms["mom_change_pct"].iloc[0]) and ms["mom_change_pct"].iloc[1:].notna().all()
    assert (res["top_merchants"]["rnk"] <= 10).all()
    cum = res["category_totals"]["cumulative_share_pct"]
    assert cum.is_monotonic_increasing and cum.iloc[-1] == pytest.approx(100, abs=0.2)


def test_statements_are_isolated_and_deletable(model):
    st = Store()
    t = _txns(model)
    a = st.add_statement(t, "a.csv", "a", "INR")
    b = st.add_statement(t.head(50), "b.csv", "b", "INR")
    assert st.run("monthly_summary", b)["txns"].sum() == 50
    st.delete_statement(a)
    assert st.con.execute("SELECT COUNT(*) FROM transactions WHERE statement_id = ?", (a,)).fetchone()[0] == 0


def test_sql_injection_is_inert(model):
    st = Store()
    st.add_correction("x'; DROP TABLE transactions; --", "Rent")
    assert st.con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'transactions'").fetchone()[0] == 1
    with pytest.raises(ValueError):
        st.add_correction("zomato", "Not a category")


# ------------------------------------------------------------------ anomalies
def test_duplicate_charge_detected():
    base = pd.DataFrame({"date": pd.date_range("2026-01-01", periods=20, freq="3D"),
                         "description": [f"SHOP {i}" for i in range(20)], "merchant": [f"S{i}" for i in range(20)],
                         "amount": np.linspace(100, 300, 20), "direction": "debit", "category": "Shopping"})
    dup = pd.DataFrame({"date": pd.to_datetime(["2026-03-01", "2026-03-02"]), "description": ["NETFLIX"] * 2,
                        "merchant": ["NETFLIX"] * 2, "amount": [649.0, 649.0], "direction": "debit",
                        "category": "Entertainment & subscriptions"})
    out = detect(pd.concat([base, dup], ignore_index=True), SPEND)
    assert out["reason"].str.contains("twice").any()


# ------------------------------------------------------------------ forecast
def test_forecast_features_are_scale_free():
    s = np.array([100, 120, 90, 110, 130, 105, 115], float)
    a, b = make_features(s, 5), make_features(s * 1000, 5)
    assert a["features"] == pytest.approx(b["features"], nan_ok=True)


def test_forecaster_card_beats_baselines():
    fc = json.loads((ROOT / "models" / "forecaster_card.json").read_text())["results"]
    ours = fc["hist_gbm_global"]["WAPE_%"]
    assert all(ours < v["WAPE_%"] for k, v in fc.items() if k != "hist_gbm_global")


# ------------------------------------------------------------------ end to end
@pytest.mark.parametrize("path,cur", [(DEMO_IN, "INR"), (DEMO_REAL, "CZK")])
def test_end_to_end(path, cur, model, forecaster):
    stmt, sha = parse_upload(path.read_bytes(), path.name)
    a = analyse(stmt, sha, path.name, cur, Store(), model, forecaster)
    assert a.forecast and a.forecast["low"] <= a.forecast["point"] <= a.forecast["high"]
    assert a.personality["label"]
    assert len(monthly_spend(a.txns, SPEND)) >= 12


def test_pdf_statement_round_trip(tmp_path):
    """Write a text PDF statement with reportlab, then parse it back."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    rows = pd.read_csv(DEMO_REAL).head(60)
    path = tmp_path / "stmt.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    y = 800
    for r in rows.itertuples():
        amt = r._3 if pd.notna(r._3) else r._4
        c.setFont("Courier", 7)
        c.drawString(30, y, f"{r.Date}  {r.Narration[:50]:<50}  {amt:>10,.2f}  {r._5:>12,.2f}")
        y -= 11
        if y < 40:
            c.showPage()
            y = 800
    c.save()
    out = read_statement(path.read_bytes(), "stmt.pdf")
    assert len(out) == 60
    truth = np.where(rows["Withdrawal Amt"].notna(), "debit", "credit")
    assert (out["direction"].to_numpy()[1:] == truth[1:]).mean() > 0.95  # first row has no previous balance


@pytest.mark.parametrize("credit_first", [False, True])
def test_pdf_separate_debit_credit_columns(tmp_path, credit_first):
    """Borderless PDF with Debit / Credit / Balance columns (found live: rows were dropped or misread)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Table
    df = pd.read_csv(DEMO_IN).head(120).fillna(0.0)
    cols = ["date", "description", "credit", "debit", "balance"] if credit_first else list(df.columns)
    df = df[cols]
    path = tmp_path / "cols.pdf"
    SimpleDocTemplate(str(path), pagesize=A4).build([Table([cols] + df.astype(str).values.tolist())])
    out = read_statement(path.read_bytes(), "cols.pdf")
    assert len(out) == 120
    assert (out["direction"].to_numpy() == np.where(df["debit"] > 0, "debit", "credit")).all()
    assert np.allclose(out["amount"].to_numpy(), (df["debit"] + df["credit"]).to_numpy())
