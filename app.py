"""Where Did My Money Go? Streamlit entry point: page routing, sidebar and theme."""
import streamlit as st

st.set_page_config(page_title="Where Did My Money Go?", page_icon="💸", layout="wide",
                   initial_sidebar_state="auto")

from ui import pages, state  # noqa: E402
from ui import fx  # noqa: E402
from ui.theme import esc, inject_css  # noqa: E402

inject_css()
fx.install()

PAGES = {
    "home": st.Page(pages.home, title="Home", icon=":material/home:", default=True),
    "dashboard": st.Page(pages.dashboard, title="Dashboard", icon=":material/space_dashboard:", url_path="dashboard"),
    "merchants": st.Page(pages.merchants, title="Merchants & subscriptions", icon=":material/storefront:",
                         url_path="merchants"),
    "alerts": st.Page(pages.alerts, title="Unusual activity", icon=":material/crisis_alert:", url_path="alerts"),
    "forecast": st.Page(pages.forecast, title="Forecast & what-if", icon=":material/insights:", url_path="forecast"),
    "personality": st.Page(pages.personality, title="Personality", icon=":material/psychology:",
                           url_path="personality"),
    "transactions": st.Page(pages.transactions, title="Transactions", icon=":material/receipt_long:",
                            url_path="transactions"),
    "lab": st.Page(pages.model_lab, title="Model lab", icon=":material/science:", url_path="model-lab"),
    "data": st.Page(pages.data_page, title="Data & privacy", icon=":material/verified_user:", url_path="data"),
}
st.session_state["pages"] = PAGES

nav = st.navigation({
    "": [PAGES["home"]],
    "Your money": [PAGES[k] for k in ("dashboard", "merchants", "alerts", "forecast", "personality", "transactions")],
    "Under the hood": [PAGES["lab"], PAGES["data"]],
})

if "source" not in st.session_state:
    state.load_demo("india")  # every page has something to show; Home lets you switch or upload

with st.sidebar:
    src = st.session_state.get("source")
    if src:
        a = state.analysis()
        st.markdown(f'<div class="card" style="padding:14px 16px"><div class="eyebrow">Loaded</div>'
                    f'<div style="font-weight:700;margin-top:4px">{esc(src["label"])}</div>'
                    f'<div class="muted" style="font-size:.82rem">{len(a.txns):,} transactions · {esc(src["currency"])}'
                    f'</div></div>', unsafe_allow_html=True)
        st.write("")

nav.run()

with st.sidebar:
    st.markdown("---")
    st.caption("🔒 Your file stays in this browser session's memory and is gone when you close the tab.")
