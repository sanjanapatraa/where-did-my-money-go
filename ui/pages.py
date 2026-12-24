"""All pages of the app. Each function renders one page."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from wdmmg.categoriser import LOW_CONFIDENCE, explain
from wdmmg.datasets import INFLOW, SPEND, TAXONOMY
from wdmmg.store import QUERIES

from . import scenes, state
from .theme import PALETTE, countup_hero, esc, is_phone, kpi, money, page_header, section, style, ticker

ROOT = state.ROOT
MONTHS_FMT = "%B %Y"


def _month_label(m: str) -> str:
    return pd.Period(m).strftime(MONTHS_FMT)


def _pick_month(a) -> str:
    months = sorted(a.insights["monthly_summary"]["month"], reverse=True)
    default = st.session_state.get("month", months[0])
    if default not in months:
        default = months[0]
    m = st.sidebar.selectbox("Month", months, index=months.index(default), format_func=_month_label, key="month_pick")
    st.session_state["month"] = m
    return m


def _safe_csv(df: pd.DataFrame) -> bytes:
    """CSV export hardened against spreadsheet formula injection (cells starting with = + - @)."""
    out = df.copy()
    for c in out.select_dtypes(include=["object", "string"]).columns:
        out[c] = out[c].astype(str).map(lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v)
    return out.to_csv(index=False).encode()


# ====================================================================== home
def home():
    st.markdown("""
    <div class="hero"><div class="orb"></div>
      <div class="chips"><div class="chip">🍔 ZOMATO → <b>Food &amp; dining</b></div><div class="chip">🔁 Netflix · <i>₹649 every month</i></div>
        <div class="chip">📈 Next month · <u>forecast ± range</u></div></div>
      <div class="eyebrow">Personal finance intelligence</div>
      <h1>Where did my<br><span class="grad">money go?</span></h1>
      <p>Drop in a bank statement. An NLP model reads every cryptic UPI narration, SQL slices your spending,
      a forecaster trained on 4,500 real bank accounts predicts next month, and you find out the
      uncomfortable truth about your food delivery habit.</p>
    </div>""", unsafe_allow_html=True)
    items = ["<em>01</em>NLP reads cryptic UPI narrations", "<em>02</em>94% accuracy on hand-labelled data",
             "<em>03</em>SQL window functions", "<em>04</em>Forecaster trained on 4,500 real accounts",
             "<em>05</em>Explainable anomaly alerts", "<em>06</em>Teach it, it learns your merchants",
             "<em>07</em>Nothing leaves your browser session"]
    track = "".join(f"<span>{i}</span>" for i in items * 2)
    st.markdown(f'<div class="marquee"><div class="track">{track}</div></div>', unsafe_allow_html=True)

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        section("Upload your statement", "CSV or text PDF · max 10 MB · processed in memory, never stored")
        up = st.file_uploader("Statement", type=["csv", "pdf"], label_visibility="collapsed")
        cur = st.selectbox("Currency", ["INR", "USD", "EUR", "GBP", "CZK"], index=0)
        if up is not None and st.button("Analyse my statement", type="primary", width="stretch"):
            if state.load(up.getvalue(), up.name, cur, "Your statement"):
                st.switch_page(st.session_state["pages"]["dashboard"])
        st.caption("Columns are detected by name: Date / Txn Date, Narration / Description / Particulars, "
                   "Withdrawal & Deposit (or Debit & Credit, or one signed Amount). Dates are read day-first.")
    with right:
        section("Or explore a demo")
        for key, d in state.DEMOS.items():
            tone = "ok" if d["badge"] == "REAL DATA" else "warn"
            st.markdown(f'<div class="card"><span class="pill {tone}">{esc(d["badge"])}</span>'
                        f'<h4 style="margin:.6rem 0 .2rem">{esc(d["title"])}</h4>'
                        f'<div class="muted" style="font-size:.92rem">{esc(d["desc"])}</div></div>',
                        unsafe_allow_html=True)
            if st.button(f"Open the {d['badge'].lower()} demo →", key=f"demo_{key}", width="stretch"):
                state.load_demo(key)
                st.switch_page(st.session_state["pages"]["dashboard"])
            st.write("")

    section("How it works", "pick a step to watch it run on the loaded statement")
    a, cd = state.analysis(), state.card()
    if a is not None and cd:
        fc_card = json.loads((ROOT / "models" / "forecaster_card.json").read_text())
        data = scenes.demo_data(a, state.categoriser(), lambda v: money(v, state.currency()), cd, fc_card, len(QUERIES))
        st.iframe(scenes.build(data), height="content")

    cd = state.card()
    if cd:
        section("Measured, not claimed", "independent test sets · see Model lab")
        r = cd["test_results"]
        fc = json.loads((ROOT / "models" / "forecaster_card.json").read_text())
        c = st.columns(4)
        kpi(c[0], "Categoriser accuracy", f"{r['overall']['accuracy']:.1%}", "hand-labelled Indian test set", "good", 1)
        kpi(c[1], "Macro F1 (20 classes)", f"{r['overall']['macro_f1']:.3f}", "every category weighted equally", "muted", 2)
        gb, best = fc["results"]["hist_gbm_global"], min(
            (v["WAPE_%"] for k, v in fc["results"].items() if k != "hist_gbm_global"))
        kpi(c[2], "Forecast error (WAPE)", f"{gb['WAPE_%']:.1f}%", f"best baseline {best:.1f}%", "good", 3)
        kpi(c[3], "Training data", f"{cd['training_rows']:,}", "labelled narrations, 3 public sources", "muted", 4)



def _interactive(a, m, cur, row, mc) -> None:
    """The dashboard's interactive layer: money flow, a zoomable breakdown, a drill-down and a calendar."""
    t = a.txns.assign(month=a.txns["date"].dt.strftime("%Y-%m"))
    tm_ = t[t["month"] == m]
    spend_t = tm_[(tm_["direction"] == "debit") & tm_["category"].isin(SPEND)]

    # ---- money flow (Sankey): where this month's income went
    inflow = tm_[(tm_["direction"] == "credit") & tm_["category"].isin(INFLOW)].groupby("category")["amount"].sum()
    out = spend_t.groupby("category")["amount"].sum().sort_values(ascending=False)
    if len(out) > 8:
        out = pd.concat([out.head(8), pd.Series({"Other spend": out.iloc[8:].sum()})])
    moved = float(row["moved_out"])
    total_in = float(inflow.sum())
    saved = max(0.0, total_in - float(out.sum()) - moved)
    if total_in > 0 and not out.empty:
        section("Money flow", "where this month's income went · hover any stream")
        src_names = list(inflow.index)
        mid = len(src_names)
        sinks = list(out.index) + (["Moved, not spent"] if moved > 0 else []) + (["Saved"] if saved > 0 else [])
        labels = src_names + ["This month"] + sinks
        vals_sink = list(out.values) + ([moved] if moved > 0 else []) + ([saved] if saved > 0 else [])
        colors = [PALETTE.get(n, "#34D399") for n in src_names] + ["#8B5CF6"] + \
                 [PALETTE.get(n, "#94A3B8") for n in out.index] + (["#22D3EE"] if moved > 0 else []) + \
                 (["#34D399"] if saved > 0 else [])

        def rgba(h, al=.35):
            h = h.lstrip("#")
            return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{al})"
        fig = go.Figure(go.Sankey(
            arrangement="snap", valueformat=",.0f",
            node=dict(label=labels, color=colors, pad=18, thickness=16, line=dict(width=0),
                      hovertemplate="<b>%{label}</b><br>%{value:,.0f}<extra></extra>"),
            link=dict(source=list(range(mid)) + [mid] * len(sinks),
                      target=[mid] * mid + list(range(mid + 1, mid + 1 + len(sinks))),
                      value=list(inflow.values) + vals_sink,
                      color=[rgba(c) for c in colors[:mid]] + [rgba(c) for c in colors[mid + 1:]],
                      hovertemplate="%{source.label} → %{target.label}<br><b>%{value:,.0f}</b><extra></extra>")))
        style(fig, 520 if is_phone() else 420, legend=False)
        if is_phone():
            fig.update_traces(textfont=dict(size=9), node=dict(pad=12, thickness=12))
        st.plotly_chart(fig, width="stretch")

    left, right = st.columns([1, 1], gap="medium")
    # ---- zoomable sunburst: category -> merchant
    with left:
        if not spend_t.empty:
            g = spend_t.groupby(["category", "merchant"], as_index=False)["amount"].sum()
            g["rank"] = g.groupby("category")["amount"].rank(ascending=False, method="first")
            g.loc[g["rank"] > 6, "merchant"] = "Others"
            g = g.groupby(["category", "merchant"], as_index=False)["amount"].sum()
            fig = px.sunburst(g, path=["category", "merchant"], values="amount", color="category",
                              color_discrete_map=PALETTE, maxdepth=2)
            fig.update_traces(insidetextorientation="radial", marker=dict(line=dict(color="#0A0B16", width=2)),
                              hovertemplate="<b>%{label}</b><br>%{value:,.0f} · %{percentParent:.0%} of %{parent}<extra></extra>")
            fig.update_layout(title="Click a slice to zoom in")
            st.plotly_chart(style(fig, 460, legend=False), width="stretch")

    # ---- drill-down into one category (click a bar above, or pick here)
    with right:
        cats = [c for c in out.index if c in SPEND] or SPEND
        cur_cat = st.session_state.get("drill_cat")
        if cur_cat not in cats:
            cur_cat = cats[0]
        pick = st.pills("Drill into", cats, default=cur_cat, key=f"pill_{m}_{cur_cat}", label_visibility="collapsed")
        cat = pick or cur_cat
        st.session_state["drill_cat"] = cat
        d = spend_t[spend_t["category"] == cat]
        prev_m = str(pd.Period(m) - 1)
        prev_total = t[(t["month"] == prev_m) & (t["category"] == cat) & (t["direction"] == "debit")]["amount"].sum()
        col = PALETTE.get(cat, "#8B5CF6")
        delta = (d["amount"].sum() - prev_total) / prev_total * 100 if prev_total else None
        st.markdown(
            f'<div class="card drill" style="--c:{col}"><div class="eyebrow" style="color:{col}">Drill-down</div>'
            f'<h3 style="margin:.2rem 0 .6rem">{esc(cat)}</h3><div class="drill-grid">'
            f'<div><div class="label">Spent</div><div class="v">{esc(money(d["amount"].sum(), cur))}</div></div>'
            f'<div><div class="label">Payments</div><div class="v">{len(d)}</div></div>'
            f'<div><div class="label">Average</div><div class="v">{esc(money(d["amount"].mean() if len(d) else 0, cur))}</div></div>'
            f'<div><div class="label">vs last month</div><div class="v {"up" if (delta or 0) > 0 else "down"}">'
            f'{"–" if delta is None else f"{delta:+.0f}%"}</div></div></div></div>', unsafe_allow_html=True)
        if not d.empty:
            dm = d.groupby("merchant")["amount"].agg(["sum", "count"]).sort_values("sum").tail(6)
            fig = go.Figure(go.Bar(x=dm["sum"], y=dm.index, orientation="h", marker=dict(color=col, cornerradius=6),
                                   text=[money(v, cur) for v in dm["sum"]], textposition="outside",
                                   customdata=dm["count"], hovertemplate="%{y}: %{text} · %{customdata} payments<extra></extra>"))
            fig.update_layout(title=f"Who got your {cat.lower()} money", bargap=.35)
            style(fig, 110 + 42 * len(dm), legend=False)
            fig.update_xaxes(visible=False, range=[0, dm["sum"].max() * 1.35])
            st.plotly_chart(fig, width="stretch")

    # ---- spending calendar: click a day to see what happened
    if not spend_t.empty:
        section("Spending calendar", "every day of the month · click a day to see its payments")
        days = pd.date_range(pd.Period(m).start_time, pd.Period(m).end_time.normalize(), freq="D")
        daily = spend_t.groupby(spend_t["date"].dt.normalize())["amount"].sum().reindex(days, fill_value=0)
        first_wd = days[0].weekday()
        week = [(i + first_wd) // 7 for i in range(len(days))]
        mx = max(daily.max(), 1)
        fig = go.Figure(go.Scatter(
            x=[dd.weekday() for dd in days], y=week, mode="markers+text", text=[str(dd.day) for dd in days],
            customdata=np.column_stack([[dd.strftime("%Y-%m-%d") for dd in days], [money(v, cur) for v in daily.values]]),
            textfont=dict(size=12, color="rgba(255,255,255,.9)"),
            marker=dict(symbol="square", size=54, color=np.sqrt(daily.values), cmin=0, cmax=np.sqrt(mx),
                        colorscale=[[0, "#1A1838"], [.3, "#4C1D95"], [.65, "#DB2777"], [1, "#FBBF24"]],
                        line=dict(color="rgba(255,255,255,.08)", width=1), showscale=False),
            selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=.55)),
            hovertemplate="%{customdata[0]}<br><b>%{customdata[1]}</b> spent<extra></extra>"))
        fig.update_xaxes(tickvals=list(range(7)), ticktext=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                         side="top", showgrid=False, range=[-.6, 6.6])
        fig.update_yaxes(visible=False, autorange="reversed", range=[max(week) + .6, -.6])
        fig.update_layout(clickmode="event+select", dragmode=False)
        style(fig, 90 + 68 * (max(week) + 1), legend=False)
        fig.update_layout(margin=dict(l=8, r=8, t=30, b=8))
        ev = st.plotly_chart(fig, width="stretch", on_select="rerun", selection_mode="points", key=f"cal_{m}")
        pts = (ev or {}).get("selection", {}).get("points", []) if ev else []
        if pts:
            cdat = pts[0].get("customdata")
            day = pd.Timestamp(cdat[0] if isinstance(cdat, (list, tuple)) else days[pts[0]["point_index"]])
            dd = tm_[tm_["date"].dt.normalize() == day][["description", "merchant", "category", "amount", "direction"]]
            st.markdown(f'<div class="section">{esc(day.strftime("%A %d %B"))}<small>{len(dd)} transactions</small></div>',
                        unsafe_allow_html=True)
            st.dataframe(dd, hide_index=True, width="stretch",
                         column_config={"amount": st.column_config.NumberColumn("Amount", format="%.2f"),
                                        "description": "Narration", "merchant": "Merchant", "category": "Category",
                                        "direction": "Direction"})

    # ---- play the year: animated race of cumulative spend by category
    cm_all = a.insights["category_mom"]
    months = sorted(cm_all["month"].unique())[-12:]
    if len(months) >= 3:
        section("Play your year", "press ▶ to watch the categories race month by month")
        cum = (cm_all[cm_all["month"].isin(months)].pivot_table(index="month", columns="category", values="spend",
                                                                aggfunc="sum").fillna(0).cumsum())
        top_cats = cum.iloc[-1].sort_values(ascending=False).head(8).index.tolist()
        frames = []
        for mm in months:
            v = cum.loc[mm, top_cats].sort_values()
            frames.append(go.Frame(name=mm, data=[go.Bar(
                x=v.values, y=v.index, orientation="h", marker=dict(color=[PALETTE.get(c, "#8B5CF6") for c in v.index],
                                                                    cornerradius=6),
                text=[money(x, cur) for x in v.values], textposition="outside")],
                layout=go.Layout(title=f"Running total · {_month_label(mm)}")))
        fig = go.Figure(data=frames[0].data, frames=frames)
        fig.update_layout(
            title=f"Running total · {_month_label(months[0])}",
            updatemenus=[dict(type="buttons", direction="left", x=0, y=-0.08, xanchor="left", showactive=False,
                              bgcolor="#2B2160", bordercolor="#8B5CF6", font=dict(color="#F1F5F9"),
                              buttons=[dict(label="▶ Play", method="animate",
                                            args=[None, dict(frame=dict(duration=700, redraw=True), fromcurrent=True,
                                                             transition=dict(duration=500, easing="cubic-in-out"))]),
                                       dict(label="❚❚", method="animate",
                                            args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])])],
            sliders=[dict(active=0, x=0.15, len=0.85, y=-0.04, pad=dict(t=10), currentvalue=dict(visible=False),
                          font=dict(color="#94A3B8", size=10), bgcolor="#2B2160", activebgcolor="#EC4899",
                          steps=[dict(label=_month_label(mm)[:3] + " " + mm[2:4], method="animate",
                                      args=[[mm], dict(mode="immediate", frame=dict(duration=300, redraw=True),
                                                       transition=dict(duration=300))]) for mm in months])])
        style(fig, 470, legend=False)
        fig.update_xaxes(visible=False, range=[0, cum.iloc[-1][top_cats].max() * 1.3])
        fig.update_layout(margin=dict(l=8, r=8, t=48, b=70))
        st.plotly_chart(fig, width="stretch")


