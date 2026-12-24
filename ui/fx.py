"""Motion layer: living background, page transitions, scroll reveals and pointer effects.

Everything here is presentation only. The script is static (no user data is ever interpolated into it), installs
once per browser tab, and degrades cleanly: without JavaScript every element stays visible, touch screens skip the
pointer effects, and "reduce motion" turns all movement off.
"""
from __future__ import annotations

import streamlit as st

FX_CSS = r"""
<style>
@property --ang { syntax:'\3C angle\3E'; inherits:false; initial-value:0deg; }
html, body { background:#07070D !important; }
.stApp { background:transparent !important; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"], [data-testid="stBottom"] > div
  { background:transparent !important; }
[data-testid="stElementContainer"]:has(#fx-root), [data-testid="stElementContainer"]:has(#fx-show-root) { display:none !important; }
#fx-bg { position:fixed; inset:0; width:100vw; height:100vh; z-index:0; pointer-events:none; filter:blur(36px) saturate(1.25);
  opacity:0; transition:opacity 1.6s ease; }
#fx-bg.on { opacity:1; }
#fx-dots { position:fixed; inset:0; width:100vw; height:100vh; z-index:0; pointer-events:none; }
.stApp > * { position:relative; z-index:1; }
body::after { content:""; position:fixed; inset:-50%; z-index:2; pointer-events:none; opacity:.05; mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%' height='100%' filter='url(%23n)'/%3E%3C/svg%3E");
  animation:grain 1.2s steps(6) infinite; }
@keyframes grain { 0%{transform:translate(0,0)} 20%{transform:translate(-3%,2%)} 40%{transform:translate(2%,-3%)}
  60%{transform:translate(-2%,-1%)} 80%{transform:translate(3%,3%)} 100%{transform:translate(0,0)} }

/* sidebar: frosted glass + animated active marker */
[data-testid="stSidebar"] { background:linear-gradient(180deg,rgba(14,16,34,.82),rgba(8,8,16,.88)) !important;
  backdrop-filter:blur(18px) saturate(1.3); }
[data-testid="stSidebarNav"] a { position:relative; transition:background .25s ease, transform .25s cubic-bezier(.2,.8,.2,1) !important; }
[data-testid="stSidebarNav"] a:hover { transform:translateX(5px); }
[data-testid="stSidebarNav"] a[aria-current="page"] { background:linear-gradient(90deg,rgba(139,92,246,.28),rgba(236,72,153,.08)) !important; }
[data-testid="stSidebarNav"] a[aria-current="page"]::before { content:""; position:absolute; left:-10px; top:18%; bottom:18%; width:3px;
  border-radius:3px; background:linear-gradient(#A78BFA,#F472B6); box-shadow:0 0 14px #A78BFA; animation:barIn .5s cubic-bezier(.2,.8,.2,1); }
@keyframes barIn { from { transform:scaleY(0); opacity:0; } }

/* scroll progress + page curtain + cursor */
#fx-progress { position:fixed; top:0; left:0; height:3px; width:100%; z-index:1000; transform-origin:0 50%; transform:scaleX(0);
  background:linear-gradient(90deg,#8B5CF6,#EC4899,#FBBF24); box-shadow:0 0 12px rgba(236,72,153,.7); pointer-events:none; }
#fx-curtain { position:fixed; inset:0; z-index:999; pointer-events:none; display:grid; place-items:center;
  background:radial-gradient(circle at 50% 50%,#1B1240 0%,#07070D 70%); clip-path:circle(0% at var(--cx,50%) var(--cy,50%)); }
#fx-curtain .mark { display:flex; flex-direction:column; align-items:center; gap:14px; opacity:0; }
#fx-curtain .mark b { font:800 54px/1 'Plus Jakarta Sans',sans-serif; letter-spacing:-.05em;
  background:linear-gradient(92deg,#C4B5FD,#F9A8D4,#FDE68A); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
#fx-curtain .mark code { display:inline-block; overflow:hidden; white-space:nowrap; max-width:0; border-right:2px solid #45D6A0;
  color:#45D6A0; font:500 15px/1.4 'JetBrains Mono',monospace; }
#fx-curtain .scan { position:absolute; left:0; right:0; top:0; height:2px; background:#45D6A0; box-shadow:0 0 16px #45D6A0; opacity:0; }
#fx-curtain.play .mark code { animation:typeIn .45s steps(30) .3s forwards; }
#fx-curtain.play .scan { animation:scanDown .9s ease-in-out .15s forwards; }
@keyframes typeIn { to { max-width:34ch; } }
@keyframes scanDown { 0% { top:0; opacity:1; } 100% { top:100%; opacity:0; } }
#fx-curtain.play { animation:curtain .95s cubic-bezier(.7,0,.2,1) forwards; }
#fx-curtain.play .mark { animation:mark .95s ease forwards; }
@keyframes curtain { 0%{clip-path:circle(0% at var(--cx) var(--cy))} 42%{clip-path:circle(150% at var(--cx) var(--cy))}
  58%{clip-path:circle(150% at var(--cx) var(--cy))} 100%{clip-path:circle(150% at var(--cx) var(--cy)); opacity:0} }
@keyframes mark { 0%,20%{opacity:0; transform:scale(.6) rotate(-8deg)} 45%,60%{opacity:1; transform:none} 100%{opacity:0; transform:scale(1.4); filter:blur(8px)} }
#fx-dot, #fx-ring { position:fixed; top:0; left:0; z-index:1001; pointer-events:none; border-radius:50%; opacity:0;
  transition:opacity .3s ease, width .25s ease, height .25s ease, margin .25s ease, background .25s ease, border-color .25s ease; }
#fx-dot { width:6px; height:6px; margin:-3px 0 0 -3px; background:#F9A8D4; box-shadow:0 0 10px #F472B6; }
#fx-ring { width:34px; height:34px; margin:-17px 0 0 -17px; border:1.5px solid rgba(196,181,253,.55); }
#fx-ring.hot { width:58px; height:58px; margin:-29px 0 0 -29px; border-color:rgba(251,191,36,.8); background:rgba(251,191,36,.06); }
body.fx-pointer #fx-dot, body.fx-pointer #fx-ring { opacity:1; }

/* scroll reveal (only ever added by the script, so nothing hides without JavaScript) */
.fx-r { opacity:0; transform:perspective(1400px) rotateX(16deg) translateY(70px) scale(.95); transform-origin:50% 100%; filter:blur(10px); }
/* Plotly measures its box while it renders: a tilted or scaled parent would make it draw squashed charts */
.fx-r:not(.fx-in):has([data-testid="stPlotlyChart"]), .fx-r:not(.fx-in):has(.js-plotly-plot) { transform:translateY(70px); }
.fx-r.fx-in { opacity:1; transform:none; filter:none;
  transition:opacity .8s cubic-bezier(.2,.7,.2,1), transform .9s cubic-bezier(.2,.7,.2,1), filter .8s ease;
  transition-delay:var(--fx-d,0ms); }
@keyframes wipe { from { clip-path:inset(0 100% 0 0 round 16px); } to { clip-path:inset(0 0 0 0 round 0); } }

/* titles: masked sweep + shimmer; section headings draw their underline */
.page-title { animation:shimmer 8s linear infinite, sweep 1.1s cubic-bezier(.65,0,.25,1) both !important; }
@keyframes sweep { from { clip-path:inset(0 100% -20% 0); filter:blur(6px); transform:translateX(-12px); } to { clip-path:inset(0 -5% -20% 0); filter:none; transform:none; } }
.section { position:relative; display:inline-block; padding-bottom:6px; }
.section::after { content:""; position:absolute; left:0; bottom:0; height:2px; width:100%; border-radius:2px; transform:scaleX(0);
  transform-origin:0 50%; background:linear-gradient(90deg,#8B5CF6,#EC4899,transparent); transition:transform 1s cubic-bezier(.2,.8,.2,1) .25s; }
.fx-in .section::after, .section.fx-drawn::after { transform:scaleX(1); }

/* cards: rotating conic border, pointer spotlight, 3D tilt */
.card, .persona, .hero { --mx:50%; --my:50%; transform-style:preserve-3d; will-change:transform;
  animation-fill-mode:backwards !important; transition:transform .5s cubic-bezier(.2,.8,.2,1), border-color .3s, box-shadow .3s !important; }
.card::before, .persona::before, .hero::before { content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
  background:radial-gradient(420px circle at var(--mx) var(--my),rgba(196,181,253,.16),transparent 45%); opacity:0; transition:opacity .35s; }
.card:hover::before, .persona:hover::before, .hero:hover::before { opacity:1; }
.card { position:relative; overflow:hidden; }
.card::after, .persona::after, .hero::after { content:""; position:absolute; inset:0; border-radius:inherit; padding:1px; pointer-events:none;
  background:conic-gradient(from var(--ang),transparent 0 62%,#8B5CF6 72%,#EC4899 82%,#FBBF24 88%,transparent 96%);
  -webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0); -webkit-mask-composite:xor; mask-composite:exclude;
  opacity:0; transition:opacity .4s; animation:rot 4s linear infinite; }
.card:hover::after, .persona::after, .hero::after { opacity:1; }
@keyframes rot { to { --ang:360deg; } }
.card:hover { box-shadow:0 30px 60px -30px rgba(139,92,246,.6), 0 0 0 1px rgba(139,92,246,.25) !important; }
.kpi .value { background:linear-gradient(92deg,#fff,#E9D5FF); -webkit-background-clip:text; -webkit-text-fill-color:transparent; }

/* hero: aurora text + floating chips + marquee */
.hero { isolation:isolate; }
.hero h1 .grad { background-size:220% auto; animation:shimmer 5s linear infinite; }
.hero .chips { position:absolute; right:38px; top:50%; transform:translateY(-50%); display:flex; flex-direction:column; gap:12px; z-index:1; }
.hero .chip { padding:10px 16px; border-radius:14px; font-weight:700; font-size:.92rem; white-space:nowrap; backdrop-filter:blur(8px);
  background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); box-shadow:0 12px 30px -12px rgba(0,0,0,.6);
  animation:float 4.5s ease-in-out infinite; }
.hero .chip:nth-child(2) { animation-delay:-1.5s; margin-left:36px; } .hero .chip:nth-child(3) { animation-delay:-3s; margin-left:12px; }
.hero .chip b { color:#FBBF24; } .hero .chip i { font-style:normal; color:#F87171; } .hero .chip u { text-decoration:none; color:#34D399; }
@media (max-width:1100px) { .hero .chips { display:none; } }
.marquee { position:relative; overflow:hidden; margin:18px 0 6px; padding:12px 0; border-block:1px solid rgba(255,255,255,.06);
  -webkit-mask:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent); mask:linear-gradient(90deg,transparent,#000 8%,#000 92%,transparent); }
.marquee .track { display:flex; gap:42px; width:max-content; animation:marq 38s linear infinite; }
.marquee:hover .track { animation-play-state:paused; }
.marquee span { font-weight:700; color:#94A3B8; white-space:nowrap; letter-spacing:.02em; }
.marquee span em { font-style:normal; color:#C4B5FD; margin-right:8px; }
@keyframes marq { to { transform:translateX(-50%); } }

/* buttons: shine sweep + magnetic pull (transform set by script) */
.stButton>button, .stDownloadButton>button { position:relative; overflow:hidden;
  transition:transform .35s cubic-bezier(.2,.8,.2,1), box-shadow .25s ease, border-color .25s ease !important; }
.stButton>button::after, .stDownloadButton>button::after { content:""; position:absolute; top:0; left:-60%; width:40%; height:100%;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.22),transparent); transform:skewX(-20deg); transition:left .7s ease; }
.stButton>button:hover::after, .stDownloadButton>button:hover::after { left:130%; }
.stButton>button[kind="primary"] { background:linear-gradient(110deg,#7C3AED,#DB2777,#7C3AED) !important; background-size:200% auto !important;
  border:none !important; animation:shimmer 6s linear infinite; box-shadow:0 10px 30px -12px rgba(219,39,119,.8); }
div[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background:linear-gradient(90deg,#8B5CF6,#EC4899) !important; height:3px !important;
  box-shadow:0 0 12px rgba(236,72,153,.7); }
div[data-testid="stTabs"] [data-baseweb="tab-panel"] { animation:tabIn .55s cubic-bezier(.2,.7,.2,1); }
@keyframes tabIn { from { opacity:0; transform:translateY(14px); filter:blur(4px); } }
[data-testid="stExpander"] details { transition:border-color .3s, box-shadow .3s; }
[data-testid="stExpander"] details:hover { border-color:rgba(139,92,246,.5); box-shadow:0 10px 30px -18px rgba(139,92,246,.7); }
[data-baseweb="select"] > div, [data-testid="stTextInput"] input { transition:border-color .25s, box-shadow .25s; }
[data-baseweb="select"] > div:hover, [data-testid="stTextInput"] input:focus { box-shadow:0 0 0 3px rgba(139,92,246,.18); }
::selection { background:rgba(236,72,153,.35); }
::-webkit-scrollbar { width:10px; } ::-webkit-scrollbar-thumb { background:linear-gradient(#4C1D95,#831843); border-radius:10px; }

/* persona: card flips in, emoji pops, confetti of coins (script) */
.fx-in .persona { animation:flipIn 1.1s cubic-bezier(.2,.8,.2,1) both !important; }
@keyframes flipIn { from { transform:perspective(1000px) rotateY(-75deg) scale(.9); opacity:0; filter:blur(6px); } }
.fx-in .persona .emoji { animation:pop 1s cubic-bezier(.3,1.6,.5,1) .5s both, float 3.2s ease-in-out 1.5s infinite; }
@keyframes pop { from { transform:scale(0) rotate(-30deg); } }
.fx-burst { position:fixed; z-index:998; pointer-events:none; font:800 18px/1 'Plus Jakarta Sans',sans-serif; color:#FDE68A;
  text-shadow:0 0 10px rgba(251,191,36,.8); animation:burst 1.4s cubic-bezier(.2,.7,.3,1) forwards; }
@keyframes burst { to { transform:translate(var(--bx),var(--by)) rotate(var(--br)); opacity:0; } }
/* review cards in "Unusual activity" breathe a warning glow */
.card.alert { animation:alertGlow 3.2s ease-in-out infinite !important; }
@keyframes alertGlow { 0%,100% { box-shadow:0 0 0 0 rgba(248,113,113,0); } 50% { box-shadow:0 0 28px -6px rgba(248,113,113,.45); } }

/* calm mode: chosen by the OS "reduce motion" setting or the motion switch; every animation is cut short */
html.fx-calm *, html.fx-calm *::before, html.fx-calm *::after { animation-duration:.001ms !important; animation-iteration-count:1 !important;
  transition-duration:.001ms !important; }
html.fx-calm .fx-r { opacity:1 !important; transform:none !important; filter:none !important; }
html.fx-calm body::after { display:none; }
</style>
"""

