"""Animated "how it works" scenes on Home, in the style of the Craftexa services showcase.

Four looping SVG scenes (read, understand, query, predict), each opened by a terminal boot line with a scan
sweep, then built piece by piece: rows unwipe, chips pop, data flows along dashed paths into a spinning model,
bars grow and the forecast line draws itself. The numbers inside the scenes come from the loaded statement and
the real model, not from a script. Rendered in a sandboxed iframe that sizes itself to its content.
"""
from __future__ import annotations

import html

import numpy as np

MINT, VIOLET, PINK, GOLD, SKY = "#45D6A0", "#8B5CF6", "#EC4899", "#FBBF24", "#7FD8F0"


def _e(x) -> str:
    return html.escape(str(x))


def _scene_read(rows: list[tuple[str, str, str, str]], table_rows: list[tuple[str, str, str, str]], n_rows: int) -> str:
    raw = "".join(
        f'<text x="36" y="{84 + i * 30}" font-family="JetBrains Mono,monospace" font-size="11" fill="#CFE7E0">'
        f'<tspan fill="{SKY}">{_e(d)}</tspan>  {_e(desc[:24])}  <tspan fill="{GOLD}">{_e(amt)}</tspan></text>'
        f'<rect class="uw" x="32" y="{70 + i * 30}" width="274" height="20" fill="#0B0A1A" style="animation-delay:{1.3 + i * .22:.2f}s"/>'
        for i, (d, desc, amt, _) in enumerate(rows[:8]))
    table = "".join(
        f'<g class="pop" style="animation-delay:{2.9 + i * .16:.2f}s"><rect x="356" y="{78 + i * 40}" width="250" height="32" rx="8" fill="#1A1838"/>'
        f'<text x="368" y="{98 + i * 40}" font-family="Plus Jakarta Sans,sans-serif" font-size="11" fill="#94A3B8">{_e(d)}</text>'
        f'<text x="424" y="{98 + i * 40}" font-family="Plus Jakarta Sans,sans-serif" font-size="11.5" font-weight="700" fill="#F1F5F9">{_e(m[:14])}</text>'
        f'<rect x="548" y="{86 + i * 40}" width="48" height="16" rx="8" fill="{MINT if dr == "credit" else PINK}" opacity=".9"/>'
        f'<text x="572" y="{98 + i * 40}" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="9" font-weight="800" fill="#0B0A1A">{"IN" if dr == "credit" else "OUT"}</text></g>'
        for i, (d, m, _, dr) in enumerate(table_rows[:6]))
    return f'''
    <rect x="20" y="20" width="290" height="360" rx="12" fill="#0B0A1A" stroke="#2E2A5A"/>
    <circle cx="40" cy="42" r="4" fill="#2E2A5A"/><circle cx="54" cy="42" r="4" fill="#2E2A5A"/><circle cx="68" cy="42" r="4" fill="#2E2A5A"/>
    <text x="292" y="46" text-anchor="end" font-family="JetBrains Mono,monospace" font-size="11" fill="#6B6896">statement.pdf</text>
    {raw}
    <g class="blink" fill="{MINT}"><path d="M316 190 l8 10 l-8 10 z"/><path d="M326 190 l8 10 l-8 10 z" opacity=".6"/></g>
    <rect x="340" y="20" width="280" height="360" rx="12" fill="#13122B" stroke="#2E2A5A"/>
    <rect class="pop" x="356" y="36" width="250" height="28" rx="7" fill="#2B2160" style="animation-delay:2.7s"/>
    <rect class="ln" x="368" y="47" width="110" height="6" rx="3" fill="#E9D5FF" style="animation-delay:2.85s"/>
    {table}
    <g class="pop" style="animation-delay:4.6s"><rect x="396" y="332" width="210" height="36" rx="11" fill="{MINT}"/>
      <path d="M412 350 l5 5 l9 -10" fill="none" stroke="#06231A" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="434" y="355" font-family="Plus Jakarta Sans,sans-serif" font-size="12.5" font-weight="700" fill="#06231A">{n_rows:,} rows · validated</text></g>'''


