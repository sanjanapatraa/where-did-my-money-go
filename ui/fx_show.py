"""Showtime layer: the louder half of the motion design, inspired by the Craftexa showcase scenes.

* five page transitions that take turns (circle curtain, falling shutters, tile storm, diagonal sweep, glitch)
* every Plotly chart builds itself: bars grow from their zero line, donut and sunburst slices spin in, lines draw,
  calendar squares pop, Sankey streams pour in; a scan line sweeps each chart while a terminal tag types its name
* headings decode from random glyphs, KPI cards flip in and flash when their count-up lands
* a ghost cursor shows first-time visitors that the dashboard's bars can be clicked
* a neon perspective grid under the aurora background, and a ripple wherever you click
* a motion switch in the corner: "full" or "calm" (calm is the default when the OS asks for reduced motion)

Presentation only, static text (no user data is interpolated), installed once per tab after ui/fx.py.
"""
from __future__ import annotations

import streamlit as st

from .fx import _check

SHOW_CSS = r"""
<style>
/* neon perspective grid under the aurora */
#fx-grid { position:fixed; left:-50%; right:-50%; bottom:0; height:46vh; z-index:0; pointer-events:none; perspective:420px; opacity:.5;
  -webkit-mask:linear-gradient(transparent,#000 70%); mask:linear-gradient(transparent,#000 70%); }
#fx-grid i { position:absolute; inset:0 0 -60% 0; transform:rotateX(64deg); transform-origin:50% 0;
  background:linear-gradient(rgba(236,72,153,.55) 1px,transparent 1px) 0 0/100% 46px,
             linear-gradient(90deg,rgba(139,92,246,.45) 1px,transparent 1px) 0 0/46px 100%;
  animation:gridRun 2.4s linear infinite; }
@keyframes gridRun { to { background-position:0 46px, 0 0; } }
@media (max-width:700px) { #fx-grid { opacity:.3; } }

/* click ripple */
.fx-rip { position:fixed; z-index:1003; width:16px; height:16px; margin:-8px 0 0 -8px; border-radius:50%; pointer-events:none;
  border:2px solid #F9A8D4; box-shadow:0 0 18px #EC4899; animation:rip .7s cubic-bezier(.2,.7,.3,1) forwards; }
@keyframes rip { to { transform:scale(6); opacity:0; } }

/* shared label for the transitions */
.fx-tlabel { position:fixed; inset:0; z-index:1001; display:grid; place-items:center; pointer-events:none; opacity:0; }
.fx-tlabel code { display:inline-block; overflow:hidden; white-space:nowrap; max-width:0; border-right:2px solid #45D6A0;
  color:#45D6A0; font:600 18px/1.4 'JetBrains Mono',monospace; text-shadow:0 0 12px rgba(69,214,160,.7); }
.fx-tlabel.play { animation:tl 1.1s ease forwards; } .fx-tlabel.play code { animation:typeIn .45s steps(30) .2s forwards; }
@keyframes tl { 0%{opacity:0} 15%,70%{opacity:1} 100%{opacity:0} }

/* 1. shutters fall, then lift */
#fx-shutter { position:fixed; inset:0; z-index:1000; display:flex; pointer-events:none; }
#fx-shutter i { flex:1; transform:scaleY(0); transform-origin:50% 0;
  background:linear-gradient(180deg,#1B1240,#3B0D4A 60%,#07070D); border-right:1px solid rgba(236,72,153,.35); }
#fx-shutter.play i { animation:shut 1.05s cubic-bezier(.7,0,.25,1) both; animation-delay:calc(var(--k) * 45ms); }
@keyframes shut { 0%{transform:scaleY(0); transform-origin:50% 0} 45%{transform:scaleY(1); transform-origin:50% 0}
  55%{transform:scaleY(1); transform-origin:50% 100%} 100%{transform:scaleY(0); transform-origin:50% 100%} }

/* 2. a storm of tiles that flips from where you clicked */
#fx-tiles { position:fixed; inset:0; z-index:1000; display:grid; grid-template-columns:repeat(12,1fr); grid-auto-rows:1fr; pointer-events:none; }
#fx-tiles i { transform:scale(0) rotate(45deg); border-radius:6px;
  background:linear-gradient(135deg,#7C3AED,#DB2777); box-shadow:0 0 20px rgba(219,39,119,.5); }
#fx-tiles.play i { animation:tile 1.1s cubic-bezier(.6,0,.3,1) both; animation-delay:var(--d); }
@keyframes tile { 0%{transform:scale(0) rotate(45deg)} 40%,55%{transform:scale(1.04) rotate(0); border-radius:0} 100%{transform:scale(0) rotate(-45deg); opacity:.2} }

/* 3. a diagonal neon blade sweeps across */
#fx-diag { position:fixed; top:-20%; bottom:-20%; left:0; width:180vw; z-index:1000; pointer-events:none; transform:translateX(calc(-180vw - 80vh)) skewX(-24deg); visibility:hidden;
  background:linear-gradient(90deg,transparent,#EC4899 6%,#1B1240 12%,#0B0820 50%,#1B1240 88%,#FBBF24 94%,transparent); }
#fx-diag.play { visibility:visible; animation:diag 1.05s cubic-bezier(.75,0,.25,1) forwards; }
@keyframes diag { to { transform:translateX(calc(100vw + 80vh)) skewX(-24deg); visibility:hidden; } }

/* 4. glitch: RGB-split title, slice jumps and scanlines */
#fx-glitch { position:fixed; inset:0; z-index:1000; pointer-events:none; display:grid; place-items:center; opacity:0;
  background:repeating-linear-gradient(0deg,rgba(255,255,255,.05) 0 1px,transparent 1px 3px),#07070D; }
#fx-glitch b { position:absolute; font:800 clamp(40px,8vw,110px)/1 'Plus Jakarta Sans',sans-serif; letter-spacing:-.05em; color:#fff; }
#fx-glitch b:nth-child(1) { color:#22D3EE; mix-blend-mode:screen; } #fx-glitch b:nth-child(2) { color:#F43F5E; mix-blend-mode:screen; }
#fx-glitch.play { animation:gl 1s steps(1) forwards; }
#fx-glitch.play b:nth-child(1) { animation:gA .5s steps(2) 3; } #fx-glitch.play b:nth-child(2) { animation:gB .5s steps(2) 3; }
#fx-glitch.play b:nth-child(3) { animation:gC .35s steps(3) 4; }
@keyframes gl { 0%{opacity:1} 70%{opacity:1; clip-path:inset(0)} 80%{clip-path:inset(30% 0 40% 0)} 90%{clip-path:inset(70% 0 5% 0)} 100%{opacity:0} }
@keyframes gA { 0%{transform:translate(-6px,2px); clip-path:inset(10% 0 60% 0)} 50%{transform:translate(5px,-3px); clip-path:inset(55% 0 10% 0)} }
@keyframes gB { 0%{transform:translate(6px,-2px); clip-path:inset(60% 0 15% 0)} 50%{transform:translate(-5px,3px); clip-path:inset(5% 0 70% 0)} }
@keyframes gC { 0%{transform:skewX(8deg)} 33%{transform:skewX(-6deg) translateX(4px)} 66%{transform:none} }

/* charts sit on glass panels with a glow that follows hover */
[data-testid="stPlotlyChart"] { position:relative; border-radius:18px; padding:6px 8px 4px; background:linear-gradient(160deg,rgba(23,19,54,.62),rgba(10,10,22,.5));
  border:1px solid rgba(255,255,255,.07); box-shadow:0 24px 50px -30px rgba(0,0,0,.9), inset 0 1px 0 rgba(255,255,255,.05);
  backdrop-filter:blur(6px); transition:border-color .3s, box-shadow .3s, transform .4s cubic-bezier(.2,.8,.2,1); }
[data-testid="stPlotlyChart"]:hover { border-color:rgba(236,72,153,.4); transform:translateY(-3px);
  box-shadow:0 30px 60px -28px rgba(139,92,246,.75), 0 0 0 1px rgba(139,92,246,.2), inset 0 1px 0 rgba(255,255,255,.08); }
/* charts build themselves */
.fx-plot-go .barlayer .point path { transform-box:fill-box; animation:barGrow .95s cubic-bezier(.2,.9,.2,1) both; animation-delay:var(--pd,0ms); }
@keyframes barGrow { from { transform:scale(var(--sx,1),var(--sy,1)); } }
.fx-plot-go .barlayer .point text, .fx-plot-go .bartext { animation:fadeUp .5s ease both; animation-delay:calc(var(--pd,0ms) + 650ms); }
@keyframes fadeUp { from { opacity:0; transform:translateY(6px); } }
.fx-plot-go .slice path.surface { transform-origin:0 0; animation:sliceIn 1s cubic-bezier(.3,1.35,.5,1) both; animation-delay:var(--pd,0ms); }
@keyframes sliceIn { from { transform:scale(.2) rotate(-70deg); opacity:0; } }
.fx-plot-go .scatterlayer .js-line { stroke-dasharray:var(--len); animation:draw 1.7s cubic-bezier(.6,0,.2,1) both; }
@keyframes draw { from { stroke-dashoffset:var(--len); } to { stroke-dashoffset:0; } }
.fx-plot-go .scatterlayer .js-fill { animation:fadeIn 1.2s ease .6s both; }
@keyframes fadeIn { from { opacity:0; } }
.fx-plot-go .scatterlayer .points path { transform-box:fill-box; transform-origin:center; animation:ptPop .55s cubic-bezier(.3,1.7,.5,1) both;
  animation-delay:var(--pd,0ms); }
@keyframes ptPop { from { transform:scale(0); opacity:0; } }
.fx-plot-go .sankey-node rect { transform-box:fill-box; transform-origin:50% 50%; animation:nodeIn .7s cubic-bezier(.3,1.5,.5,1) both;
  animation-delay:var(--pd,0ms); }
@keyframes nodeIn { from { transform:scaleY(0); opacity:0; } }
.fx-plot-go .sankey-link { animation:linkIn 1.1s ease both; animation-delay:var(--pd,0ms); }
@keyframes linkIn { from { opacity:0; clip-path:inset(0 100% 0 0); } to { clip-path:inset(0 0 0 0); } }
.fx-scanbox { position:absolute; inset:0; pointer-events:none; z-index:5; overflow:hidden; border-radius:14px; }
.fx-scanbox::before { content:""; position:absolute; left:0; right:0; top:0; height:2px; background:#45D6A0; box-shadow:0 0 18px 3px rgba(69,214,160,.7);
  animation:scanDown 1.3s ease-in-out forwards; }
.fx-scanbox::after { content:""; position:absolute; inset:0; background:linear-gradient(180deg,rgba(69,214,160,.08),transparent 30%);
  animation:fadeOut 1.4s ease forwards; }
@keyframes fadeOut { to { opacity:0; } }
.fx-scanbox code { position:absolute; right:10px; top:8px; display:inline-block; overflow:hidden; white-space:nowrap; max-width:0;
  border-right:2px solid #45D6A0; color:#45D6A0; font:600 11.5px/1.5 'JetBrains Mono',monospace; background:rgba(7,18,18,.85);
  padding:2px 6px; border-radius:6px; animation:typeIn .6s steps(32) .1s forwards, fadeOut .4s ease 1.9s forwards; }

/* KPI cards flip in one by one and flash when their number lands */
.fx-in .card.kpi { animation:kpiIn .95s cubic-bezier(.2,.8,.2,1) both !important; animation-delay:calc(var(--fx-d,0ms) + var(--ki,0) * 110ms) !important; }
.kpi.d2 { --ki:1; } .kpi.d3 { --ki:2; } .kpi.d4 { --ki:3; } .kpi.d5 { --ki:4; }
@keyframes kpiIn { from { transform:perspective(900px) rotateY(-70deg) translateZ(-60px); opacity:0; filter:blur(6px); } }
.card.kpi.fx-done .value { animation:landed .9s ease; }
@keyframes landed { 0% { filter:drop-shadow(0 0 0 rgba(249,168,212,0)); transform:scale(1); }
  30% { filter:drop-shadow(0 0 16px rgba(249,168,212,.95)); transform:scale(1.08); } 100% { filter:none; transform:none; } }
.card.kpi .value { display:inline-block; transform-origin:0 60%; }

/* ghost cursor that demonstrates a click */
#fx-ghost { position:fixed; left:0; top:0; z-index:1004; pointer-events:none; width:26px; height:26px; opacity:0;
  filter:drop-shadow(0 4px 10px rgba(0,0,0,.6)); }
.fx-tip { position:fixed; z-index:1004; pointer-events:none; padding:10px 14px; border-radius:12px; max-width:260px;
  font:700 14px/1.35 'Plus Jakarta Sans',sans-serif; color:#0B0820; background:linear-gradient(110deg,#FDE68A,#F9A8D4);
  box-shadow:0 18px 40px -12px rgba(236,72,153,.8); transform-origin:0 0; }

/* motion switch */
#fx-motion { position:fixed; left:14px; bottom:14px; z-index:1002; display:flex; align-items:center; gap:7px; padding:7px 12px;
  border-radius:999px; cursor:pointer; font:700 12px/1 'Plus Jakarta Sans',sans-serif; color:#E9D5FF; letter-spacing:.02em;
  background:rgba(20,14,44,.82); border:1px solid rgba(196,181,253,.3); backdrop-filter:blur(10px); transition:transform .2s, border-color .2s; }
#fx-motion:hover { transform:translateY(-2px); border-color:#F472B6; }
@media (max-width:700px) { #fx-motion { left:10px; bottom:10px; padding:7px 9px; } #fx-motion span:last-child { display:none; }
  #fx-toast { left:12px; right:12px; bottom:52px; max-width:none; } }
#fx-motion .sw { width:26px; height:14px; border-radius:8px; background:#334155; position:relative; transition:background .25s; }
#fx-motion .sw::after { content:""; position:absolute; top:2px; left:2px; width:10px; height:10px; border-radius:50%; background:#fff; transition:left .25s; }
#fx-motion.on .sw { background:linear-gradient(90deg,#8B5CF6,#EC4899); } #fx-motion.on .sw::after { left:14px; }
#fx-toast { position:fixed; left:14px; bottom:56px; z-index:1002; max-width:300px; padding:12px 14px; border-radius:14px;
  font:600 13px/1.45 'Plus Jakarta Sans',sans-serif; color:#E2E8F0; background:rgba(20,14,44,.94); border:1px solid rgba(244,114,182,.45);
  box-shadow:0 20px 50px -20px rgba(236,72,153,.7); }
html.fx-calm #fx-grid i { animation:none; }
</style>
"""