FX_JS = r"""
<div id="fx-root" hidden></div>
<script>
(() => {
  const W = window, D = document;
  if (W.__wdmmgFx) { W.__wdmmgFx.scan(); return; }
  // motion: the switch in the corner wins; otherwise follow the OS "reduce motion" setting
  let saved = null; try { saved = W.localStorage.getItem('wdmmg-motion'); } catch (e) {}
  const osCalm = W.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const reduce = (saved || (osCalm ? 'calm' : 'full')) === 'calm';
  D.documentElement.classList.toggle('fx-calm', reduce);
  const fine = W.matchMedia('(pointer: fine)').matches && W.innerWidth > 900;
  const small = W.innerWidth < 700;
  const fx = W.__wdmmgFx = {calm:reduce, osCalm:osCalm, saved:saved};
  const mk = (tag, id) => { const e = D.createElement(tag); e.id = id; D.body.appendChild(e); return e; };

  /* ---------- living background: drifting aurora + rising sparks that lean towards the pointer ---------- */
  const bg = mk('canvas', 'fx-bg'), dots = mk('canvas', 'fx-dots');
  const g = bg.getContext('2d'), d = dots.getContext('2d');
  let w = 0, h = 0, mx = .5, my = .4, tmx = .5, tmy = .4, scrollY = 0;
  const blobs = [
    {c:[139,92,246], r:.55, sx:.00011, sy:.00017, px:0,  py:1}, {c:[236,72,153], r:.45, sx:.00015, sy:.00009, px:2, py:0},
    {c:[251,191,36], r:.30, sx:.00008, sy:.00013, px:4, py:3},  {c:[34,211,238], r:.38, sx:.00012, sy:.00007, px:1, py:5}];
  const N = reduce ? 0 : (small ? 26 : 70);
  const sparks = Array.from({length:N}, () => ({x:Math.random(), y:Math.random(), z:.3 + Math.random() * .7,
    v:.00008 + Math.random() * .00022, s:Math.random() < .12, t:Math.random() * 6.28}));
  function size() {
    w = W.innerWidth; h = W.innerHeight;
    bg.width = Math.ceil(w / 6); bg.height = Math.ceil(h / 6);
    const r = Math.min(W.devicePixelRatio || 1, 2); dots.width = w * r; dots.height = h * r; d.setTransform(r, 0, 0, r, 0, 0);
  }
  size(); W.addEventListener('resize', size);
  let last = 0;
  function frame(t) {
    if (!D.hidden && t - last > (small ? 45 : 16)) {
      last = t; mx += (tmx - mx) * .04; my += (tmy - my) * .04;
      const bw = bg.width, bh = bg.height;
      g.globalCompositeOperation = 'source-over'; g.fillStyle = '#07070D'; g.fillRect(0, 0, bw, bh);
      g.globalCompositeOperation = 'lighter';
      blobs.forEach((b, i) => {
        const x = (.5 + .38 * Math.sin(t * b.sx + b.px) + (mx - .5) * .18 * (i % 2 ? 1 : -1)) * bw;
        const y = (.45 + .36 * Math.cos(t * b.sy + b.py) + (my - .5) * .14 - scrollY * .00008 * (i + 1)) * bh;
        const rad = b.r * Math.max(bw, bh) * (1 + .12 * Math.sin(t * .0004 + i));
        const gr = g.createRadialGradient(x, y, 0, x, y, rad);
        gr.addColorStop(0, `rgba(${b.c},.34)`); gr.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = gr; g.fillRect(0, 0, bw, bh);
      });
      d.clearRect(0, 0, w, h);
      for (const p of sparks) {
        p.y -= p.v * p.z * 16; p.t += .02;
        if (p.y < -.05) { p.y = 1.05; p.x = Math.random(); }
        const x = (p.x + (mx - .5) * .05 * p.z + Math.sin(p.t) * .004) * w, y = p.y * h;
        const a = .25 + .45 * p.z * (.6 + .4 * Math.sin(p.t * 1.7));
        if (p.s) { d.font = `700 ${10 + 8 * p.z}px Plus Jakarta Sans,sans-serif`; d.fillStyle = `rgba(253,230,138,${a * .7})`; d.fillText('₹', x, y); }
        else { d.beginPath(); d.arc(x, y, .6 + 1.4 * p.z, 0, 6.283); d.fillStyle = `rgba(216,180,254,${a})`; d.fill(); }
      }
    }
    if (!reduce) requestAnimationFrame(frame);
  }
  requestAnimationFrame(t => { frame(t); bg.classList.add('on'); });

  /* ---------- scroll progress ---------- */
  const bar = mk('div', 'fx-progress');
  D.addEventListener('scroll', e => {
    const el = e.target === D ? D.scrollingElement : e.target;
    if (!el || !el.scrollHeight || el.clientHeight < W.innerHeight * .5) return;
    scrollY = el.scrollTop;
    const p = el.scrollTop / Math.max(1, el.scrollHeight - el.clientHeight);
    bar.style.transform = `scaleX(${Math.min(1, Math.max(0, p))})`;
  }, true);

  /* ---------- custom cursor, spotlight, 3D tilt, magnetic buttons (mouse only) ---------- */
  if (fine && !reduce) {
    const dot = mk('div', 'fx-dot'), ring = mk('div', 'fx-ring');
    let rx = 0, ry = 0, cx = 0, cy = 0;
    D.addEventListener('pointermove', e => {
      cx = e.clientX; cy = e.clientY; tmx = cx / w; tmy = cy / h;
      D.body.classList.add('fx-pointer');
      dot.style.transform = `translate(${cx}px,${cy}px)`;
      const hot = e.target.closest && e.target.closest('a,button,[role=tab],[role=slider],input,[data-baseweb=select],.card');
      ring.classList.toggle('hot', !!hot);
      const card = e.target.closest && e.target.closest('.card,.persona,.hero');
      if (card) {
        const r = card.getBoundingClientRect(), px = (cx - r.left) / r.width, py = (cy - r.top) / r.height;
        card.style.setProperty('--mx', `${px * 100}%`); card.style.setProperty('--my', `${py * 100}%`);
        const k = card.classList.contains('hero') ? 3 : 7;
        card.style.transform = `perspective(900px) rotateX(${(.5 - py) * k}deg) rotateY(${(px - .5) * k}deg) translateZ(0)`;
      }
      const btn = e.target.closest && e.target.closest('.stButton>button,.stDownloadButton>button');
      if (btn) {
        const r = btn.getBoundingClientRect();
        btn.style.transform = `translate(${(cx - r.left - r.width / 2) * .12}px,${(cy - r.top - r.height / 2) * .3}px)`;
      }
    }, {passive:true});
    D.addEventListener('pointerout', e => {
      const card = e.target.closest && e.target.closest('.card,.persona,.hero');
      if (card && !card.contains(e.relatedTarget)) card.style.transform = '';
      const btn = e.target.closest && e.target.closest('.stButton>button,.stDownloadButton>button');
      if (btn && !btn.contains(e.relatedTarget)) btn.style.transform = '';
    });
    D.addEventListener('mouseleave', () => D.body.classList.remove('fx-pointer'));
    (function follow() { rx += (cx - rx) * .16; ry += (cy - ry) * .16; ring.style.transform = `translate(${rx}px,${ry}px)`; requestAnimationFrame(follow); })();
  }

  /* ---------- numbers count up when they come into view ---------- */
  const NUM = /\d[\d,]*(?:\.\d+)?/g;
  function countUp(el) {
    const final = el.textContent;
    if (el.dataset.fxAnim) return;  // our own frames change the text: never restart mid-count
    if (reduce || el.dataset.fxFinal === final || !/\d/.test(final)) { el.dataset.fxFinal = final; return; }
    el.dataset.fxFinal = final; el.dataset.fxAnim = '1';
    const parts = [...final.matchAll(NUM)].map(m => ({s:m[0], v:parseFloat(m[0].replace(/,/g, '')),
      dec:(m[0].split('.')[1] || '').length, indian:/\d,\d\d,\d{3}/.test(m[0]) || /^\d{1,2},\d{2},/.test(m[0]), grp:m[0].includes(',')}));
    const fmt = (p, v) => !p.grp ? v.toFixed(p.dec) :
      v.toLocaleString(p.indian || final.includes('₹') ? 'en-IN' : 'en-US', {minimumFractionDigits:p.dec, maximumFractionDigits:p.dec});
    const t0 = performance.now(), dur = 1500;
    (function step(t) {
      if (el.dataset.fxFinal !== final) { delete el.dataset.fxAnim; return; }
      const k = Math.min(1, Math.max(0, (t - t0) / dur)), e = 1 - Math.pow(1 - k, 4); let i = 0;
      el.textContent = final.replace(NUM, () => { const p = parts[i++]; return fmt(p, p.v * e); });
      if (k < 1) requestAnimationFrame(step);
      else { el.textContent = final; delete el.dataset.fxAnim; el.closest('.card') && el.closest('.card').classList.add('fx-done'); }
    })(t0);
  }

  function burst(card) {
    if (reduce || card.dataset.fxBurst) return; card.dataset.fxBurst = '1';
    setTimeout(() => {
      const r = card.getBoundingClientRect(), x0 = r.left + r.width / 2, y0 = r.top + r.height * .3;
      for (let i = 0; i !== 28; i++) {
        const s = D.createElement('div'), a = Math.random() * 6.283, dist = 120 + Math.random() * 220;
        s.className = 'fx-burst'; s.textContent = i % 3 ? '✦' : '₹';
        s.style.left = `${x0}px`; s.style.top = `${y0}px`; s.style.color = ['#FDE68A', '#F9A8D4', '#C4B5FD'][i % 3];
        s.style.setProperty('--bx', `${Math.cos(a) * dist}px`); s.style.setProperty('--by', `${Math.sin(a) * dist + 80}px`);
        s.style.setProperty('--br', `${(Math.random() - .5) * 720}deg`);
        D.body.appendChild(s); setTimeout(() => s.remove(), 1500);
      }
    }, 650);
  }

  /* ---------- scroll reveal ---------- */
  let fresh = performance.now();
  const io = new IntersectionObserver(es => {
    let n = 0;
    for (const e of es) if (e.isIntersecting) {
      const el = e.target; io.unobserve(el);
      el.style.setProperty('--fx-d', `${Math.min(n++, 8) * 70}ms`);
      requestAnimationFrame(() => el.classList.add('fx-in'));
      el.querySelectorAll('.kpi .value').forEach(countUp);
      el.querySelectorAll('.section').forEach(s => s.classList.add('fx-drawn'));
      el.querySelectorAll('.persona').forEach(burst);
      if (fx.onReveal) fx.onReveal(el);
    }
  }, {threshold:.08, rootMargin:'0px 0px -6% 0px'});
  fx.scan = () => {
    const main = D.querySelector('[data-testid="stMain"]'); if (!main) return;
    const isFresh = performance.now() - fresh < 1800;
    main.querySelectorAll('[data-testid="stHorizontalBlock"], [data-testid="stElementContainer"]').forEach(el => {
      if (el.dataset.fx) return;
      // animate the outermost block only: a row of KPI cards moves as one, its cards then stagger via CSS
      if (el.parentElement && el.parentElement.closest('[data-fx="t"]')) { el.dataset.fx = 's'; return; }
      if (reduce || el.offsetHeight < 4) return;
      el.dataset.fx = 't';
      const r = el.getBoundingClientRect();
      if (!isFresh && r.top < W.innerHeight) { el.querySelectorAll('.kpi .value').forEach(countUp); if (fx.onReveal) fx.onReveal(el); return; }
      el.classList.add('fx-r'); io.observe(el);
    });
    // a number that changes in place (new month, new upload) counts up again
    main.querySelectorAll('.fx-in .kpi .value').forEach(v => { if (!v.dataset.fxAnim && v.dataset.fxFinal && v.dataset.fxFinal !== v.textContent) countUp(v); });
    if (fx.onScan) fx.onScan(main);
    // safety net: anything still hidden after 2.5 s is shown
    setTimeout(() => D.querySelectorAll('.fx-r:not(.fx-in)').forEach(el => {
      const r = el.getBoundingClientRect(); if (r.top < W.innerHeight && r.bottom > 0) el.classList.add('fx-in'); }), 2500);
  };

  /* ---------- page transition: a circular curtain that opens from where you clicked ---------- */
  const curtain = mk('div', 'fx-curtain'), markEl = D.createElement('div'), scanEl = D.createElement('div');
  const big = D.createElement('b'), cmd = D.createElement('code');
  big.textContent = '₹ where did it go?'; markEl.className = 'mark'; scanEl.className = 'scan';
  markEl.append(big, cmd); curtain.append(scanEl, markEl);
  let path = location.pathname, lastClick = [W.innerWidth / 2, W.innerHeight / 2];
  D.addEventListener('pointerdown', e => { lastClick = [e.clientX, e.clientY]; }, true);
  let lastPlay = -1e9;
  function transition() {
    const now = performance.now(); fresh = now;
    if (reduce || now - lastPlay < 1200) return;
    lastPlay = now;
    const page = (location.pathname.split('/').filter(Boolean).pop() || 'home').replace(/[^a-z-]/gi, '');
    fx.count = (fx.count || 0) + 1;
    // later page changes rotate through the other transitions (ui/fx_show.py); the first load gets the curtain
    if (fx.altTransition && fx.count > 1 && fx.altTransition(page, lastClick, fx.count)) return;
    fx.circle(page);
  }
  fx.circle = page => {
    cmd.textContent = '> wdmmg open --page ' + page;
    curtain.style.setProperty('--cx', `${lastClick[0]}px`); curtain.style.setProperty('--cy', `${lastClick[1]}px`);
    curtain.classList.remove('play'); void curtain.offsetWidth; curtain.classList.add('play');
  }
  let pending = null;
  new MutationObserver(() => {
    if (location.pathname !== path) { path = location.pathname; transition(); }
    clearTimeout(pending); pending = setTimeout(fx.scan, 60);
  }).observe(D.body, {childList:true, subtree:true});
  transition(); fx.scan();
})();
</script>
"""


def _check(js: str) -> str:
    # Streamlit's HTML sanitiser drops a script whose text contains "<" followed by a letter or "/"
    import re
    tag = "script" if "<script>" in js else "style"
    body = js.split(f"<{tag}>", 1)[1].rsplit(f"</{tag}>", 1)[0]
    assert not re.search(r"<[/\w]", body), f"{tag} would be stripped by Streamlit's HTML sanitiser"
    return js


def install() -> None:
    """Add the motion layer. Safe to call on every rerun: the script installs itself once per tab."""
    st.html(_check(FX_CSS))
    st.html(_check(FX_JS), unsafe_allow_javascript=True)
    from . import fx_show  # the louder half: rotating transitions, self-building charts, ghost cursor
    fx_show.install()