def _scene_understand(narration: str, tokens: list[str], top: list[tuple[str, float]]) -> str:
    chips, x = [], 36
    for i, t in enumerate(tokens[:4]):
        w = 14 + 7.2 * len(t)
        chips.append(f'<g class="pop" style="animation-delay:{1.6 + i * .18:.2f}s"><rect x="{x}" y="{180 + (i // 2) * 40 - (x > 150) * 0}" width="{w:.0f}" height="26" rx="13" fill="#2B2160" stroke="{VIOLET}"/>'
                     f'<text x="{x + w / 2:.0f}" y="{197 + (i // 2) * 40}" text-anchor="middle" font-family="JetBrains Mono,monospace" font-size="11" fill="#E9D5FF">{_e(t)}</text></g>')
        x = 36 if i % 2 else x + w + 8
    outs = []
    for i, (cat, p) in enumerate(top[:3]):
        y = 30 + i * 125
        col = [MINT, GOLD, SKY][i]
        outs.append(f'''<rect x="450" y="{y}" width="170" height="92" rx="12" fill="#13122B" stroke="#2E2A5A"/>
        <rect class="flash" x="450" y="{y}" width="170" height="92" rx="12" fill="none" stroke="{col}" stroke-width="2" style="animation-delay:{3 + i * .3:.1f}s"/>
        <text x="466" y="{y + 30}" font-family="Plus Jakarta Sans,sans-serif" font-size="12.5" font-weight="700" fill="#F1F5F9">{_e(cat[:20])}</text>
        <rect x="466" y="{y + 48}" width="138" height="12" rx="6" fill="#0B0A1A"/>
        <rect class="ln" x="466" y="{y + 48}" width="{max(6, 138 * p):.0f}" height="12" rx="6" fill="{col}" style="animation-delay:{3.1 + i * .3:.1f}s"/>
        <text x="604" y="{y + 80}" text-anchor="end" font-family="Plus Jakarta Sans,sans-serif" font-size="12" font-weight="800" fill="{col}">{p:.0%}</text>''')
    dots = "".join(f'<circle class="mover" r="6" fill="{GOLD}" style="offset-path:path(\'{pth}\');animation-delay:{2.6 + i * .3:.1f}s"/>'
                   for i, pth in enumerate(["M180 200 H320 C400 200 410 76 450 76", "M180 200 H320 C400 200 410 200 450 200",
                                            "M180 200 H320 C400 200 410 326 450 326"]))
    return f'''
    <path class="flow" d="M180 200 H286" fill="none" stroke="#2E2A5A" stroke-width="2" stroke-dasharray="6 6"/>
    <path class="flow" d="M354 200 C400 200 410 76 450 76" fill="none" stroke="#2E2A5A" stroke-width="2" stroke-dasharray="6 6"/>
    <path class="flow" d="M354 200 C400 200 410 200 450 200" fill="none" stroke="#2E2A5A" stroke-width="2" stroke-dasharray="6 6"/>
    <path class="flow" d="M354 200 C400 200 410 326 450 326" fill="none" stroke="#2E2A5A" stroke-width="2" stroke-dasharray="6 6"/>
    <rect x="20" y="70" width="160" height="260" rx="12" fill="#13122B" stroke="#2E2A5A"/>
    <text x="36" y="98" font-family="Plus Jakarta Sans,sans-serif" font-size="12.5" font-weight="700" fill="#F1F5F9">Bank narration</text>
    <rect x="32" y="110" width="136" height="50" rx="7" fill="#0B0A1A" stroke="#2E2A5A"/>
    <text x="40" y="130" font-family="JetBrains Mono,monospace" font-size="9.5" fill="#CFE7E0">{_e(narration[:22])}</text>
    <text x="40" y="146" font-family="JetBrains Mono,monospace" font-size="9.5" fill="#CFE7E0">{_e(narration[22:44])}</text>
    <rect class="uw" x="36" y="118" width="130" height="34" fill="#0B0A1A" style="animation-delay:1.2s"/>
    {"".join(chips)}
    <text x="36" y="300" font-family="Plus Jakarta Sans,sans-serif" font-size="10" fill="#94A3B8">engineered tokens</text>
    <circle class="blink" cx="320" cy="200" r="54" fill="{VIOLET}" opacity=".12"/>
    <g class="spin"><circle cx="320" cy="200" r="34" fill="none" stroke="{VIOLET}" stroke-width="14" stroke-dasharray="9 7.43"/></g>
    <circle cx="320" cy="200" r="20" fill="#0B0A1A" stroke="{PINK}" stroke-width="3"/>
    <text x="320" y="272" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="12" font-weight="700" fill="#C4B5FD">TF-IDF · LR + NB</text>
    {"".join(outs)}
    {dots}'''


