"""Where Did My Money Go? - upload a bank statement, see where every rupee went."""
from __future__ import annotations

import html
import io
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from wdmmg.categoriser import build_pipeline, evaluate, load_or_train
from wdmmg.db import QUERIES
from wdmmg.merchants import CATEGORIES
from wdmmg.parser import read_statement
from wdmmg.pipeline import analyse
from wdmmg.synth import labelled_descriptions

ROOT = Path(__file__).resolve().parent
SAMPLE_CSV = ROOT / "data" / "sample_statement.csv"

st.set_page_config(page_title="Where Did My Money Go?", page_icon="💸", layout="wide",
                   initial_sidebar_state="expanded")

PALETTE = {
    "Food & Dining": "#FF6B6B", "Groceries": "#4ECDC4", "Travel": "#5B8DEF", "Shopping": "#FFB547",
    "Subscriptions": "#B07CFF", "Bills & Utilities": "#7A8CA8", "Entertainment": "#FF7AC6",
    "Health": "#3DDC97", "Rent": "#8E9AAF", "Transfers": "#4A5568", "Income": "#3DDC97",
}

# ---------------------------------------------------------------- styles & animation
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText { font-family: 'Inter', sans-serif; }
.block-container { padding-top: 1.6rem; max-width: 1350px; }
@keyframes rise { from { opacity: 0; transform: translateY(18px);} to { opacity: 1; transform: none;} }
@keyframes shimmer { 0% { background-position: 0% 50%; } 100% { background-position: 200% 50%; } }
@keyframes pulse { 0%,100% { box-shadow: 0 0 0 0 rgba(124,92,255,.35);} 50% { box-shadow: 0 0 0 12px rgba(124,92,255,0);} }
.brand { font-size: 2.4rem; font-weight: 800; letter-spacing: -0.03em; line-height: 1.1;
  background: linear-gradient(90deg,#7C5CFF,#FF6B9D,#FFB547,#7C5CFF); background-size: 200% auto;
  -webkit-background-clip: text; -webkit-text-fill-color: transparent; animation: shimmer 6s linear infinite; }
.sub { color: #9AA0B8; margin-top: .25rem; animation: rise .6s ease both; }
.kpi { background: linear-gradient(145deg, rgba(255,255,255,.06), rgba(255,255,255,.02));
  border: 1px solid rgba(255,255,255,.08); border-radius: 18px; padding: 18px 20px; height: 100%;
  backdrop-filter: blur(8px); animation: rise .6s ease both; transition: transform .25s ease, border-color .25s ease; }
.kpi:hover { transform: translateY(-4px); border-color: rgba(124,92,255,.55); }
.kpi .label { color:#9AA0B8; font-size:.78rem; text-transform: uppercase; letter-spacing:.08em; }
.kpi .value { font-size: 1.75rem; font-weight: 800; margin-top: 4px; }
.kpi .delta { font-size: .85rem; margin-top: 2px; }
.up { color: #FF6B6B; } .down { color: #3DDC97; } .muted { color:#9AA0B8; }
.k1 { animation-delay: .05s } .k2 { animation-delay: .15s } .k3 { animation-delay: .25s } .k4 { animation-delay: .35s }
.persona { border-radius: 22px; padding: 28px; text-align: center; animation: rise .7s ease both, pulse 3s ease-in-out 1s 3;
  background: radial-gradient(circle at top, rgba(124,92,255,.35), rgba(21,24,41,.9) 70%); border: 1px solid rgba(124,92,255,.4); }
.persona .emoji { font-size: 4rem; } .persona h2 { margin: .3rem 0; }
.chip { display:inline-block; padding: 4px 10px; border-radius: 999px; font-size:.78rem; margin: 2px;
  background: rgba(124,92,255,.15); border: 1px solid rgba(124,92,255,.35); }
div[data-testid="stTabs"] button { font-weight: 600; }
div[data-testid="stPlotlyChart"] { animation: rise .7s ease both; }
section[data-testid="stSidebar"] { border-right: 1px solid rgba(255,255,255,.06); }
</style>
""", unsafe_allow_html=True)


def inr(x: float) -> str:
    """Indian digit grouping: 1,23,456."""
    x = round(float(x))
    s, neg = str(abs(x)), x < 0
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'-' if neg else ''}₹{s}"


def hero(amount: float, merchant: str, month_label: str, n_orders: int) -> None:
    """Animated count-up headline (the hook)."""
    merchant = html.escape(merchant.title())
    st.iframe(f"""
    <div style="font-family:Inter,sans-serif;color:#E8E9F3;padding:22px 26px;border-radius:22px;
      background:linear-gradient(120deg,rgba(124,92,255,.22),rgba(255,107,157,.14));
      border:1px solid rgba(255,255,255,.08);opacity:0;transform:translateY(14px);
      animation:in .7s ease forwards;">
      <div style="color:#9AA0B8;font-size:14px;letter-spacing:.06em;text-transform:uppercase">{month_label}</div>
      <div style="font-size:30px;font-weight:800;margin-top:6px;line-height:1.25">
        You spent <span id="amt" style="background:linear-gradient(90deg,#FFB547,#FF6B9D);
        -webkit-background-clip:text;-webkit-text-fill-color:transparent">₹0</span>
        on <span style="color:#FFB547">{merchant}</span> this month 😳</div>
      <div style="color:#9AA0B8;margin-top:6px;font-size:15px">That's {n_orders} orders. Here's where the rest went.</div>
    </div>
    <style>@keyframes in{{to{{opacity:1;transform:none}}}}</style>
    <script>
      const target = {amount:.0f}, el = document.getElementById('amt'), t0 = performance.now(), dur = 1600;
      const fmt = n => '₹' + Math.round(n).toLocaleString('en-IN');
      function tick(t) {{ const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
        el.textContent = fmt(target * e); if (p < 1) requestAnimationFrame(tick); }}
      requestAnimationFrame(tick);
    </script>""", height=150)


def kpi(col, label: str, value: str, delta: str = "", cls: str = "muted", idx: int = 1) -> None:
    col.markdown(f'<div class="kpi k{idx}"><div class="label">{label}</div><div class="value">{value}</div>'
                 f'<div class="delta {cls}">{delta}</div></div>', unsafe_allow_html=True)


def style(fig: go.Figure, h: int = 380) -> go.Figure:
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      height=h, margin=dict(l=10, r=10, t=40, b=10), font=dict(family="Inter"),
                      legend=dict(orientation="h", y=-0.15), hoverlabel=dict(font_family="Inter"),
                      transition=dict(duration=600, easing="cubic-in-out"))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)")
    return fig


# ---------------------------------------------------------------- model + data
@st.cache_resource(show_spinner="Training the categoriser…")
def base_model():
    return load_or_train()


def current_model():
    """Base model, or one retrained with the user's corrections."""
    m = st.session_state.get("custom_model")
    return base_model() if m is None else m


@st.cache_data(show_spinner=False)
def parse(data: bytes, name: str) -> pd.DataFrame:
    return read_statement(io.BytesIO(data), name)


@st.cache_data(show_spinner=False)
def model_metrics() -> dict:
    ev = evaluate()
    return {k: v for k, v in ev.items() if k != "report"}


with st.sidebar:
    st.markdown("### 💸 Where Did My Money Go?")
    up = st.file_uploader("Upload a bank statement", type=["csv", "pdf"],
                          help="CSV with date / description / amount (or debit+credit) columns, or a text-based PDF.")
    st.caption("🔒 Processed in memory for this session only. Nothing is stored.")
    st.download_button("⬇️ Sample CSV to try", SAMPLE_CSV.read_bytes(), "sample_statement.csv", "text/csv",
                       width="stretch")

if up is not None:
    data, name = up.getvalue(), up.name
else:
    data, name = SAMPLE_CSV.read_bytes(), "sample_statement.csv"

try:
    statement = parse(data, name)
except Exception as e:  # show the reason instead of a stack trace
    st.error(f"Couldn't read **{name}**: {e}")
    st.stop()

if statement.empty:
    st.warning("No transactions found in that file.")
    st.stop()

with st.spinner("Categorising, querying, forecasting…"):
    res = analyse(statement, current_model())
txns = res.txns
months = sorted(txns["date"].dt.strftime("%Y-%m").unique(), reverse=True)

with st.sidebar:
    month = st.selectbox("Month", months, format_func=lambda m: pd.Period(m).strftime("%B %Y"))
    st.markdown("---")
    st.markdown(f"**{len(txns):,}** transactions · **{len(months)}** months")
    st.markdown(f"Source: `{name}`" + ("  _(synthetic demo)_" if up is None else ""))

# ---------------------------------------------------------------- header
st.markdown('<div class="brand">Where did my money go?</div>'
            '<div class="sub">Upload a statement. Find out the uncomfortable truth.</div>', unsafe_allow_html=True)
st.write("")

ms = res.insights["monthly_summary"].set_index("month")
cm = res.insights["category_mom"]
tm = res.insights["top_merchants"]
cur = ms.loc[month]
month_label = pd.Period(month).strftime("%B %Y")

top = tm[(tm["month"] == month) & (tm["category"].isin(["Food & Dining", "Shopping", "Entertainment", "Travel"]))]
if not top.empty:
    t = top.iloc[0]
    hero(t["spend"], t["merchant"], month_label, int(t["visits"]))

c1, c2, c3, c4 = st.columns(4)
mom = cur["mom_change_pct"]
kpi(c1, "Spent this month", inr(cur["spend"]),
    "first month" if pd.isna(mom) else f"{'▲' if mom > 0 else '▼'} {abs(mom):.1f}% vs last month",
    "muted" if pd.isna(mom) else ("up" if mom > 0 else "down"), 1)
sr = cur["savings_rate_pct"]
kpi(c2, "Savings rate", "n/a" if pd.isna(sr) else f"{sr:.0f}%",
    f"Income {inr(cur['income'])}", "down" if (not pd.isna(sr) and sr >= 20) else "up", 2)
fc = res.forecast
kpi(c3, f"Forecast · {pd.Period(fc['month']).strftime('%b %Y') if fc['month'] else '-'}", inr(fc["total"]),
    f"backtest MAPE {res.backtest['mape']:.1f}%" if res.backtest["mape"] is not None else "needs 8+ months for backtest",
    "muted", 3)
p = res.personality
kpi(c4, "Spending personality", f"{p['emoji']} {p['label'].replace('The ', '')}", "see Personality tab", "muted", 4)
st.write("")

tabs = st.tabs(["📊 Overview", "🏪 Merchants & subscriptions", "🔮 Forecast", "🧬 Personality",
                "🧾 Transactions", "🛠️ Under the hood"])

# ---------------------------------------------------------------- overview
with tabs[0]:
    left, right = st.columns([1, 1.4])
    month_cats = cm[(cm["month"] == month) & (cm["category"] != "Transfers")]
    with left:
        fig = px.pie(month_cats, names="category", values="spend", hole=.62, color="category",
                     color_discrete_map=PALETTE, title=f"Where it went · {month_label}")
        fig.update_traces(textinfo="percent", hovertemplate="%{label}<br>₹%{value:,.0f}<extra></extra>",
                          marker=dict(line=dict(color="#0B0D17", width=3)), sort=True)
        fig.add_annotation(text=f"<b>{inr(cur['spend'])}</b><br><span style='font-size:11px'>spent</span>",
                           showarrow=False, font=dict(size=18))
        st.plotly_chart(style(fig, 400), width="stretch")
    with right:
        movers = month_cats.dropna(subset=["mom_change_pct"]).copy()
        movers["delta"] = movers["spend"] - movers["prev_spend"]
        movers = movers.sort_values("delta")
        fig = go.Figure(go.Bar(x=movers["delta"], y=movers["category"], orientation="h",
                               marker_color=["#3DDC97" if d < 0 else "#FF6B6B" for d in movers["delta"]],
                               text=[f"{'+' if d > 0 else ''}{inr(d)} ({c:+.0f}%)" for d, c in
                                     zip(movers["delta"], movers["mom_change_pct"])],
                               textposition="outside", hovertemplate="%{y}: %{text}<extra></extra>"))
        fig.update_layout(title="What changed vs last month")
        st.plotly_chart(style(fig, 400), width="stretch")

    trend = cm[cm["category"] != "Transfers"]
    fig = px.bar(trend, x="month", y="spend", color="category", color_discrete_map=PALETTE,
                 title="Monthly spend by category", category_orders={"category": CATEGORIES})
    fig.add_scatter(x=ms.index, y=ms["spend_3m_avg"], mode="lines", name="3-month avg",
                    line=dict(color="white", width=2, dash="dot"))
    fig.update_traces(hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>")
    st.plotly_chart(style(fig, 430), width="stretch")

    dr = res.insights["daily_running"]
    prev_month = (pd.Period(month) - 1).strftime("%Y-%m")
    fig = go.Figure()
    for m_, name_, colr in [(prev_month, "Last month", "rgba(154,160,184,.6)"), (month, "This month", "#7C5CFF")]:
        d = dr[dr["month"] == m_]
        if d.empty:
            continue
        fig.add_scatter(x=pd.to_datetime(d["txn_date"]).dt.day, y=d["cumulative"], mode="lines", name=name_,
                        line=dict(color=colr, width=3, shape="hv"), fill="tozeroy" if m_ == month else None,
                        fillcolor="rgba(124,92,255,.12)", hovertemplate="Day %{x}: ₹%{y:,.0f}<extra></extra>")
    fig.update_layout(title="Spend burn-up through the month", xaxis_title="Day of month")
    st.plotly_chart(style(fig, 360), width="stretch")

# ---------------------------------------------------------------- merchants
with tabs[1]:
    left, right = st.columns([1.3, 1])
    with left:
        mt = tm[tm["month"] == month].sort_values("spend")
        fig = px.bar(mt, x="spend", y="merchant", color="category", orientation="h", color_discrete_map=PALETTE,
                     text=mt["visits"].map(lambda v: f"{v}×"), title=f"Top 10 merchants · {month_label}")
        fig.update_traces(textposition="inside", hovertemplate="%{y}<br>₹%{x:,.0f}<extra></extra>")
        fig.update_layout(yaxis=dict(categoryorder="total ascending"))
        st.plotly_chart(style(fig, 470), width="stretch")
    with right:
        wd = res.insights["weekday_pattern"]
        wd["day"] = wd["dow"].map(dict(enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"])))
        fig = px.bar(wd, x="day", y="spend", title="Discretionary spend by weekday (all months)",
                     color="spend", color_continuous_scale=["#2A2F4F", "#7C5CFF", "#FF6B9D"])
        fig.update_coloraxes(showscale=False)
        fig.update_traces(hovertemplate="%{x}: ₹%{y:,.0f}<extra></extra>")
        st.plotly_chart(style(fig, 470), width="stretch")

    rec = res.insights["recurring"]
    st.markdown("#### 🔁 Recurring charges detected")
    if rec.empty:
        st.info("No recurring charges found (need at least 3 months of data).")
    else:
        st.markdown(f"These cost you about **{inr(rec['yearly_cost'].sum())} a year**. Still using all of them?")
        st.dataframe(rec, hide_index=True, width="stretch", column_config={
            "avg_amount": st.column_config.NumberColumn("Avg charge", format="₹%d"),
            "yearly_cost": st.column_config.ProgressColumn("Yearly cost", format="₹%d", min_value=0,
                                                           max_value=float(rec["yearly_cost"].max())),
            "months": st.column_config.NumberColumn("Months seen"),
        })
    st.markdown("#### 💥 Biggest one-off purchases")
    st.dataframe(res.insights["biggest_purchases"], hide_index=True, width="stretch", column_config={
        "amount": st.column_config.NumberColumn("Amount", format="₹%.0f"),
        "percentile": st.column_config.NumberColumn("Percentile", format="%.1f"),
    })

# ---------------------------------------------------------------- forecast
with tabs[2]:
    hist = fc.get("history")
    bt = res.backtest
    if hist is None or len(hist) == 0:
        st.info("Not enough complete months to forecast yet.")
    else:
        fig = go.Figure()
        x = [str(i) for i in hist.index]
        fig.add_scatter(x=x, y=hist.values, mode="lines+markers", name="Actual",
                        line=dict(color="#7C5CFF", width=3), hovertemplate="%{x}: ₹%{y:,.0f}<extra></extra>")
        if not bt["rows"].empty:
            fig.add_scatter(x=bt["rows"]["month"], y=bt["rows"]["forecast"], mode="lines+markers",
                            name="Backtest forecast", line=dict(color="#FFB547", dash="dot"))
        fig.add_scatter(x=[x[-1], fc["month"]], y=[hist.values[-1], fc["total"]], mode="lines+markers",
                        name="Next month", line=dict(color="#FF6B9D", width=3, dash="dash"),
                        marker=dict(size=[0, 14], symbol="star"))
        fig.update_layout(title="Monthly spend (excl. transfers) and forecast")
        st.plotly_chart(style(fig, 420), width="stretch")
        a, b, c = st.columns(3)
        kpi(a, "Next month forecast", inr(fc["total"]), pd.Period(fc["month"]).strftime("%B %Y"), "muted", 1)
        if bt["mape"] is not None:
            kpi(b, "Model MAPE (6-mo backtest)", f"{bt['mape']:.1f}%", "lower is better", "muted", 2)
            kpi(c, "Naive baseline MAPE", f"{bt['naive_mape']:.1f}%", "“same as last month”", "muted", 3)
        st.write("")
        bc = pd.DataFrame({"category": list(fc["by_category"]), "forecast": list(fc["by_category"].values())})
        fig = px.bar(bc, x="category", y="forecast", color="category", color_discrete_map=PALETTE,
                     title="Forecast by category")
        fig.update_layout(showlegend=False)
        fig.update_traces(hovertemplate="%{x}: ₹%{y:,.0f}<extra></extra>")
        st.plotly_chart(style(fig, 360), width="stretch")
        st.caption("Per-category ridge regression on trend, last month, 3-month mean and a festive-season flag, "
                   "blended 70/30 with the 3-month mean. Trailing partial months are excluded.")

# ---------------------------------------------------------------- personality
with tabs[3]:
    left, right = st.columns([1, 1.2])
    with left:
        st.markdown(f'<div class="persona"><div class="emoji">{p["emoji"]}</div><h2>{p["label"]}</h2>'
                    f'<p class="muted">{p["blurb"]}</p>'
                    f'<span class="chip">Savings rate {p["savings_rate"]:.0%}</span>'
                    f'<span class="chip">Top: {p["shares"].index[0] if len(p["shares"]) else "-"}</span></div>',
                    unsafe_allow_html=True)
    with right:
        sh = p["shares"]
        if len(sh):
            fig = go.Figure(go.Scatterpolar(r=list(sh.values * 100) + [sh.values[0] * 100],
                                            theta=list(sh.index) + [sh.index[0]], fill="toself",
                                            line=dict(color="#7C5CFF"), fillcolor="rgba(124,92,255,.3)",
                                            hovertemplate="%{theta}: %{r:.1f}%<extra></extra>"))
            fig.update_layout(title="Share of discretionary spend", polar=dict(
                bgcolor="rgba(0,0,0,0)", radialaxis=dict(ticksuffix="%", gridcolor="rgba(255,255,255,.1)"),
                angularaxis=dict(gridcolor="rgba(255,255,255,.1)")))
            st.plotly_chart(style(fig, 420), width="stretch")
    st.caption("Label comes from each category's share of discretionary spend (excludes rent, bills and transfers) "
               "against thresholds, and falls back to savings rate.")

# ---------------------------------------------------------------- transactions + teach the model
with tabs[4]:
    st.markdown("Wrong category? Fix it below and press **Teach the model**: it retrains on your corrections "
                "and re-runs every insight.")
    view = txns[txns["date"].dt.strftime("%Y-%m") == month].copy()
    q = st.text_input("🔎 Search", placeholder="zomato, uber, amazon…")
    if q:
        view = view[view["description"].str.contains(q, case=False, regex=False)]
    view = view.sort_values("confidence")
    edited = st.data_editor(
        view[["date", "description", "amount", "direction", "category", "confidence"]],
        hide_index=True, width="stretch", height=420, key="editor",
        disabled=["date", "description", "amount", "direction", "confidence"],
        column_config={
            "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "amount": st.column_config.NumberColumn("Amount", format="₹%.2f"),
            "category": st.column_config.SelectboxColumn("Category", options=CATEGORIES + ["Income"]),
            "confidence": st.column_config.ProgressColumn("Model confidence", min_value=0, max_value=1, format="%.2f"),
        })
    a, b = st.columns([1, 1])
    changed = edited[edited["category"] != view["category"]]
    if a.button(f"🧠 Teach the model ({len(changed)} correction{'s' if len(changed) != 1 else ''})",
                disabled=changed.empty, type="primary", width="stretch"):
        fixes = st.session_state.setdefault("fixes", [])
        fixes += [{"description": d, "category": c} for d, c in zip(changed["description"], changed["category"])
                  if c != "Income"]
        train_df = pd.concat([labelled_descriptions()[["description", "category"]]]
                             + [pd.DataFrame(fixes)] * 5, ignore_index=True)  # upweight user labels
        st.session_state["custom_model"] = build_pipeline().fit(train_df["description"], train_df["category"])
        st.toast(f"Learned {len(changed)} correction(s). Re-running insights…", icon="🧠")
        st.rerun()
    b.download_button("⬇️ Download categorised CSV", txns.drop(columns=["true_category"], errors="ignore")
                      .to_csv(index=False).encode(), "categorised_transactions.csv", "text/csv",
                      width="stretch")

# ---------------------------------------------------------------- under the hood
with tabs[5]:
    met = model_metrics()
    a, b, c, d = st.columns(4)
    kpi(a, "Categoriser accuracy", f"{met['seen_merchant_accuracy']:.1%}", "held-out transactions", "muted", 1)
    kpi(b, "Unseen-merchant accuracy", f"{met['unseen_merchant_accuracy']:.1%}", "zero-shot, grouped CV", "muted", 2)
    kpi(c, "Forecast MAPE", f"{bt['mape']:.1f}%" if bt["mape"] is not None else "n/a", "6-month rolling backtest",
        "muted", 3)
    if "true_category" in txns:
        deb = txns[txns["direction"] == "debit"]
        kpi(d, "Accuracy on this file", f"{(deb['category'] == deb['true_category']).mean():.1%}",
            "against synthetic ground truth", "muted", 4)
    st.write("")
    st.markdown("**Pipeline:** statement → pandas parser (CSV/PDF) → TF-IDF word + char n-grams → logistic "
                "regression → SQLite (in memory) → SQL window-function queries → ridge forecast → Streamlit")
    for qname, sql in QUERIES.items():
        with st.expander(f"SQL · {qname}"):
            st.code(sql, language="sql")
            st.dataframe(res.insights[qname].head(20), hide_index=True, width="stretch")