# ====================================================================== dashboard
def dashboard():
    a = state.require_analysis()
    cur = state.currency()
    m = _pick_month(a)
    ms = a.insights["monthly_summary"].set_index("month")
    cm = a.insights["category_mom"]
    tm = a.insights["top_merchants"]
    row = ms.loc[m]
    page_header(_month_label(m), f"{st.session_state['source']['label']} · {len(a.txns):,} transactions",
                "Dashboard")
    for w in a.warnings:
        st.info(w)

    month_tm = tm[tm["month"] == m]
    fun = month_tm[month_tm["category"].isin(["Food & dining", "Shopping", "Entertainment & subscriptions",
                                              "Travel & transport", "Groceries"])]
    pick = fun.iloc[0] if not fun.empty else (month_tm.iloc[0] if not month_tm.empty else None)
    if pick is not None:
        visits = int(pick["visits"])
        countup_hero("You spent", pick["spend"], cur, str(pick["merchant"]).title(), "this month",
                     f"{visits} payment{'s' if visits != 1 else ''} · {pick['category']} · "
                     f"{pick['spend'] / max(row['spend'], 1):.0%} of everything you spent",
                     boot=[f"> wdmmg scan --month {_month_label(m).lower().replace(' ', '-')}",
                           f"> {int((a.txns['date'].dt.strftime('%Y-%m') == m).sum()):,} transactions read · "
                           f"{a.txns.loc[a.txns['date'].dt.strftime('%Y-%m') == m, 'merchant'].nunique():,} merchants",
                           f"> biggest habit found ▸ {str(pick['merchant']).title()}"])
    mt = a.txns[a.txns["date"].dt.strftime("%Y-%m") == m].sort_values("date", ascending=False).head(36)
    ticker([(d.strftime("%d %b"), str(mer)[:22],
             ("+" if dr == "credit" else "−") + money(amt, cur), PALETTE.get(cat, "#CBD5E1"))
            for d, mer, amt, dr, cat in zip(mt["date"], mt["merchant"], mt["amount"], mt["direction"], mt["category"])])

    c = st.columns(4)
    hist = ms.sort_index().loc[:m].tail(8)  # up to 8 months ending at the chosen one, for the sparklines
    mom = row["mom_change_pct"]
    kpi(c[0], "Spent", money(row["spend"], cur),
        "first month" if pd.isna(mom) else f"{'▲' if mom > 0 else '▼'} {abs(mom):.1f}% vs last month",
        "muted" if pd.isna(mom) else ("up" if mom > 0 else "down"), 1, spark=hist["spend"])
    sr = row["savings_rate_pct"]
    kpi(c[1], "Savings rate", "–" if pd.isna(sr) else f"{sr:.0f}%", f"income {money(row['income'], cur)}",
        "good" if (not pd.isna(sr) and sr >= 20) else "up", 2, spark=hist["savings_rate_pct"])
    kpi(c[2], "Moved, not spent", money(row["moved_out"], cur), "transfers · EMIs · investments", "muted", 3,
        spark=hist["moved_out"])
    fc = a.forecast
    kpi(c[3], "Next month (forecast)", money(fc["point"], cur) if fc else "–",
        f"80% range {money(fc['low'], cur)} – {money(fc['high'], cur)}" if fc else "needs 3+ months", "muted", 4,
        spark=list(hist["spend"]) + [fc["point"]] if fc else None)

    left, right = st.columns([1, 1.35], gap="medium")
    mc = cm[cm["month"] == m]
    with left:
        fig = px.pie(mc, names="category", values="spend", hole=.66, color="category", color_discrete_map=PALETTE)
        fig.update_traces(textinfo="none", sort=True, marker=dict(line=dict(color="#0A0B16", width=3)),
                          hovertemplate="<b>%{label}</b><br>%{value:,.0f} · %{percent}<extra></extra>")
        fig.add_annotation(text=f"<b>{money(row['spend'], cur)}</b><br><span style='font-size:12px;color:#94A3B8'>"
                                f"{int(mc['txns'].sum())} payments</span>", showarrow=False, font=dict(size=20))
        fig.update_layout(title="Where it went")
        if is_phone():  # legend under the donut, two columns, so nothing gets cut off
            style(fig, 520)
            fig.update_layout(legend=dict(orientation="h", x=0, y=-0.02, yanchor="top", font=dict(size=9.5), entrywidth=0.5,
                                          entrywidthmode="fraction"), margin=dict(l=0, r=0, t=48, b=0))
        else:
            style(fig, 430)
            fig.update_layout(legend=dict(orientation="v", x=1.0, y=0.5, yanchor="middle", font=dict(size=11)),
                              margin=dict(l=0, r=0, t=48, b=0))
        st.plotly_chart(fig, width="stretch")
    with right:
        mv = mc.dropna(subset=["prev_spend"]).assign(delta=lambda d: d["spend"] - d["prev_spend"])
        mv = mv[mv["delta"].abs() >= 1]
        mv = mv.reindex(mv["delta"].abs().sort_values().index).tail(8)
        if mv.empty:
            st.info("Month-over-month changes appear from the second month.")
        else:
            fig = go.Figure(go.Bar(
                x=mv["delta"], y=mv["category"], orientation="h",
                marker=dict(color=["#34D399" if d < 0 else "#F87171" for d in mv["delta"]], cornerradius=6),
                text=[f"{'+' if d > 0 else '−'}{money(abs(d), cur)}" for d in mv["delta"]], textposition="outside",
                customdata=mv["mom_change_pct"], hovertemplate="%{y}: %{text} (%{customdata:+.0f}%)<extra></extra>"))
            fig.update_layout(title="Biggest changes vs last month")
            style(fig, 430, legend=False)
            pad = mv["delta"].abs().max() * (0.9 if is_phone() else 0.62)
            if is_phone():  # short labels leave room for the amounts on a narrow screen
                fig.update_yaxes(tickmode="array", tickvals=list(mv["category"]),
                                 ticktext=[c.split(" & ")[0] for c in mv["category"]])
                fig.update_traces(textfont=dict(size=10))
            fig.update_xaxes(visible=False, range=[min(0, mv["delta"].min()) - pad, max(0, mv["delta"].max()) + pad])
            fig.update_layout(margin=dict(l=8, r=8, t=48, b=8), clickmode="event+select")
            ev = st.plotly_chart(fig, width="stretch", on_select="rerun", selection_mode="points", key=f"movers_{m}")
            pts = (ev or {}).get("selection", {}).get("points", []) if ev else []
            clicked = pts[0].get("y") if pts else None
            if clicked in SPEND and st.session_state.get("_movers_click") != clicked:
                st.session_state["drill_cat"] = clicked  # a new click on a bar opens that category below
            st.session_state["_movers_click"] = clicked

    _interactive(a, m, cur, row, mc)

    fig = px.bar(cm, x="month", y="spend", color="category", color_discrete_map=PALETTE,
                 category_orders={"category": TAXONOMY})
    fig.add_scatter(x=ms.index, y=ms["spend_3m_avg"], mode="lines", name="3-month average",
                    line=dict(color="#F8FAFC", width=2.5, dash="dot", shape="spline"))
    fig.update_traces(selector=dict(type="bar"), marker_cornerradius=3,
                      hovertemplate="%{x}<br>%{fullData.name}: %{y:,.0f}<extra></extra>")
    fig.update_layout(title="Spending, month by month", barmode="stack")
    st.plotly_chart(style(fig, 440), width="stretch")

    dr = a.insights["daily_running"]
    prev = str(pd.Period(m) - 1)
    fig = go.Figure()
    for mm, name, color in [(prev, "Last month", "rgba(148,163,184,.7)"), (m, "This month", "#8B5CF6")]:
        d = dr[dr["month"] == mm]
        if d.empty:
            continue
        fig.add_scatter(x=pd.to_datetime(d["txn_date"]).dt.day, y=d["cumulative"], name=name, mode="lines",
                        line=dict(color=color, width=3, shape="hv"), fill="tozeroy" if mm == m else None,
                        fillcolor="rgba(139,92,246,.15)", hovertemplate="Day %{x}: %{y:,.0f}<extra></extra>")
    fig.update_layout(title="How fast the month burned", xaxis_title="Day of month")
    st.plotly_chart(style(fig, 340), width="stretch")