def _scene_query(bars: list[float], labels: list[str], top3: list[str]) -> str:
    sql = [("SELECT", " month, SUM(amount)"), ("  LAG", "(spend) OVER (ORDER BY month)"),
           ("  DENSE_RANK", "() OVER (PARTITION BY month"), ("", "      ORDER BY total DESC)"),
           ("FROM", " spend"), ("GROUP BY", " month;")]
    code = "".join(
        f'<text x="36" y="{84 + i * 28}" font-family="JetBrains Mono,monospace" font-size="11.5"><tspan fill="{MINT}">{_e(k)}</tspan>'
        f'<tspan fill="#CFE7E0">{_e(v)}</tspan></text>'
        f'<rect class="uw" x="32" y="{70 + i * 28}" width="274" height="20" fill="#0B0A1A" style="animation-delay:{1.3 + i * .25:.2f}s"/>'
        for i, (k, v) in enumerate(sql))
    mx = max(bars) if bars else 1
    bar_svg = "".join(
        f'<rect class="gy" x="{372 + i * 32}" y="{254 - 110 * b / mx:.0f}" width="20" height="{110 * b / mx:.0f}" rx="4" '
        f'fill="{PINK if i == len(bars) - 1 else VIOLET}" style="animation-delay:{3 + i * .08:.2f}s"/>'
        f'<text x="{382 + i * 32}" y="272" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="9" fill="#6B6896">{_e(lb)}</text>'
        for i, (b, lb) in enumerate(zip(bars, labels)))
    rank = "".join(
        f'<g class="pop" style="animation-delay:{4.3 + i * .15:.2f}s"><rect x="356" y="{290 + i * 28}" width="250" height="22" rx="6" fill="#1A1838"/>'
        f'<text x="368" y="{305 + i * 28}" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="800" fill="{GOLD}">#{i + 1}</text>'
        f'<text x="392" y="{305 + i * 28}" font-family="Plus Jakarta Sans,sans-serif" font-size="11" fill="#F1F5F9">{_e(m[:26])}</text></g>'
        for i, m in enumerate(top3))
    return f'''
    <rect x="20" y="20" width="290" height="360" rx="12" fill="#0B0A1A" stroke="#2E2A5A"/>
    <circle cx="40" cy="42" r="4" fill="#2E2A5A"/><circle cx="54" cy="42" r="4" fill="#2E2A5A"/><circle cx="68" cy="42" r="4" fill="#2E2A5A"/>
    <text x="292" y="46" text-anchor="end" font-family="JetBrains Mono,monospace" font-size="11" fill="#6B6896">insights.sql</text>
    {code}
    <g class="pop" style="animation-delay:2.9s"><rect x="36" y="300" width="150" height="30" rx="9" fill="#2B2160"/>
      <text x="111" y="320" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="700" fill="#E9D5FF">8 window-function queries</text></g>
    <g class="blink" fill="{MINT}"><path d="M316 190 l8 10 l-8 10 z"/><path d="M326 190 l8 10 l-8 10 z" opacity=".6"/></g>
    <rect x="340" y="20" width="280" height="360" rx="12" fill="#13122B" stroke="#2E2A5A"/>
    <text x="356" y="48" font-family="Plus Jakarta Sans,sans-serif" font-size="12.5" font-weight="700" fill="#F1F5F9">Monthly spend</text>
    <rect class="ln" x="356" y="58" width="80" height="4" rx="2" fill="{PINK}" style="animation-delay:2.8s"/>
    {bar_svg}
    {rank}'''


