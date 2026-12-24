"""Design system: palette, CSS, chart styling and small HTML components."""
from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st

ACCENT = "#8B5CF6"
PALETTE = {
    "Food & dining": "#FF6B6B", "Groceries": "#2DD4BF", "Shopping": "#FBBF24", "Travel & transport": "#60A5FA",
    "Bills & utilities": "#94A3B8", "Entertainment & subscriptions": "#C084FC", "Health": "#34D399",
    "Rent": "#A78BFA", "Insurance": "#F472B6", "Loan EMI": "#FB923C", "Credit card payment": "#F59E0B",
    "Investments": "#22D3EE", "Cash withdrawal": "#E879F9", "Bank charges & penalties": "#F87171",
    "Transfer out": "#64748B", "Transfer in": "#475569", "Salary": "#4ADE80", "Refund & cashback": "#A3E635",
    "Interest & dividend": "#86EFAC", "Other": "#CBD5E1",
}
SYMBOL = {"INR": "₹", "CZK": "Kč ", "USD": "$", "EUR": "€", "GBP": "£"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');
:root { --accent:#8B5CF6; --accent2:#EC4899; --gold:#FBBF24; --muted:#94A3B8; --card:rgba(255,255,255,.035);
        --line:rgba(255,255,255,.08); }
html, body, [class*="css"], .stMarkdown, button, input, textarea, select { font-family:'Plus Jakarta Sans',sans-serif !important; }
.block-container { padding-top:1.4rem; padding-bottom:4rem; max-width:1320px; }
header[data-testid="stHeader"] { background:transparent; }
[data-testid="stSidebar"] { background:linear-gradient(180deg,#0E1022 0%,#0A0B16 100%); border-right:1px solid var(--line); }
[data-testid="stSidebarNav"] a { border-radius:10px; transition:background .2s ease; }
[data-testid="stSidebarNav"] a:hover { background:rgba(139,92,246,.12); }
@keyframes rise { from { opacity:0; transform:translateY(16px); } to { opacity:1; transform:none; } }
@keyframes shimmer { to { background-position:200% center; } }
@keyframes float { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-8px); } }
@keyframes glow { 0%,100% { opacity:.55; } 50% { opacity:1; } }
@keyframes spin { to { transform:rotate(360deg); } }
.page-title { font-size:2.35rem; font-weight:800; letter-spacing:-.035em; line-height:1.08; margin:0;
  background:linear-gradient(92deg,#fff 0%,#C4B5FD 40%,#F9A8D4 70%,#fff 100%); background-size:200% auto;
  -webkit-background-clip:text; -webkit-text-fill-color:transparent; animation:shimmer 8s linear infinite, rise .5s ease both; }
.page-sub { color:var(--muted); font-size:1.02rem; margin:.35rem 0 1.2rem; animation:rise .6s ease both; }
.eyebrow { text-transform:uppercase; letter-spacing:.14em; font-size:.72rem; color:#A78BFA; font-weight:700; }
.card { background:var(--card); border:1px solid var(--line); border-radius:20px; padding:20px 22px;
  backdrop-filter:blur(10px); animation:rise .55s cubic-bezier(.2,.7,.2,1) both;
  transition:transform .25s ease, border-color .25s ease, box-shadow .25s ease; height:100%; }
.card:hover { transform:translateY(-3px); border-color:rgba(139,92,246,.45); box-shadow:0 18px 40px -18px rgba(139,92,246,.45); }
.kpi .label { color:var(--muted); font-size:.74rem; text-transform:uppercase; letter-spacing:.1em; font-weight:600; }
.kpi .value { font-size:1.85rem; font-weight:800; margin-top:6px; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
.kpi .delta { font-size:.84rem; margin-top:4px; font-weight:600; }
@media (max-width:700px) {
  .modebar-container { display:none !important; }                 /* plotly toolbar covers titles on phones */
  .stMarkdown table { display:block; overflow-x:auto; white-space:nowrap; font-size:.85rem; }
  .page-title { font-size:1.9rem; } .page-sub { font-size:.92rem; } .section { font-size:1.02rem; }
  .section small { display:block; margin:2px 0 0; font-size:.78rem; }
  .kpi .value { font-size:1.6rem; } .card { padding:16px 18px; }
  .block-container { padding-left:.9rem !important; padding-right:.9rem !important; }
}
.kpi .spark { display:block; width:100%; height:34px; margin-top:10px; overflow:visible; }
.kpi .spark .area { opacity:.13; }
.kpi .spark .ln { fill:none; stroke-width:2; vector-effect:non-scaling-stroke; stroke-linecap:round; stroke-linejoin:round;
  filter:drop-shadow(0 0 4px currentColor); }
.kpi .spark .ln, .kpi .spark .area { clip-path:inset(0 100% 0 0); animation:sparkDraw 1.6s cubic-bezier(.6,0,.2,1) .5s forwards; }
.kpi .spark .end { animation:endPulse 1.8s ease-in-out 2s infinite; transform-box:fill-box; transform-origin:center; }
@keyframes sparkDraw { to { clip-path:inset(0 0 0 0); } }
@keyframes endPulse { 0%,100% { transform:scale(1); } 50% { transform:scale(1.9); opacity:.6; } }
.ticker { display:flex; align-items:center; gap:12px; margin:14px 0 4px; padding:9px 12px; border-radius:14px;
  background:rgba(7,7,13,.6); border:1px solid rgba(69,214,160,.25); box-shadow:inset 0 0 30px rgba(69,214,160,.06); }
.ticker .tag { flex:none; font:700 11px/1 'JetBrains Mono',monospace; color:#07070D; background:#45D6A0; padding:5px 8px; border-radius:6px;
  letter-spacing:.08em; animation:glow 1.6s ease-in-out infinite; }
.ticker .tape { overflow:hidden; flex:1; -webkit-mask:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent);
  mask:linear-gradient(90deg,transparent,#000 4%,#000 96%,transparent); }
.ticker .track { display:flex; gap:34px; width:max-content; animation:marq 70s linear infinite; }
.ticker:hover .track { animation-play-state:paused; }
.ticker span { white-space:nowrap; font:600 13px/1.2 'JetBrains Mono',monospace; color:#CBD5E1; display:flex; align-items:center; gap:8px; }
.ticker span i { width:7px; height:7px; border-radius:2px; display:inline-block; box-shadow:0 0 8px currentColor; }
.ticker span em { font-style:normal; color:#64748B; }
.ticker b.out { color:#F87171; } .ticker b.in { color:#4ADE80; }
.up { color:#F87171; } .down { color:#34D399; } .muted { color:var(--muted); } .good { color:#34D399; }
.d1{animation-delay:.04s}.d2{animation-delay:.1s}.d3{animation-delay:.16s}.d4{animation-delay:.22s}.d5{animation-delay:.28s}
.pill { display:inline-flex; align-items:center; gap:6px; padding:5px 12px; border-radius:999px; font-size:.78rem; font-weight:600;
  background:rgba(139,92,246,.14); border:1px solid rgba(139,92,246,.35); color:#DDD6FE; margin:2px 4px 2px 0; }
.pill.warn { background:rgba(251,191,36,.12); border-color:rgba(251,191,36,.35); color:#FDE68A; }
.pill.ok { background:rgba(52,211,153,.12); border-color:rgba(52,211,153,.35); color:#A7F3D0; }
.section { font-size:1.15rem; font-weight:700; margin:1.4rem 0 .5rem; letter-spacing:-.01em; animation:rise .5s ease both; }
.section small { color:var(--muted); font-weight:500; font-size:.85rem; margin-left:8px; }
.hero { position:relative; overflow:hidden; border-radius:26px; padding:42px 40px; border:1px solid var(--line);
  background:radial-gradient(1200px 400px at 10% -20%, rgba(139,92,246,.35), transparent 60%),
             radial-gradient(800px 300px at 100% 120%, rgba(236,72,153,.25), transparent 60%), #0E1022; animation:rise .6s ease both; }
.hero .orb { position:absolute; width:220px; height:220px; border-radius:50%; right:-40px; top:-60px; filter:blur(30px);
  background:conic-gradient(from 0deg, #8B5CF6, #EC4899, #FBBF24, #8B5CF6); animation:spin 14s linear infinite, glow 4s ease-in-out infinite; opacity:.6; }
.hero h1 { font-size:3rem; font-weight:800; letter-spacing:-.045em; line-height:1.02; margin:.4rem 0 .6rem; }
.hero p { color:#CBD5E1; font-size:1.08rem; max-width:640px; }
.grad { background:linear-gradient(92deg,#C4B5FD,#F9A8D4,#FDE68A); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.step { display:flex; gap:14px; align-items:flex-start; }
.step .n { flex:0 0 34px; height:34px; border-radius:10px; display:grid; place-items:center; font-weight:800;
  background:linear-gradient(135deg,#8B5CF6,#EC4899); color:white; }
.persona { border-radius:26px; padding:34px 28px; text-align:center; animation:rise .7s ease both;
  background:radial-gradient(circle at 50% 0%, rgba(139,92,246,.4), rgba(14,16,34,.95) 70%); border:1px solid rgba(139,92,246,.45); }
.persona .emoji { font-size:4.6rem; animation:float 3.2s ease-in-out infinite; display:inline-block; }
.persona h2 { margin:.4rem 0 .3rem; font-weight:800; letter-spacing:-.02em; }
.alert { border-left:3px solid #F87171; }
.mono { font-family:'JetBrains Mono',monospace !important; font-size:.82rem; }
div[data-testid="stTabs"] button p { font-weight:650; }
div[data-testid="stPlotlyChart"] { animation:rise .6s ease both; }
div[data-testid="stFileUploader"] section { border-radius:18px; border:1.5px dashed rgba(139,92,246,.5); background:rgba(139,92,246,.05); transition:all .2s; }
div[data-testid="stFileUploader"] section:hover { background:rgba(139,92,246,.1); border-color:#A78BFA; }
.stButton>button, .stDownloadButton>button { border-radius:12px; font-weight:650; transition:transform .15s ease, box-shadow .2s ease; }
.stButton>button:hover, .stDownloadButton>button:hover { transform:translateY(-1px); box-shadow:0 8px 24px -10px rgba(139,92,246,.7); }
[data-testid="stMetricValue"] { font-weight:800; }
.drill { border-color:color-mix(in srgb, var(--c) 45%, transparent); }
.drill-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; }
.drill-grid .label { color:var(--muted); font-size:.7rem; text-transform:uppercase; letter-spacing:.1em; font-weight:600; }
.drill-grid .v { font-size:1.2rem; font-weight:800; margin-top:2px; }
@media (max-width:640px) { .drill-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } }
footer { visibility:hidden; }
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x) -> str:
    return html.escape(str(x))


def money(x: float, currency: str = "INR") -> str:
    """Currency with Indian digit grouping for INR (1,23,456) and western grouping otherwise."""
    sym = SYMBOL.get(currency, "")
    v = round(float(x))
    neg, s = v < 0, str(abs(v))
    if currency == "INR" and len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    else:
        s = f"{abs(v):,}"
    return f"{'-' if neg else ''}{sym}{s}"


def page_header(title: str, sub: str, eyebrow: str = "") -> None:
    eb = f'<div class="eyebrow">{esc(eyebrow)}</div>' if eyebrow else ""
    st.markdown(f'{eb}<div class="page-title">{esc(title)}</div><div class="page-sub">{esc(sub)}</div>',
                unsafe_allow_html=True)


def section(title: str, note: str = "") -> None:
    st.markdown(f'<div class="section">{esc(title)}<small>{esc(note)}</small></div>', unsafe_allow_html=True)


def sparkline(values, color: str = "#C4B5FD") -> str:
    """Tiny trend line (SVG) that draws itself; values are numbers only, so nothing user-written goes in."""
    v = [float(x) for x in values if x == x]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    span = (hi - lo) or 1.0
    pts = [(i * 100 / (len(v) - 1), 26 - (x - lo) / span * 22) for i, x in enumerate(v)]
    line = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts))
    ex, ey = pts[-1]
    return (f'<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">'
            f'<path class="area" d="{line} L100 30 L0 30 Z" fill="{color}"/>'
            f'<path class="ln" d="{line}" stroke="{color}"/>'
            f'<circle class="end" cx="{ex:.1f}" cy="{ey:.1f}" r="2.2" fill="{color}"/></svg>')


def kpi(col, label: str, value: str, delta: str = "", tone: str = "muted", i: int = 1, spark=None) -> None:
    tint = {"up": "#F87171", "down": "#34D399", "good": "#34D399"}.get(tone, "#C4B5FD")
    col.markdown(f'<div class="card kpi d{i}"><div class="label">{esc(label)}</div><div class="value">{esc(value)}</div>'
                 f'<div class="delta {tone}">{esc(delta)}</div>{sparkline(spark, tint) if spark is not None else ""}</div>',
                 unsafe_allow_html=True)


def ticker(items: list[tuple[str, str, str, str]]) -> None:
    """Stock-ticker tape of transactions: (date, merchant, signed amount, colour). Text is escaped."""
    if not items:
        return
    cells = "".join(f'<span><i style="background:{c}"></i><em>{esc(d)}</em>{esc(m)} <b class="{"in" if a.startswith("+") else "out"}">'
                    f'{esc(a)}</b></span>' for d, m, a, c in items)
    st.markdown(f'<div class="ticker"><div class="tag">LIVE TAPE</div><div class="tape"><div class="track">{cells}{cells}</div></div></div>',
                unsafe_allow_html=True)


def countup_hero(prefix: str, amount: float, currency: str, merchant: str, suffix: str, sub: str,
                 boot: list[str] | None = None) -> None:
    """Headline card that boots like a terminal (typed lines + scan), then counts its number up with a
    rotating neon border and a shower of coins. Runs in a sandboxed iframe; all text is escaped."""
    sym = SYMBOL.get(currency, "")
    locale = "en-IN" if currency == "INR" else "en-US"
    lines = "".join(f'<div class="ln" style="animation-delay:{.15 + i * .42:.2f}s">{esc(t)}</div>'
                    for i, t in enumerate(boot or []))
    st.iframe(f"""
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
    <div class="wrap"><div class="h"><div class="o"></div><canvas id="c"></canvas>
      <div class="t">{esc(prefix)} <span id="n" class="g">{esc(sym)}0</span> on <span class="m">{esc(merchant)}</span> {esc(suffix)}</div>
      <div class="s">{esc(sub)}</div>
      <div class="boot"><div class="scan"></div>{lines}</div></div></div>
    <style>
      @property --a{{syntax:'<angle>';inherits:false;initial-value:0deg}}
      body{{margin:0;background:transparent;font-family:'Plus Jakarta Sans',sans-serif;color:#F1F5F9}}
      .wrap{{position:relative;border-radius:24px;padding:1.5px;overflow:hidden;
         background:conic-gradient(from var(--a),#8B5CF6,#EC4899,#FBBF24,#22D3EE,#8B5CF6);animation:rot 5s linear infinite}}
      .h{{position:relative;overflow:hidden;border-radius:23px;padding:26px 30px;
         background:radial-gradient(900px 300px at 0% 0%,rgba(139,92,246,.35),transparent 60%),
         radial-gradient(600px 240px at 100% 100%,rgba(236,72,153,.22),transparent 60%),#0E1022}}
      canvas{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}
      .o{{position:absolute;right:-50px;top:-70px;width:200px;height:200px;border-radius:50%;filter:blur(34px);opacity:.55;
         background:conic-gradient(#8B5CF6,#EC4899,#FBBF24,#8B5CF6);animation:sp 12s linear infinite}}
      .t{{position:relative;font-size:30px;font-weight:800;letter-spacing:-.03em;line-height:1.25}}
      .g{{background:linear-gradient(92deg,#FDE68A,#F9A8D4);-webkit-background-clip:text;-webkit-text-fill-color:transparent;
         font-variant-numeric:tabular-nums;display:inline-block}}
      .g.land{{animation:land .8s cubic-bezier(.3,1.6,.5,1)}}
      .m{{color:#FBBF24;display:inline-block;animation:wig 3.5s ease-in-out 3s infinite;transform-origin:50% 100%}}
      .s{{position:relative;color:#94A3B8;margin-top:8px;font-size:15px;font-weight:500}}
      .boot{{position:absolute;inset:0;background:#071212;padding:20px 28px;display:flex;flex-direction:column;justify-content:center;gap:6px;
         font:600 15px/1.4 'JetBrains Mono',monospace;color:#45D6A0;animation:bootout 2.3s forwards;pointer-events:none}}
      .boot .ln{{overflow:hidden;white-space:nowrap;max-width:0;width:max-content;border-right:2px solid transparent;
         animation:type .4s steps(40) forwards,cur .4s step-end forwards}}
      .boot .scan{{position:absolute;left:0;right:0;top:0;height:2px;background:#45D6A0;box-shadow:0 0 14px #45D6A0;animation:scan 1.4s ease-in-out forwards}}
      .calm .boot{{display:none}}
      @media (max-width:520px){{.h{{padding:18px 20px}} .t{{font-size:22px}} .s{{font-size:13px;margin-top:6px}} .boot{{font-size:12px;padding:14px 18px}}}}
      @keyframes type{{to{{max-width:60ch}}}} @keyframes cur{{0%{{border-color:#45D6A0}}100%{{border-color:transparent}}}}
      @keyframes scan{{0%{{top:0;opacity:1}}100%{{top:100%;opacity:0}}}}
      @keyframes bootout{{0%,78%{{opacity:1;clip-path:inset(0 0 0 0)}}100%{{opacity:0;clip-path:inset(0 0 100% 0);visibility:hidden}}}}
      @keyframes rot{{to{{--a:360deg}}}} @keyframes sp{{to{{transform:rotate(360deg)}}}}
      @keyframes land{{40%{{transform:scale(1.18);filter:drop-shadow(0 0 14px #F9A8D4)}}}}
      @keyframes wig{{0%,8%,100%{{transform:rotate(0)}}2%{{transform:rotate(-6deg)}}4%{{transform:rotate(5deg)}}6%{{transform:rotate(-3deg)}}}}
    </style>
    <script>
      let calm=false;
      try{{const s=parent.localStorage.getItem('wdmmg-motion');calm=s?s==='calm':matchMedia('(prefers-reduced-motion: reduce)').matches;}}catch(e){{}}
      if(calm)document.body.classList.add('calm');
      const target={float(amount):.2f}, el=document.getElementById('n'), dur=1700, delay=calm?0:{2.1 if boot else 0};
      const f=n=>{repr(sym)}+Math.round(n).toLocaleString('{locale}');
      setTimeout(()=>{{const t0=performance.now();
        (function tick(t){{const p=Math.min(1,(t-t0)/dur),e=1-Math.pow(1-p,4);el.textContent=f(target*e);
          if(p<1)requestAnimationFrame(tick);else{{el.classList.add('land');if(!calm)coins();}}}})(t0);}},delay*1000);
      function coins(){{const c=document.getElementById('c'),g=c.getContext('2d'),w=c.width=c.offsetWidth,h=c.height=c.offsetHeight;
        const ps=Array.from({{length:46}},()=>({{x:el.offsetLeft+el.offsetWidth/2,y:el.offsetTop+20,vx:(Math.random()-.5)*9,vy:-3-Math.random()*7,
          r:Math.random()*6.28,s:12+Math.random()*10,k:['#FDE68A','#F9A8D4','#C4B5FD'][Math.floor(Math.random()*3)]}}));
        let n=0;(function fr(){{g.clearRect(0,0,w,h);ps.forEach(p=>{{p.x+=p.vx;p.y+=p.vy;p.vy+=.35;p.r+=.2;g.save();g.translate(p.x,p.y);g.rotate(p.r);
          g.globalAlpha=Math.max(0,1-n/70);g.fillStyle=p.k;g.font='800 '+p.s+'px Plus Jakarta Sans';g.fillText('₹',-p.s/3,p.s/3);g.restore();}});
          if(++n<70)requestAnimationFrame(fr);else g.clearRect(0,0,w,h);}})();}}
    </script>""", height=150)


def is_phone() -> bool:
    """True for phone browsers (User-Agent), so charts can pick a phone-friendly layout server-side."""
    try:
        ua = st.context.headers.get("User-Agent", "") or ""
    except Exception:  # bare mode / tests
        return False
    return any(k in ua for k in ("Mobi", "Android", "iPhone"))


def style(fig: go.Figure, height: int = 380, legend: bool = True) -> go.Figure:
    phone = is_phone()
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        height=height + (90 if phone and legend else 0),
        margin=dict(l=8, r=8, t=48, b=8),
        font=dict(family="Plus Jakarta Sans, sans-serif", color="#CBD5E1", size=10.5 if phone else 12),
        title=dict(font=dict(size=14 if phone else 15, color="#F1F5F9"), x=0, xanchor="left"),
        # on phones the legend sits at the very bottom of the figure, below any rotated axis labels
        legend=(dict(orientation="h", yref="container", y=0, yanchor="bottom", font=dict(size=10)) if phone else
                dict(orientation="h", y=-0.18, font=dict(size=11))) if legend else dict(visible=False),
        showlegend=legend, hoverlabel=dict(font_family="Plus Jakarta Sans", bgcolor="#1E1B4B", bordercolor="#8B5CF6"),
        transition=dict(duration=500, easing="cubic-in-out"), bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, zeroline=False, title_text="")
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False, title_text="")
    fig.update_layout(legend_title_text="")
    fig.update_traces(cliponaxis=False, selector=dict(type="bar"))
    return fig