# ====================================================================== merchants
def merchants():
    a = state.require_analysis()
    cur = state.currency()
    m = _pick_month(a)
    page_header("Merchants & subscriptions", "Who gets your money, how often, and what quietly renews.", "Explore")
    tm = a.insights["top_merchants"]
    left, right = st.columns([1.35, 1], gap="medium")
    with left:
        d = tm[tm["month"] == m].sort_values("spend")
        fig = px.bar(d, x="spend", y="merchant", color="category", orientation="h", color_discrete_map=PALETTE,
                     text=d["visits"].map(lambda v: f"{v}×"))
        fig.update_traces(textposition="inside", marker_cornerradius=5,
                          hovertemplate="<b>%{y}</b><br>%{x:,.0f}<extra></extra>")
        fig.update_layout(title=f"Top merchants · {_month_label(m)}", yaxis=dict(categoryorder="total ascending"))
        style(fig, 470)
        if is_phone():
            fig.update_xaxes(nticks=4, tickangle=0)
        st.plotly_chart(fig, width="stretch")
    with right:
        w = a.insights["weekday_pattern"]
        w["day"] = w["dow"].map(dict(enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"])))
        fig = go.Figure(go.Barpolar(r=w["spend"], theta=w["day"], marker=dict(
            color=w["spend"], colorscale=[[0, "#312E81"], [.5, "#8B5CF6"], [1, "#EC4899"]], line_color="#0A0B16"),
            hovertemplate="%{theta}: %{r:,.0f}<extra></extra>"))
        fig.update_layout(title="Your spending week (all months)", polar=dict(
            bgcolor="rgba(0,0,0,0)", radialaxis=dict(showticklabels=False, gridcolor="rgba(255,255,255,.08)"),
            angularaxis=dict(gridcolor="rgba(255,255,255,.08)", direction="clockwise")))
        style(fig, 470, legend=False)
        fig.update_layout(margin=dict(l=50, r=50, t=60, b=40))
        st.plotly_chart(fig, width="stretch")

    rec = a.insights["recurring"]
    section("Recurring charges", "same merchant, 3+ months, stable amount (detected in SQL)")
    if rec.empty:
        st.info("No recurring charges detected yet (needs 3+ months).")
    else:
        c1, c2 = st.columns([1, 2.2])
        kpi(c1, "Yearly cost of everything that renews", money(rec["yearly_cost"].sum(), cur),
            f"{len(rec)} recurring merchants", "up", 1)
        c2.dataframe(rec, hide_index=True, width="stretch", column_config={
            "avg_amount": st.column_config.NumberColumn("Typical charge", format="%.0f"),
            "yearly_cost": st.column_config.ProgressColumn("Yearly cost", format="%.0f", min_value=0,
                                                           max_value=float(rec["yearly_cost"].max())),
            "months": st.column_config.NumberColumn("Months seen"), "last_charged": "Last charged"})

    section("Pareto view", "how few categories make up most of your spending")
    ct = a.insights["category_totals"]
    fig = go.Figure()
    fig.add_bar(x=ct["category"], y=ct["spend"], marker=dict(color=[PALETTE.get(c, "#888") for c in ct["category"]],
                                                              cornerradius=6), name="Total spend")
    fig.add_scatter(x=ct["category"], y=ct["cumulative_share_pct"], yaxis="y2", mode="lines+markers",
                    name="Cumulative %", line=dict(color="#FBBF24", width=3, shape="spline"))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", range=[0, 105], ticksuffix="%", showgrid=False))
    st.plotly_chart(style(fig, 380), width="stretch")

    section("Biggest single payments")
    st.dataframe(a.insights["biggest_purchases"], hide_index=True, width="stretch", column_config={
        "amount": st.column_config.NumberColumn("Amount", format="%.0f"),
        "percentile": st.column_config.NumberColumn("Percentile", format="%.1f")})


# ====================================================================== alerts
def alerts():
    a = state.require_analysis()
    cur = state.currency()
    page_header("Unusual activity", "Explainable checks: outliers per category, duplicate charges, new big merchants.",
                "Anomaly detection")
    an = a.anomalies
    if an.empty:
        st.success("Nothing unusual found. Every payment looks like your normal pattern.")
        return
    c = st.columns(3)
    kpi(c[0], "Flagged payments", f"{len(an)}", f"{len(an) / max(1, (a.txns['direction'] == 'debit').sum()):.1%} "
        "of debits", "up", 1)
    kpi(c[1], "Value flagged", money(an["amount"].sum(), cur), "worth a second look", "muted", 2)
    dup = an["reason"].str.contains("twice").sum()
    kpi(c[2], "Possible duplicates", f"{dup}", "same merchant + amount ≤ 2 days", "up" if dup else "good", 3)

    d = a.txns[(a.txns["direction"] == "debit") & a.txns["category"].isin(SPEND)]
    fig = go.Figure()
    fig.add_scatter(x=d["date"], y=d["amount"], mode="markers", name="Normal",
                    marker=dict(size=6, color="rgba(148,163,184,.35)"),
                    hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f}<extra></extra>")
    fig.add_scatter(x=an["date"], y=an["amount"], mode="markers", name="Flagged",
                    marker=dict(size=13, color="#F87171", line=dict(color="white", width=1.5), symbol="diamond"),
                    text=an["merchant"] + "<br>" + an["reason"], hovertemplate="%{text}<br>%{y:,.0f}<extra></extra>")
    fig.update_yaxes(type="log", title="amount (log scale)", dtick=1, tickformat="~s", minor=dict(showgrid=False))
    fig.update_layout(title="Every payment, with the unusual ones highlighted")
    st.plotly_chart(style(fig, 420), width="stretch")

    section("Review list")
    for r in an.head(25).itertuples():
        st.markdown(f'<div class="card alert" style="margin-bottom:10px;padding:14px 18px">'
                    f'<b>{esc(r.merchant)}</b> · {money(r.amount, cur)} · <span class="muted">{r.date:%d %b %Y} · '
                    f'{esc(r.category)}</span><br><span class="pill warn">⚠ {esc(r.reason)}</span></div>',
                    unsafe_allow_html=True)


# ====================================================================== forecast
def forecast():
    a = state.require_analysis()
    cur = state.currency()
    page_header("Forecast & what-if", "Next month's spend from a model trained on 4,500 real bank accounts.",
                "Prediction")
    s, fc = a.monthly, a.forecast
    if fc is None:
        st.warning("Forecasting needs at least 3 complete months of spending.")
        return
    x = [str(p) for p in s.index]
    fig = go.Figure()
    fig.add_scatter(x=x, y=s.values, mode="lines+markers", name="Actual spend",
                    line=dict(color="#8B5CF6", width=3, shape="spline"), marker=dict(size=7),
                    hovertemplate="%{x}: %{y:,.0f}<extra></extra>")
    fig.add_scatter(x=[x[-1], fc["month"], fc["month"], x[-1]], y=[s.values[-1], fc["high"], fc["low"], s.values[-1]],
                    fill="toself", fillcolor="rgba(236,72,153,.18)", line=dict(width=0), name="80% range",
                    hoverinfo="skip")
    fig.add_scatter(x=[x[-1], fc["month"]], y=[s.values[-1], fc["point"]], mode="lines+markers", name="Forecast",
                    line=dict(color="#EC4899", width=3, dash="dash"),
                    marker=dict(size=[0, 16], symbol="star", color="#FBBF24"),
                    hovertemplate="%{x}: %{y:,.0f}<extra></extra>")
    fig.update_layout(title="Monthly spending and next month's forecast")
    st.plotly_chart(style(fig, 430), width="stretch")
    c = st.columns(3)
    kpi(c[0], f"Forecast · {_month_label(fc['month'])}", money(fc["point"], cur), "median prediction", "muted", 1)
    kpi(c[1], "Likely range (80%)", f"{money(fc['low'], cur)} – {money(fc['high'], cur)}",
        "quantile gradient boosting", "muted", 2)
    last = s.values[-1]
    kpi(c[2], "vs last month", f"{(fc['point'] - last) / last:+.1%}" if last else "–", money(last, cur), "muted", 3)

    section("What-if savings simulator", "drag to cut a category and see a year of savings")
    by = a.forecast_by_category
    cats = [k for k, v in by.items() if v > 0][:6]
    cols = st.columns(3)
    cuts = {}
    for i, cname in enumerate(cats):
        cuts[cname] = cols[i % 3].slider(f"Cut {cname} · {money(by[cname], cur)}/mo", 0, 60, 0, 5, format="%d%%",
                                         key=f"cut_{cname}")
    monthly_save = sum(by[k] * v / 100 for k, v in cuts.items())
    months = np.arange(1, 13)
    fig = go.Figure(go.Bar(x=[f"M{i}" for i in months], y=monthly_save * months,
                           marker=dict(color=monthly_save * months, colorscale=[[0, "#312E81"], [1, "#34D399"]],
                                       cornerradius=6), hovertemplate="%{x}: %{y:,.0f} saved<extra></extra>"))
    fig.update_layout(title=f"Saved after 12 months: {money(monthly_save * 12, cur)}")
    st.plotly_chart(style(fig, 320, legend=False), width="stretch")


# ====================================================================== personality
def personality():
    a = state.require_analysis()
    p = a.personality
    page_header("Your spending personality", "Derived from each category's share of your discretionary spend.",
                "Who you are, financially")
    left, right = st.columns([1, 1.2], gap="large")
    with left:
        top = p["shares"].index[0] if len(p["shares"]) else "–"
        st.markdown(f'<div class="persona"><div class="emoji">{p["emoji"]}</div><h2>{esc(p["label"])}</h2>'
                    f'<p class="muted">{esc(p["blurb"])}</p><span class="pill">Savings rate {p["savings_rate"]:.0%}'
                    f'</span><span class="pill">Top category: {esc(top)}</span></div>', unsafe_allow_html=True)
    with right:
        sh = p["shares"]
        if len(sh) >= 3:
            short = {"Entertainment & subscriptions": "Entertainment", "Travel & transport": "Travel",
                     "Cash withdrawal": "Cash", "Food & dining": "Food"}
            theta = [short.get(c, c) for c in sh.index]
            fig = go.Figure(go.Scatterpolar(r=list(sh.values * 100) + [sh.values[0] * 100],
                                            theta=theta + [theta[0]], fill="toself",
                                            line=dict(color="#8B5CF6", width=2), fillcolor="rgba(139,92,246,.3)",
                                            hovertemplate="%{theta}: %{r:.1f}%<extra></extra>"))
            fig.update_layout(title="Discretionary spend fingerprint", polar=dict(
                bgcolor="rgba(0,0,0,0)", radialaxis=dict(ticksuffix="%", gridcolor="rgba(255,255,255,.1)"),
                angularaxis=dict(gridcolor="rgba(255,255,255,.1)")))
            style(fig, 440, legend=False)
            fig.update_layout(margin=dict(l=70, r=70, t=60, b=40))
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Not enough discretionary categories to draw a fingerprint.")

    from wdmmg.personality import RULES
    section("How the label was decided", "your share of discretionary spend vs. each persona's trigger")
    rows = [{"persona": f"{lab.replace('The ', '')}", "category": c, "you": float(p["shares"].get(c, 0)) * 100,
             "trigger": t * 100} for c, t, lab in RULES]
    r = pd.DataFrame(rows).sort_values("you")
    if is_phone():  # persona names alone keep the bars readable on a narrow screen
        r["category"] = ""
    fig = go.Figure()
    ylab = r["persona"] + r["category"].map(lambda c: f" · {c}" if c else "")
    fig.add_bar(x=r["you"], y=ylab, orientation="h", name="You",
                marker=dict(color=["#EC4899" if y >= t else "#6366F1" for y, t in zip(r["you"], r["trigger"])],
                            cornerradius=6), hovertemplate="you: %{x:.1f}%<extra></extra>")
    fig.add_scatter(x=r["trigger"], y=ylab, mode="markers", name="Trigger",
                    marker=dict(symbol="line-ns", size=22, line=dict(width=3, color="#FBBF24")),
                    hovertemplate="trigger: %{x:.0f}%<extra></extra>")
    fig.update_xaxes(ticksuffix="%")
    style(fig, 360)
    if is_phone():
        fig.update_xaxes(nticks=4, tickangle=0)
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Savings rate {p['savings_rate']:.0%} (30%+ with no trigger crossed → Steady Saver). "
               "A bar past its yellow line triggers that persona; the biggest relative overshoot wins.")


# ====================================================================== transactions
def transactions():
    a = state.require_analysis()
    cur = state.currency()
    page_header("Transactions", "Search, review low-confidence predictions, see why the model decided, and teach it.",
                "Human in the loop")
    t = a.txns
    low = t[t["confidence"] < LOW_CONFIDENCE]
    c = st.columns(3)
    kpi(c[0], "Transactions", f"{len(t):,}", f"{t['merchant'].nunique():,} merchants", "muted", 1)
    kpi(c[1], "Needs review", f"{len(low):,}", f"model confidence < {LOW_CONFIDENCE:.0%}", "up" if len(low) else "good", 2)
    kpi(c[2], "Your rules", f"{len(state.store().corrections())}", "applied before the model", "muted", 3)

    tab1, tab2 = st.tabs(["Review & teach", "Why this category?"])
    with tab1:
        f1, f2, f3 = st.columns([2, 1.2, 1])
        q = f1.text_input("Search", placeholder="zomato, uber, rent…", label_visibility="collapsed")
        cat = f2.selectbox("Category", ["All"] + TAXONOMY, label_visibility="collapsed")
        only_low = f3.toggle("Low confidence only", value=len(low) > 0)
        v = t
        if q:
            v = v[v["description"].str.contains(q, case=False, regex=False) |
                  v["merchant"].str.contains(q, case=False, regex=False)]
        if cat != "All":
            v = v[v["category"] == cat]
        if only_low:
            v = v[v["confidence"] < LOW_CONFIDENCE]
        v = v.sort_values(["confidence", "date"]).head(500)
        edited = st.data_editor(
            v[["date", "description", "merchant", "amount", "direction", "category", "confidence", "label_source"]],
            hide_index=True, width="stretch", height=430, key="editor",
            disabled=["date", "description", "merchant", "amount", "direction", "confidence", "label_source"],
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
                "amount": st.column_config.NumberColumn("Amount", format="%.2f"),
                "category": st.column_config.SelectboxColumn("Category ✏️", options=TAXONOMY, required=True),
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1, format="%.2f"),
                "description": "Narration", "merchant": "Merchant", "direction": "Direction",
                "label_source": "Label from"})
        changed = edited[edited["category"] != v["category"]]
        b1, b2, b3 = st.columns([1.3, 1, 1])
        if b1.button(f"🧠 Teach {len(changed)} correction{'s' if len(changed) != 1 else ''}",
                     disabled=changed.empty, type="primary", width="stretch"):
            keys = t.loc[changed.index, "merchant_key"]
            for k, c_ in zip(keys, changed["category"]):
                state.store().add_correction(k, c_)
            state.refresh()
            st.toast(f"Learned {len(changed)} rule(s); every insight was recomputed.", icon="🧠")
            st.rerun()
        if b2.button("Reset my rules", width="stretch", disabled=not state.store().corrections()):
            state.store().clear_corrections()
            state.refresh()
            st.rerun()
        b3.download_button("⬇️ Export CSV", _safe_csv(t.drop(columns=["merchant_key"], errors="ignore")),
                           "categorised_transactions.csv", "text/csv", width="stretch")
        st.caption("A correction becomes a rule for that merchant, applied to past and future transactions.")
    with tab2:
        opts = t.drop_duplicates("description").sort_values("confidence").head(300)
        pick = st.selectbox("Pick a transaction", opts.index,
                            format_func=lambda i: f"{opts.at[i, 'description'][:70]}  ({opts.at[i, 'confidence']:.0%})")
        r = t.loc[pick]
        cls, table = explain(state.categoriser(), r["description"], r["direction"])
        c1, c2 = st.columns([1, 1.4])
        c1.markdown(f'<div class="card"><div class="eyebrow">Model says</div><h3 style="margin:.3rem 0">{esc(cls)}</h3>'
                    f'<div class="muted">confidence {r["confidence"]:.0%} · runner-up {esc(r["alt_category"])} '
                    f'({r["alt_confidence"]:.0%})</div><div class="mono" style="margin-top:12px">{esc(r["description"])}'
                    f'</div></div>', unsafe_allow_html=True)
        fig = px.bar(table.iloc[::-1], x="push", y="feature", orientation="h")
        fig.update_traces(marker_color="#8B5CF6", marker_cornerradius=5)
        fig.update_layout(title="Evidence that pushed it there (tf-idf × weight)")
        c2.plotly_chart(style(fig, 330, legend=False), width="stretch")