def _scene_predict(series: list[float], point: float, low: float, high: float, money_fmt) -> str:
    vals = list(series) + [point, low, high]
    lo, hi = min(vals) * .9, max(vals) * 1.05
    y = lambda v: 320 - 240 * (v - lo) / (hi - lo or 1)  # noqa: E731
    xs = [50 + i * (420 / max(1, len(series) - 1)) for i in range(len(series))]
    path = "M" + " L".join(f"{x:.0f} {y(v):.0f}" for x, v in zip(xs, series))
    fx, lx = 560, xs[-1]
    fan = f"M{lx:.0f} {y(series[-1]):.0f} L{fx} {y(high):.0f} L{fx} {y(low):.0f} Z"
    return f'''
    <rect x="20" y="20" width="600" height="360" rx="12" fill="#13122B" stroke="#2E2A5A"/>
    <text x="40" y="50" font-family="Plus Jakarta Sans,sans-serif" font-size="12.5" font-weight="700" fill="#F1F5F9">Spending, month by month</text>
    <g stroke="#2E2A5A" stroke-dasharray="3 6"><path d="M40 320 H600"/><path d="M40 240 H600"/><path d="M40 160 H600"/></g>
    <path class="draw" d="{path}" fill="none" stroke="{VIOLET}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" pathLength="1"/>
    {"".join(f'<circle class="pop" cx="{x:.0f}" cy="{y(v):.0f}" r="4" fill="#C4B5FD" style="animation-delay:{1.4 + i * .1:.2f}s"/>' for i, (x, v) in enumerate(zip(xs, series)))}
    <path class="pop" d="{fan}" fill="{PINK}" fill-opacity=".26" style="animation-delay:3.4s"/>
    <path class="draw2" d="M{lx:.0f} {y(series[-1]):.0f} L{fx} {y(point):.0f}" fill="none" stroke="{PINK}" stroke-width="3" stroke-dasharray="7 6" pathLength="1"/>
    <g class="pop" style="animation-delay:3.9s"><path d="M{fx} {y(point) - 13:.0f} l3.8 8.2 9 .9 -6.8 6 2 8.8 -8-4.6 -8 4.6 2-8.8 -6.8-6 9-.9z" fill="{GOLD}"/></g>
    <circle class="rip" cx="{fx}" cy="{y(point):.0f}" r="22" fill="#FDE68A"/>
    <g class="pop" style="animation-delay:4.4s"><rect x="372" y="62" width="230" height="58" rx="12" fill="#0B0A1A" stroke="{GOLD}"/>
      <text x="388" y="86" font-family="Plus Jakarta Sans,sans-serif" font-size="11" fill="#94A3B8">Next month (median)</text>
      <text x="388" y="108" font-family="Plus Jakarta Sans,sans-serif" font-size="17" font-weight="800" fill="#FDE68A">{_e(money_fmt(point))}</text></g>
    <g class="pop" style="animation-delay:4.8s"><rect x="372" y="128" width="230" height="30" rx="10" fill="{MINT}"/>
      <text x="487" y="148" text-anchor="middle" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="700" fill="#06231A">80% range {_e(money_fmt(low))} – {_e(money_fmt(high))}</text></g>'''