SHOW_JS = r"""
<div id="fx-show-root" hidden></div>
<script>
(() => {
  const W = window, D = document, fx = W.__wdmmgFx;
  if (!fx || fx.show) return;
  fx.show = true;
  const calm = fx.calm;
  const fine = W.matchMedia('(pointer: fine)').matches && W.innerWidth > 900;
  const el = (tag, id, cls) => { const e = D.createElement(tag); if (id) e.id = id; if (cls) e.className = cls; return e; };

  /* ---------- motion switch (always shown, so calm mode can be turned off) ---------- */
  const sw = el('div', 'fx-motion'), knob = el('span', null, 'sw'), txt = el('span');
  sw.append(knob, txt); sw.classList.toggle('on', !calm);
  txt.textContent = calm ? 'Motion: calm' : 'Motion: full';
  sw.title = 'Switch animations between full and calm';
  sw.addEventListener('click', () => { try { W.localStorage.setItem('wdmmg-motion', calm ? 'full' : 'calm'); } catch (e) {} location.reload(); });
  D.body.appendChild(sw);
  if (calm && fx.osCalm && !fx.saved) {
    const t = el('div', 'fx-toast');
    t.textContent = 'Your device asks for reduced motion, so the animations are calm. Flip the switch below for the full show.';
    D.body.appendChild(t); setTimeout(() => t.remove(), 9000);
  }
  if (calm) return;

  /* ---------- neon grid + click ripples ---------- */
  const grid = el('div', 'fx-grid'); grid.appendChild(el('i'));
  const dotsC = D.getElementById('fx-dots'); D.body.insertBefore(grid, dotsC ? dotsC.nextSibling : null);
  D.addEventListener('pointerdown', e => {
    const r = el('div', null, 'fx-rip'); r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
    D.body.appendChild(r); setTimeout(() => r.remove(), 750);
  }, true);

  /* ---------- page transitions that take turns ---------- */
  const label = el('div', null, 'fx-tlabel'), code = el('code'); label.appendChild(code); D.body.appendChild(label);
  const shutter = el('div', 'fx-shutter'); for (let k = 0; k !== 9; k++) { const i = el('i'); i.style.setProperty('--k', k); shutter.appendChild(i); }
  const tiles = el('div', 'fx-tiles'); const COLS = 12, ROWS = 7;
  for (let k = 0; k !== COLS * ROWS; k++) tiles.appendChild(el('i'));
  const diag = el('div', 'fx-diag');
  const glitch = el('div', 'fx-glitch'); for (let k = 0; k !== 3; k++) { const b = el('b'); b.textContent = 'where did my money go'; glitch.appendChild(b); }
  [shutter, tiles, diag, glitch].forEach(x => D.body.appendChild(x));
  const replay = x => { x.classList.remove('play'); void x.offsetWidth; x.classList.add('play'); };
  const ORDER = ['shutter', 'tiles', 'diag', 'glitch', 'circle'];
  fx.altTransition = (page, click, n) => {
    const kind = ORDER[(n - 2) % ORDER.length];
    if (kind === 'circle') return false;
    code.textContent = '> wdmmg open --page ' + page;
    if (kind === 'tiles') {
      const cx = click[0] / W.innerWidth * COLS, cy = click[1] / W.innerHeight * ROWS;
      [...tiles.children].forEach((t, k) => {
        const dx = k % COLS - cx, dy = Math.floor(k / COLS) - cy;
        t.style.setProperty('--d', `${Math.round(Math.hypot(dx, dy) * 38)}ms`);
      });
    }
    replay({shutter, tiles, diag, glitch}[kind]); replay(label);
    return true;
  };

  /* ---------- headings decode from random glyphs ---------- */
  const GLYPHS = '₹$%#*+=?/0123456789abcdefxz';
  function scramble(node, h) {
    const final = node.nodeValue; if (!final || !final.trim()) return;
    h.dataset.fxBusy = '1';
    const t0 = performance.now(), dur = 650 + final.length * 18;
    (function step(t) {
      const k = Math.min(1, (t - t0) / dur);
      const n = Math.floor(final.length * k);
      let out = final.slice(0, n);
      for (let i = n; i !== final.length; i++) out += final[i] === ' ' ? ' ' : GLYPHS[(Math.random() * GLYPHS.length) | 0];
      node.nodeValue = out;
      if (k !== 1) requestAnimationFrame(step); else { node.nodeValue = final; delete h.dataset.fxBusy; }
    })(t0);
  }
  function decodeHeadings(root) {
    root.querySelectorAll('.page-title, .section').forEach(h => {
      const tn = [...h.childNodes].find(c => c.nodeType === 3 && c.nodeValue.trim());
      // our own frames rewrite the text: only a heading Streamlit replaced (not one we are decoding) starts again
      if (!tn || h.dataset.fxBusy || h.dataset.fxDec === tn.nodeValue) return;
      h.dataset.fxDec = tn.nodeValue; scramble(tn, h);
    });
  }

  /* ---------- charts build themselves ---------- */
  const seen = new WeakSet();
  const plotIO = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { plotIO.unobserve(e.target); play(e.target); } }),
    {threshold:.15});
  function play(gd) {
    if (gd.dataset.fxPlot) return; gd.dataset.fxPlot = '1';
    const full = gd._fullData || [], bars = full.filter(t => t.type === 'bar');
    gd.querySelectorAll('.barlayer .trace').forEach((tr, ti) => {
      const t = bars[ti] || {}, h = t.orientation === 'h', vals = (h ? t.x : t.y) || [];
      tr.querySelectorAll('.point').forEach((p, j) => {
        const neg = Number(vals[j]) < 0;
        p.style.setProperty('--pd', `${ti * 140 + j * 60}ms`);
        p.style.setProperty('--sx', h ? 0 : 1); p.style.setProperty('--sy', h ? 1 : 0);
        const path = p.querySelector('path');
        if (path) path.style.transformOrigin = h ? (neg ? 'right center' : 'left center') : (neg ? 'center top' : 'center bottom');
      });
    });
    gd.querySelectorAll('.slice').forEach((s, j) => s.style.setProperty('--pd', `${Math.min(j * 55, 1100)}ms`));
    gd.querySelectorAll('.scatterlayer .trace').forEach(tr => tr.querySelectorAll('.points path').forEach((p, j) =>
      p.style.setProperty('--pd', `${Math.min(j * 16, 900)}ms`)));
    gd.querySelectorAll('.scatterlayer .js-line').forEach(l => { try { l.style.setProperty('--len', Math.ceil(l.getTotalLength()) + 1); } catch (e) {} });
    gd.querySelectorAll('.sankey-node').forEach((s, j) => s.style.setProperty('--pd', `${j * 70}ms`));
    gd.querySelectorAll('.sankey-link').forEach((s, j) => s.style.setProperty('--pd', `${300 + j * 45}ms`));
    gd.classList.add('fx-plot-go');
    setTimeout(() => gd.classList.remove('fx-plot-go'), 3400);
    const box = gd.closest('[data-testid="stPlotlyChart"]');
    if (box) {
      const s = el('div', null, 'fx-scanbox'), c = el('code');
      const title = ((gd.layout && gd.layout.title && (gd.layout.title.text || gd.layout.title)) || 'chart') + '';
      c.textContent = '> render ' + title.replace(/<[^>]*>/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 26);
      s.appendChild(c); box.appendChild(s); setTimeout(() => s.remove(), 2600);
    }
  }
  function watchPlots(root) {
    root.querySelectorAll('.js-plotly-plot').forEach(gd => {
      if (seen.has(gd) || !gd.querySelector('.main-svg')) return;
      seen.add(gd); plotIO.observe(gd);
    });
  }

  /* ---------- ghost cursor: shows first-time visitors that the bars can be clicked ---------- */
  let toured = false; try { toured = !!W.sessionStorage.getItem('wdmmg-tour'); } catch (e) {}
  function tour() {
    if (toured || !fine || !/dashboard/.test(location.pathname)) return;
    const gd = [...D.querySelectorAll('.js-plotly-plot')].find(g => /Biggest changes/.test(JSON.stringify((g.layout || {}).title || '')));
    const target = gd && gd.querySelector('.barlayer .point path');
    if (!target) return;
    const r = target.getBoundingClientRect();
    if (r.top < 60 || r.bottom > W.innerHeight - 40) return;
    toured = true; try { W.sessionStorage.setItem('wdmmg-tour', '1'); } catch (e) {}
    const NS = 'http://www.w3.org/2000/svg', svg = D.createElementNS(NS, 'svg'), path = D.createElementNS(NS, 'path');
    svg.setAttribute('viewBox', '0 0 24 24'); svg.id = 'fx-ghost';
    path.setAttribute('d', 'M3 2l17 9-7.5 1.8L9 20z'); path.setAttribute('fill', '#fff'); path.setAttribute('stroke', '#0B0820'); path.setAttribute('stroke-width', '1.5');
    svg.appendChild(path); D.body.appendChild(svg);
    const tx = r.left + r.width * .55, ty = r.top + r.height / 2, sx = W.innerWidth - 120, sy = W.innerHeight - 90;
    const a = svg.animate([{transform:`translate(${sx}px,${sy}px)`, opacity:0}, {transform:`translate(${sx}px,${sy}px)`, opacity:1, offset:.15},
      {transform:`translate(${tx}px,${ty}px)`, opacity:1, offset:.75}, {transform:`translate(${tx}px,${ty}px) scale(.82)`, opacity:1}],
      {duration:1500, easing:'cubic-bezier(.6,0,.2,1)', fill:'forwards'});
    a.onfinish = () => {
      const rip = el('div', null, 'fx-rip'); rip.style.left = tx + 'px'; rip.style.top = ty + 'px'; D.body.appendChild(rip);
      setTimeout(() => rip.remove(), 750);
      const tip = el('div', null, 'fx-tip'); tip.textContent = 'Psst: click any bar (or calendar day, or slice) to drill in';
      tip.style.left = Math.min(tx + 18, W.innerWidth - 280) + 'px'; tip.style.top = (ty + 16) + 'px'; D.body.appendChild(tip);
      tip.animate([{transform:'scale(.2) translate(-30px,-30px)', opacity:0}, {transform:'scale(1.06)', opacity:1, offset:.7}, {transform:'none', opacity:1}],
        {duration:550, easing:'cubic-bezier(.3,1.5,.5,1)', fill:'forwards'});
      svg.animate([{opacity:1}, {opacity:0}], {duration:400, delay:700, fill:'forwards'});
      setTimeout(() => { tip.animate([{opacity:1}, {opacity:0, transform:'translateY(-10px)'}], {duration:400, fill:'forwards'}); }, 3600);
      setTimeout(() => { tip.remove(); svg.remove(); }, 4100);
    };
  }

  fx.onScan = main => { decodeHeadings(main); watchPlots(main); clearTimeout(fx.tourT); fx.tourT = setTimeout(tour, 2200); };
  fx.onReveal = () => {};
  const main = D.querySelector('[data-testid="stMain"]'); if (main) fx.onScan(main);
})();
</script>
"""


def install() -> None:
    st.html(_check(SHOW_CSS))
    st.html(_check(SHOW_JS), unsafe_allow_javascript=True)