# ====================================================================== model lab
def model_lab():
    page_header("Model lab", "How the models were trained and evaluated. All numbers are regenerated by ml/*.py.",
                "Evaluation")
    cd = state.card()
    fc = json.loads((ROOT / "models" / "forecaster_card.json").read_text())
    tab1, tab2, tab3, tab4 = st.tabs(["Categoriser", "Forecaster", "Try the classifier", "SQL"])
    with tab1:
        r = cd["test_results"]
        c = st.columns(4)
        kpi(c[0], "Accuracy", f"{r['overall']['accuracy']:.1%}", f"n = {r['overall']['n']} hand-labelled", "good", 1)
        kpi(c[1], "Macro F1", f"{r['overall']['macro_f1']:.3f}", "20 classes", "muted", 2)
        kpi(c[2], "Unseen merchants", f"{r['unseen_merchants']['accuracy']:.1%}", "never in training data", "muted", 3)
        kpi(c[3], "Calibration error", f"{r['calibration_ece']:.3f}", "ECE, lower is better", "good", 4)
        ab = pd.DataFrame(cd["ablation_on_test"]).T.reset_index(names="setup")
        names = {"majority_class": "Always guess the most common class",
                 "tfidf_raw_text_upi_only": "TF-IDF on raw text (UPI data only)",
                 "engineered_features_upi_only": "+ engineered tokens (UPI data only)",
                 "engineered_features_all_data_lr_only": "+ all three datasets (LR only)",
                 "lr_plus_naive_bayes_soft_vote": "+ naive Bayes soft vote",
                 "soft_vote_plus_guide_rules (final)": "+ labelling-guide rules (final)"}
        ab["setup"] = ab["setup"].map(lambda k: names.get(k, k.replace("_", " ")))
        fig = px.bar(ab, x="macro_f1", y="setup", orientation="h", text=ab["accuracy"].map(lambda v: f"acc {v:.1%}"))
        ramp = ["#475569", "#4F46E5", "#6366F1", "#7C3AED", "#A855F7", "#EC4899"]
        fig.update_traces(marker_color=ramp[-len(ab):], marker_cornerradius=6, textposition="outside")
        fig.update_layout(title="Ablation: what each step adds (macro F1 on the test set)", xaxis_range=[0, 1.08])
        st.plotly_chart(style(fig, 380, legend=False), width="stretch")
        gr, mo, rf = cd.get("guide_rules", {}), r.get("model_only", {}), r.get("rules_fired", {})
        if gr and mo:
            st.caption(
                f"The last step adds {len(gr['kept'])} rules copied from the dataset's published labelling guide "
                f"(explicit words such as RENT, EMI, REFUND, and the brands the guide names). Each rule had to be "
                f"at least 98% right on the training labels to be kept; the test set played no part in that. "
                f"On the test set the rules fired on {rf['rows']} rows, fixed {rf['fixed']} model mistakes and "
                f"caused {rf['broke']}. The model alone scores {mo['overall']['accuracy']:.1%} "
                f"({mo['unseen_merchants']['accuracy']:.1%} on unseen merchants).")
        left, right = st.columns([1.25, 1])
        with left:
            cmx = pd.read_csv(ROOT / "reports" / "confusion_matrix.csv", index_col=0)
            norm = cmx.div(cmx.sum(1).replace(0, 1), axis=0)
            fig = go.Figure(go.Heatmap(z=norm.values, x=cmx.columns, y=cmx.index, text=cmx.values,
                                       colorscale=[[0, "#0E1022"], [.5, "#6D28D9"], [1, "#F472B6"]],
                                       hovertemplate="true %{y}<br>pred %{x}<br>%{text} rows<extra></extra>",
                                       showscale=False))
            fig.update_layout(title="Confusion matrix (row-normalised)", yaxis_autorange="reversed")
            fig.update_xaxes(tickangle=45, tickfont=dict(size=9))
            fig.update_yaxes(tickfont=dict(size=9))
            st.plotly_chart(style(fig, 560, legend=False), width="stretch")
        with right:
            pc = pd.DataFrame(cd["per_class"]).T.reset_index(names="category").sort_values("f1-score")
            fig = px.bar(pc, x="f1-score", y="category", orientation="h", color="f1-score",
                         color_continuous_scale=[[0, "#F87171"], [.6, "#FBBF24"], [1, "#34D399"]], range_color=[.5, 1])
            fig.update_layout(title="F1 by category", coloraxis_showscale=False)
            fig.update_traces(marker_cornerradius=4)
            st.plotly_chart(style(fig, 560, legend=False), width="stretch")
        st.markdown(
            f"**Setup.** {cd['model']}. Trained on {cd['training_rows']:,} narrations "
            f"({', '.join(f'{k}: {v:,}' for k, v in cd['training_sources'].items())}). Regularisation picked by "
            f"3-fold merchant-grouped cross-validation (alpha = {cd['selected_alpha']}, LR weight = "
            f"{cd.get('selected_lr_weight', 1.0)}). Test set: {cd['test_set']}, "
            "never used for training or model selection. Of the test rows, "
            f"{r['real_statement_layout']['n']} follow a real bank's statement layout: "
            f"{r['real_statement_layout']['accuracy']:.1%} correct.")
        st.caption("Honest limits: unseen-merchant macro F1 is lower than seen-merchant F1, which is what the "
                   "teach-the-model rules address. Training narrations are generated by their publishers; "
                   "only the test set is hand-labelled.")
    with tab2:
        res = pd.DataFrame(fc["results"]).T.reset_index(names="method")
        names = {"naive_last_month": "Naive (last month)", "seasonal_naive": "Seasonal naive",
                 "moving_avg_3": "3-month average", "median_6": "6-month median", "ridge_global": "Ridge (global)",
                 "hist_gbm_global": "Gradient boosting (ours)"}
        res["method"] = res["method"].map(names)
        res = res.sort_values("WAPE_%", ascending=False)
        c = st.columns(4)
        g = fc["results"]["hist_gbm_global"]
        kpi(c[0], "WAPE", f"{g['WAPE_%']:.1f}%", "weighted abs. % error", "good", 1)
        kpi(c[1], "Median APE", f"{g['median_APE_%']:.1f}%", "typical account", "muted", 2)
        kpi(c[2], "MASE", f"{g['MASE']:.2f}", "vs in-sample naive", "muted", 3)
        kpi(c[3], "80% interval coverage", f"{fc['interval_80_coverage']:.0%}", "target 80%", "muted", 4)
        fig = px.bar(res, x="WAPE_%", y="method", orientation="h", text=res["WAPE_%"].map(lambda v: f"{v:.1f}%"))
        fig.update_traces(marker_color=["#EC4899" if "ours" in m else "#475569" for m in res["method"]],
                          marker_cornerradius=6, textposition="outside")
        fig.update_layout(title=f"Backtest on {fc['test_rows']:,} real account-months (1998), lower is better")
        st.plotly_chart(style(fig, 340, legend=False), width="stretch")
        imp = pd.Series(fc["permutation_importance_wape_increase"]).sort_values()
        fig = px.bar(x=imp.values, y=imp.index, orientation="h")
        fig.update_traces(marker_color="#8B5CF6", marker_cornerradius=4)
        fig.update_layout(title="Permutation importance (WAPE increase when a feature is shuffled)")
        st.plotly_chart(style(fig, 360, legend=False), width="stretch")
        bt = pd.read_csv(ROOT / "reports" / "forecast_backtest_sample.csv")
        acc = st.selectbox("Inspect one real account's 1998 backtest", sorted(bt["account_id"].unique()))
        b = bt[bt["account_id"] == acc]
        fig = go.Figure()
        fig.add_scatter(x=b["month"], y=b["high"], line=dict(width=0), showlegend=False, hoverinfo="skip")
        fig.add_scatter(x=b["month"], y=b["low"], fill="tonexty", fillcolor="rgba(236,72,153,.18)",
                        line=dict(width=0), name="80% interval")
        fig.add_scatter(x=b["month"], y=b["actual"], name="Actual", line=dict(color="#8B5CF6", width=3))
        fig.add_scatter(x=b["month"], y=b["forecast"], name="Forecast", line=dict(color="#EC4899", dash="dash"))
        fig.add_scatter(x=b["month"], y=b["naive"], name="Naive", line=dict(color="#64748B", dash="dot"))
        fig.update_layout(title=f"Account {acc}: one-month-ahead forecasts (CZK)")
        st.plotly_chart(style(fig, 360), width="stretch")
        st.caption(f"Data: {fc['data']}. {fc['accounts']:,} accounts, {fc['account_months']:,} account-months. "
                   f"Trained on months up to 1997-12, tested on all of 1998. Interval coverage is "
                   f"{fc['interval_80_coverage']:.0%} against a nominal 80%, slightly overconfident.")
    with tab3:
        c1, c2 = st.columns([2, 1])
        txt = c1.text_input("Type any bank narration", "UPI/P2M/434177120943/CHAAYOS/UPI/HDFC BANK")
        dr = c2.radio("Direction", ["debit", "credit"], horizontal=True)
        if txt.strip():
            model = state.categoriser()
            from wdmmg.datasets import model_text
            proba = model.predict_proba(model_text(pd.Series([dr]), pd.Series([txt[:300]])))[0]
            top = pd.Series(proba, index=model.classes_).sort_values(ascending=False).head(5)
            fig = px.bar(x=top.values[::-1], y=top.index[::-1], orientation="h",
                         text=[f"{v:.0%}" for v in top.values[::-1]])
            fig.update_traces(marker_color=[PALETTE.get(c, "#8B5CF6") for c in top.index[::-1]],
                              marker_cornerradius=6, textposition="outside")
            fig.update_layout(title="Top-5 class probabilities", xaxis_range=[0, 1.1])
            st.plotly_chart(style(fig, 300, legend=False), width="stretch")
            from wdmmg.rules import rule_labels
            hit = rule_labels(pd.Series([txt[:300]]), pd.Series([dr]), set(cd.get("guide_rules", {}).get("kept", {})))
            if hit["rule"].notna().iloc[0]:
                st.success(f"Labelling-guide rule **{hit['rule'].iloc[0]}** fires, so the final label is "
                           f"**{hit['category'].iloc[0]}** (rules come before the model's probabilities above).")
            _, table = explain(model, txt[:300], dr)
            st.dataframe(table, hide_index=True, width="stretch")
    with tab4:
        st.markdown("Every dashboard number comes from these queries, run against a per-session SQLite database "
                    "(`sql/schema.sql`: statements, transactions, categories, corrections, and a `spend` view).")
        a = state.analysis()
        for name, sql in QUERIES.items():
            with st.expander(f"⌁ {name}"):
                st.code(sql, language="sql")
                if a is not None:
                    st.dataframe(a.insights[name].head(15), hide_index=True, width="stretch")


# ====================================================================== data
def data_page():
    page_header("Data & privacy", "Where every dataset comes from, and what happens to your statement.", "Provenance")
    st.markdown((ROOT / "DATA.md").read_text())