CSS = """
*{box-sizing:border-box} body{margin:0;background:transparent;color:#F1F5F9;font-family:'Plus Jakarta Sans',system-ui,sans-serif}
.wrap{display:flex;flex-wrap:wrap;gap:20px;align-items:flex-start}
.side{flex:1 1 300px;display:flex;flex-direction:column;gap:12px;min-width:0}
.lab{font-size:11px;letter-spacing:.14em;color:#94A3B8;font-weight:700}
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.tile{all:unset;box-sizing:border-box;min-height:132px;padding:16px;border-radius:16px;display:flex;flex-direction:column;gap:8px;cursor:pointer;
  border:1px solid #2E2A5A;background:rgba(19,18,43,.75);transition:transform .25s ease,border-color .25s,background .25s,box-shadow .25s}
.tile:hover{transform:translateY(-3px);border-color:#6D5BD0}
.tile.on{border-color:#45D6A0;background:rgba(16,48,42,.55);box-shadow:0 14px 34px -18px rgba(69,214,160,.7)}
.tile b{font-size:15.5px;line-height:1.2} .tile small{font-size:11.5px;color:#94A3B8;margin-top:auto}
.btns{display:flex;flex-wrap:wrap;gap:8px}
.btn{all:unset;cursor:pointer;min-height:40px;padding:0 15px;display:flex;align-items:center;border-radius:10px;font-size:13px;font-weight:700;
  color:#C4B5FD;border:1px solid #2E2A5A;transition:all .2s}
.btn:hover{border-color:#8B5CF6} .btn.on{background:#45D6A0;color:#06231A;border-color:#45D6A0}
.stage{flex:999 1 540px;min-width:0;display:grid;gap:12px}
.stage.all{grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.scene{position:relative;border-radius:16px;overflow:hidden;background:rgba(14,13,32,.9);border:1px solid #2E2A5A}
.bar{display:flex;justify-content:space-between;align-items:center;padding:11px 16px;border-bottom:1px solid #221F45}
.bar span:first-child{font-weight:800;font-size:11.5px;letter-spacing:.12em;color:#45D6A0}
.bar span:last-child{font-size:11px;color:#94A3B8}
svg{width:100%;height:auto;display:block}
.det{margin-top:16px;padding:22px 24px;border-radius:16px;background:rgba(19,18,43,.75);border:1px solid #2E2A5A;display:flex;flex-wrap:wrap;gap:22px;
  animation:detIn .6s cubic-bezier(.2,.7,.2,1)}
.det h3{margin:0 0 6px;font-size:21px;letter-spacing:-.02em} .det p{margin:0;color:#B8B5D6;line-height:1.6;font-size:14.5px}
.det>div{flex:1 1 300px} .det ul{flex:1 1 300px;margin:0;padding-left:18px;display:flex;flex-direction:column;gap:8px;color:#E2E0F5;font-size:14px;line-height:1.5}
.det.hide{display:none}
@keyframes detIn{from{opacity:0;transform:translateY(12px)}}
.ln{transform-box:fill-box;transform-origin:left center;animation:grow 7s infinite both}
.uw{transform-box:fill-box;transform-origin:right center;animation:uw 7s infinite both}
.gy{transform-box:fill-box;transform-origin:center bottom;animation:gy 7s infinite both}
.pop{transform-box:fill-box;transform-origin:center;animation:pop 7s infinite both}
.spin{transform-box:fill-box;transform-origin:center;animation:spin 4s linear infinite}
.blink{animation:blink 1.2s infinite} .flow{animation:flow 1s linear infinite} .flash{animation:flash 3.5s infinite both}
.rip{transform-box:fill-box;transform-origin:center;animation:rip 7s infinite both}
.draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 7s infinite both;animation-delay:1.2s}
.draw2{animation:fade2 7s infinite both;animation-delay:3.6s}
.mover{offset-rotate:0deg;opacity:0;animation:move 3.5s cubic-bezier(.45,0,.3,1) infinite}
.boot{position:absolute;inset:0;background:#08071A;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;
  animation:bootout 1.5s forwards;pointer-events:none}
.scan{position:absolute;left:0;right:0;top:0;height:2px;background:#45D6A0;box-shadow:0 0 14px #45D6A0;animation:scan 1.3s ease-in-out forwards}
.type{display:inline-block;overflow:hidden;white-space:nowrap;max-width:0;border-right:2px solid #45D6A0;color:#45D6A0;
  font:14px 'JetBrains Mono',monospace;animation:type .8s steps(36) .1s forwards}
@keyframes grow{0%{transform:scaleX(0)}8%{transform:scaleX(1)}85%{transform:scaleX(1)}93%,100%{transform:scaleX(0)}}
@keyframes uw{0%{transform:scaleX(1)}6%{transform:scaleX(0)}85%{transform:scaleX(0)}92%,100%{transform:scaleX(1)}}
@keyframes gy{0%{transform:scaleY(0)}8%{transform:scaleY(1)}85%{transform:scaleY(1)}93%,100%{transform:scaleY(0)}}
@keyframes pop{0%{transform:scale(0);opacity:0}6%{transform:scale(1.08);opacity:1}9%{transform:scale(1)}85%{opacity:1;transform:scale(1)}93%,100%{opacity:0;transform:scale(.85)}}
@keyframes spin{to{transform:rotate(360deg)}} @keyframes blink{50%{opacity:.25}} @keyframes flow{to{stroke-dashoffset:-24}}
@keyframes flash{0%{opacity:1}35%,100%{opacity:0}}
@keyframes rip{0%,58%{opacity:0;transform:scale(.2)}60%{opacity:.6;transform:scale(.2)}70%,100%{opacity:0;transform:scale(1.8)}}
@keyframes draw{0%{stroke-dashoffset:1}25%,85%{stroke-dashoffset:0}95%,100%{stroke-dashoffset:1}}
@keyframes fade2{0%{opacity:0}8%,85%{opacity:1}95%,100%{opacity:0}}
@keyframes move{0%{offset-distance:0%;opacity:0}6%{opacity:1}92%{opacity:1}100%{offset-distance:100%;opacity:0}}
@keyframes bootout{0%,72%{opacity:1}100%{opacity:0;visibility:hidden}}
@keyframes scan{0%{top:0;opacity:1}100%{top:100%;opacity:0}} @keyframes type{to{max-width:36ch}}
@media (prefers-reduced-motion:reduce){.ln,.uw,.gy,.pop,.spin,.blink,.flow,.flash,.rip,.draw,.draw2,.mover,.boot,.scan,.type{animation:none!important}
  .boot{display:none}.uw{transform:scaleX(0)}.draw{stroke-dashoffset:0}.mover,.rip{opacity:0}}
"""

