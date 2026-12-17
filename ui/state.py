"""Session state: the loaded statement, its analysis, the per-session database and cached models."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from wdmmg.categoriser import load_model, model_card
from wdmmg.forecast import SpendForecaster
from wdmmg.parser import StatementError
from wdmmg.pipeline import Analysis, analyse, parse_upload
from wdmmg.store import Store

ROOT = Path(__file__).resolve().parent.parent
DEMOS = {
    "berka": {"file": ROOT / "data" / "demo" / "berka_account_3948.csv", "currency": "CZK",
              "title": "Real bank account", "badge": "REAL DATA",
              "desc": "523 real transactions of one anonymised Czech bank customer, 1993–1998 (Berka PKDD'99)."},
    "india": {"file": ROOT / "data" / "demo" / "illustrative_india.csv", "currency": "INR",
              "title": "Indian UPI statement", "badge": "ILLUSTRATIVE",
              "desc": "Two years of UPI / card / NEFT narrations for a Bengaluru professional. Synthetic, for demo only."},
}


@st.cache_resource(show_spinner="Loading the categoriser…")
def categoriser():
    return load_model()


@st.cache_resource(show_spinner=False)
def forecaster():
    return SpendForecaster.load()


@st.cache_data(show_spinner=False)
def card() -> dict:
    return model_card()


def store() -> Store:
    if "store" not in st.session_state:
        st.session_state["store"] = Store()  # private in-memory DB per browser session
    return st.session_state["store"]


def load(data: bytes, filename: str, currency: str, label: str) -> bool:
    """Parse + analyse a statement and keep it in the session. Returns False (and shows why) on bad input."""
    try:
        stmt, sha = parse_upload(data, filename)
    except StatementError as e:
        st.error(f"**{filename}** couldn't be read: {e}")
        return False
    st.session_state["source"] = {"data": data, "filename": filename, "currency": currency, "label": label,
                                  "sha": sha, "statement": stmt}
    refresh()
    return True


def load_demo(key: str) -> None:
    d = DEMOS[key]
    load(d["file"].read_bytes(), d["file"].name, d["currency"], f"{d['title']} · {d['badge'].lower()}")


def refresh() -> None:
    src = st.session_state.get("source")
    if not src:
        return
    with st.spinner("Categorising · querying · forecasting…"):
        st.session_state["analysis"] = analyse(src["statement"], src["sha"], src["filename"], src["currency"],
                                               store(), categoriser(), forecaster())


def analysis() -> Analysis | None:
    return st.session_state.get("analysis")


def currency() -> str:
    return st.session_state.get("source", {}).get("currency", "INR")


def require_analysis() -> Analysis:
    a = analysis()
    if a is None:
        load_demo("india")
        a = analysis()
    return a