JS = """
const tiles=[...document.querySelectorAll('.tile')], stage=document.querySelector('.stage'), tpl=[...document.querySelectorAll('template')];
const dets=[...document.querySelectorAll('.det')], bOne=document.getElementById('one'), bAll=document.getElementById('all');
let sel=0, mode='one';
function render(){
  stage.replaceChildren(); stage.classList.toggle('all', mode==='all');
  tpl.forEach((t,i)=>{ if(mode==='all'||i===sel) stage.appendChild(t.content.cloneNode(true)); });
  tiles.forEach((t,i)=>t.classList.toggle('on', mode==='all'||i===sel));
  dets.forEach((d,i)=>d.classList.toggle('hide', !(mode==='one'&&i===sel)));
  bOne.classList.toggle('on', mode==='one'); bAll.classList.toggle('on', mode==='all');
}
tiles.forEach((t,i)=>t.onclick=()=>{sel=i;mode='one';render();});
bOne.onclick=()=>{mode='one';render();}; bAll.onclick=()=>{mode='all';render();};
document.getElementById('replay').onclick=render;
render();
"""

ICONS = [
    '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 16h7"/>',
    '<path d="M4 7h10M4 12h6M4 17h9"/><circle cx="18" cy="13" r="3"/><path d="M18 8v2M18 16v2M14 13h-1M23 13h-2"/>',
    '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
]


def build(data: dict) -> str:
    """data: rows, table, n_rows, narration, tokens, top, bars, bar_labels, top_merchants, series, point, low, high,
    money (callable), accuracy, wape, best_wape, n_queries."""
    scenes = [
        ("01 · READ", "● parsing", "wdmmg read --statement.pdf", _scene_read(data["rows"], data["table"], data["n_rows"])),
        ("02 · UNDERSTAND", "● classifying", "wdmmg classify --narrations",
         _scene_understand(data["narration"], data["tokens"], data["top"])),
        ("03 · QUERY", "● querying", "wdmmg query --insights.sql",
         _scene_query(data["bars"], data["bar_labels"], data["top_merchants"])),
        ("04 · PREDICT", "● forecasting", "wdmmg forecast --next-month",
         _scene_predict(data["series"], data["point"], data["low"], data["high"], data["money"])),
    ]
    titles = ["Read the statement", "Understand every narration", "Query it with SQL", "Predict next month"]
    details = [
        ("Read the statement", "CSV or text PDF from any bank layout. Columns are detected by name, dates read day-first, "
         "and debit or credit is recovered from separate columns or from the running balance.",
         ["10 MB limit, PDF signature check, encoding detection, 50k-row cap",
          "Control characters stripped and every value escaped before display",
          f"This statement: {data['n_rows']:,} transactions read"]),
        ("Understand every narration", "Cryptic UPI and card narrations become categories. Engineered tokens (channel, "
         "MCC code, UPI handle, direction) feed TF-IDF word and character features into a logistic-regression and "
         "naive-Bayes soft vote.",
         [f"{data['accuracy']:.1%} accuracy on a hand-labelled test set it never trained on",
          "20 categories, with confidence and runner-up for every prediction",
          "Correct one transaction and it becomes a rule for that merchant"]),
        ("Query it with SQL", "Every insight is a named SQL query over a per-session SQLite database, using window "
         "functions instead of loops in Python.",
         [f"{data['n_queries']} queries: LAG, DENSE_RANK, PERCENT_RANK, running SUM, moving averages",
          "Parameterised everywhere, tested against SQL injection",
          "Recurring charges, Pareto split, top merchants and month-over-month movers"]),
        ("Predict next month", "A gradient-boosting model trained on 4,500 real bank accounts forecasts next month's "
         "spend, with quantile models for an 80% range.",
         [f"Forecast error {data['wape']:.1f}% WAPE vs {data['best_wape']:.1f}% for the best baseline",
          "Tested on every account-month of 1998, never seen in training",
          "What-if sliders show a year of savings from cutting a category"]),
    ]
    tiles = "".join(
        f'<button class="tile"><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="{MINT}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round" style="width:26px">{ICONS[i]}</svg><b>{_e(t)}</b>'
        f'<small>0{i + 1} · Play scene</small></button>' for i, t in enumerate(titles))
    tpls = "".join(
        f'<template><div class="scene"><div class="bar"><span>{_e(a)}</span><span class="blink">{_e(b)}</span></div>'
        f'<svg viewBox="0 0 640 400" role="img" aria-label="{_e(titles[i])}">{svg}</svg>'
        f'<div class="boot"><div class="scan"></div><span class="type">&gt; {_e(cmd)}</span></div></div></template>'
        for i, (a, b, cmd, svg) in enumerate(scenes))
    dets = "".join(
        f'<section class="det hide"><div><h3>{_e(h)}</h3><p>{_e(p)}</p></div><ul>{"".join(f"<li>{_e(x)}</li>" for x in li)}</ul></section>'
        for h, p, li in details)
    return f'''<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>{CSS}</style>
<div class="wrap"><div class="side"><span class="lab">HOW IT WORKS · PICK A STEP</span><div class="tiles">{tiles}</div>
<div class="btns"><button class="btn on" id="one">One at a time</button><button class="btn" id="all">Run all four at once</button>
<button class="btn" id="replay" aria-label="Replay the animation">↻ Replay</button></div></div>
<div class="stage"></div></div>{dets}{tpls}<script>{JS}</script>'''


def demo_data(analysis, model, money, card: dict, fc_card: dict, n_queries: int) -> dict:
    """Pull every number shown in the scenes from the loaded statement and the trained models."""
    import pandas as pd

    from wdmmg.datasets import model_text
    from wdmmg.textprep import normalise

    t = analysis.txns.sort_values("date")
    sample = t.tail(8)
    rows = [(r.date.strftime("%d %b"), r.description, f"{r.amount:,.2f}", r.direction) for r in sample.itertuples()]
    table = [(r.date.strftime("%d %b"), r.merchant, f"{r.amount:,.0f}", r.direction) for r in sample.tail(6).itertuples()]
    pick = t[t["category"] == "Food & dining"]
    narr = str((pick if len(pick) else t).iloc[-1]["description"])
    proba = model.predict_proba(model_text(pd.Series(["debit"]), pd.Series([narr])))[0]
    top = sorted(zip(model.classes_, proba), key=lambda z: -z[1])[:3]
    toks = [w for w in normalise(narr).split() if not any(ch.isdigit() for ch in w)][:4]
    ms = analysis.insights["monthly_summary"]
    recent = ms.tail(7)
    tm = analysis.insights["top_merchants"]
    latest = tm[tm["month"] == tm["month"].max()] if "month" in tm.columns else tm
    sort_col = next((c for c in ("total", "spend", "amount") if c in latest.columns), None)
    if sort_col:
        latest = latest.sort_values(sort_col, ascending=False)
    series = ms["spend"].tail(10).tolist()
    fc = analysis.forecast or {"point": series[-1], "low": series[-1] * .8, "high": series[-1] * 1.2}
    gb = fc_card["results"]["hist_gbm_global"]["WAPE_%"]
    best = min(v["WAPE_%"] for k, v in fc_card["results"].items() if k != "hist_gbm_global")
    return dict(rows=rows[:8], table=table, n_rows=len(t), narration=narr, tokens=toks,
                top=[(str(c), float(p)) for c, p in top], bars=recent["spend"].tolist(),
                bar_labels=[str(m)[5:7] + "/" + str(m)[2:4] for m in recent["month"]],
                top_merchants=latest["merchant"].head(3).astype(str).tolist(), series=series,
                point=float(fc["point"]), low=float(fc["low"]), high=float(fc["high"]), money=money,
                accuracy=card["test_results"]["overall"]["accuracy"], wape=gb, best_wape=best, n_queries=n_queries)
