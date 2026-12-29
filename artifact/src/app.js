/* Results page: renders the artifact data (evidence.json, the vector files) and re-runs the checks
   that can run in a browser.  Text from the data is always inserted with textContent. */
(() => {
'use strict';

const EV = JSON.parse(document.getElementById('evidence').textContent);
const VEC = JSON.parse(document.getElementById('vectors').textContent);
const FPGA = JSON.parse(document.getElementById('fpga').textContent);
if (FPGA) {                                         // measured Vivado figures present: one more claim
  EV.claims.push({ id: `E${EV.claims.length + 1}`, basis: 'measured',
    claim: `Vivado results of this repository's RTL (${FPGA.device}, ${FPGA.tool}; ${FPGA.config}): ${FPGA.dsp} DSP, ${FPGA.lut} LUT, ${FPGA.ff} FF, ${Math.round(FPGA.fmax_mhz)} MHz maximum clock, ${FPGA.power_mw} mW.`,
    evidence: 'artifact/data/fpga_measured.json, read from the Vivado reports',
    reproduce: 'vivado -mode batch -source scripts/vivado_synth.tcl' });
}
const SVGNS = 'http://www.w3.org/2000/svg';
const MODES = ['paper', 'fine'];
const MODE_NAME = { paper: "paper's constants", fine: 'fine constants' };
const MODE_CLS = { paper: '1', fine: '2' };
const SIZES = [8, 16, 32, 64, 128];
const SIZE_CLS = { 8: 'g', 16: '4', 32: '1', 64: '3', 128: '2' };
const LONGK = ['dct16', 'dct32', 'dct64', 'dct128'];
/* ---------------------------------------------------------------- DOM helpers ---------- */
function put(e, props, kids) {
  for (const [k, v] of Object.entries(props || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k === 'class') e.setAttribute('class', v);
    else if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : String(v));
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return e;
}
const h = (tag, props, ...kids) => put(document.createElement(tag), props, kids);
const sv = (tag, props, ...kids) => put(document.createElementNS(SVGNS, tag), props, kids);
const $ = (id) => document.getElementById(id);

const fx = (x, d = 2) => Number(x).toFixed(d);
const int = (x) => Number(x).toLocaleString('en-US');
const pct = (x, d = 0) => `${(100 * x).toFixed(d)} %`;
const sci = (x) => Number(x).toExponential(2);
const sign = (x, d = 2) => (x >= 0 ? '+' : '−') + Math.abs(x).toFixed(d);
const SUP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
const pow10 = (v) => `10${String(Math.round(Math.log10(v))).split('').map((c) => SUP[c]).join('')}`;

const ICONS = {
  check: 'M3 8.5l3.3 3.3L13 4.6',
  cross: 'M4 4l8 8M12 4l-8 8',
  built: 'M3.5 3.5h9v9h-9z',
  live: 'M5 3.2l7.2 4.8L5 12.8z',
  ci: 'M8 3a5 5 0 100 10A5 5 0 008 3zM8 5.5V8l2 1.2',
  paper: 'M4.5 2.5h5l2.5 2.5v8.5h-7.5zM6.5 8h3.5M6.5 10.5h3.5',
  pending: 'M8 3a5 5 0 100 10A5 5 0 008 3zM8 5v3.2l2.2 1.3',
  run: 'M3 8a5 5 0 105-5',
};
function icon(name, fill) {
  return sv('svg', { viewBox: '0 0 16 16', 'aria-hidden': 'true' },
    sv('path', { d: ICONS[name], fill: fill ? 'currentColor' : 'none', stroke: 'currentColor',
                 'stroke-width': 1.7, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}
const BASIS = {
  built: ['built', 'built here', false], live: ['live', 'live in this page', true],
  ci: ['ci', 'checked in CI', false], paper: ['paper', 'quoted from the paper', false],
  measured: ['built', 'measured with Vivado', true], pending: ['pending', 'pending', false],
  local: ['built', 'checked on the build machine', false], projected: ['pending', 'projected, not measured', false],
};
function chip(kind, label) {
  const [ic, text, fill] = BASIS[kind];
  return h('span', { class: `chip ${kind}` }, icon(ic, fill), label || text);
}
function status(kind, text) {            // pass | fail | run | caught
  return h('span', { class: `st ${kind}` }, icon(kind === 'fail' ? 'cross' : kind === 'run' ? 'run' : 'check'), text);
}

/* ---------------------------------------------------------------- tooltip -------------- */
const tip = h('div', { class: 'tip', role: 'tooltip' });
document.body.append(tip);
function tipShow(x, y, head, rows) {
  tip.replaceChildren();
  if (head) tip.append(h('div', { class: 't-h', text: head }));
  for (const r of rows) {
    tip.append(h('div', { class: 't-r' },
      r.cls ? sv('svg', { width: 12, height: 4, 'aria-hidden': 'true' }, sv('line', { x1: 0, x2: 12, y1: 2, y2: 2, class: `ln ${r.cls}` })) : null,
      h('span', { text: r.name }), r.value !== undefined ? h('b', { text: r.value }) : null));
  }
  tip.classList.add('on');
  const w = tip.offsetWidth, hgt = tip.offsetHeight;
  let left = x + 14, top = y + 14;
  if (left + w > window.innerWidth - 8) left = x - w - 14;
  if (top + hgt > window.innerHeight - 8) top = y - hgt - 14;
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${Math.max(8, top)}px`;
}
const tipHide = () => tip.classList.remove('on');
const tipAtEl = (el, head, rows) => { const r = el.getBoundingClientRect(); tipShow(r.left + r.width / 2, r.top, head, rows); };

/* ---------------------------------------------------------------- scales and ticks ----- */
function niceStep(range, n) {
  const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
  return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}
function ticksLinear(lo, hi, n) {
  const step = niceStep(hi - lo, n), out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v / step) * step);
  return out;
}
const lin = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

/* ---------------------------------------------------------------- figure + card -------- */
function figure(draw, minW = 280) {
  const box = h('div', { class: minW > 280 ? 'fig scroll' : 'fig' });
  let last = 0;
  const render = () => {
    const w = Math.floor(box.clientWidth);
    if (w < 40 || w === last) return;
    last = w;
    box.replaceChildren(draw(Math.max(minW, w)));
  };
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(render).observe(box);
  else window.addEventListener('resize', render);
  box.render = () => { last = 0; render(); };
  requestAnimationFrame(render);
  return box;
}
function tableEl(t, cls) {
  const ths = t.head.map((c, i) => h('th', { class: t.num && t.num.includes(i) ? 'n' : '' }, c));
  const rows = t.rows.map((r) => h('tr', { class: r.hl ? 'hl' : '' },
    (r.cells || r).map((c, i) => h('td', { class: t.num && t.num.includes(i) ? 'n' : '' }, c))));
  return h('div', { class: 'tw' }, h('table', { class: cls || '' }, h('thead', {}, h('tr', {}, ths)), h('tbody', {}, rows)));
}
/* card({title, sub, legend:[{cls,text,kind}], fig, table, note}) */
function card(o) {
  const body = o.fig || h('div');
  let view = null;
  const kids = [];
  const head = h('header', {}, h('div', {}, h('h3', { text: o.title }), o.sub ? h('div', { class: 'sub', text: o.sub }) : null));
  if (o.table && o.fig) {
    const btn = h('button', { class: 'btn', type: 'button', 'aria-pressed': 'false' }, 'Table view');
    view = tableEl(o.table);
    view.hidden = true;
    btn.addEventListener('click', () => {
      const on = btn.getAttribute('aria-pressed') !== 'true';
      btn.setAttribute('aria-pressed', String(on));
      btn.textContent = on ? 'Chart view' : 'Table view';
      view.hidden = !on;
      body.hidden = on;
      if (!on && body.render) body.render();
    });
    head.append(btn);
  }
  kids.push(head);
  if (o.legend) {
    kids.push(h('div', { class: 'legend' }, o.legend.map((l) => h('span', {},
      h('i', { class: `${l.kind || ''}`, style: l.kind ? `background:${l.color || 'var(--ink-2)'}` : `border-top-color:${l.color || 'var(--ink-2)'}${l.dash ? ';border-top-style:dashed' : ''}` }, null),
      l.text))));
  }
  kids.push(body);
  if (view) kids.push(view);
  if (o.extra) kids.push(o.extra);
  if (o.note) kids.push(h('p', { class: 'note' }, o.note));
  return h('div', { class: 'card', id: o.id }, kids);
}
const legendKey = (cls, text, kind, dash) => ({ text, kind, dash, color: cls === 'g' ? 'var(--ink-2)' : `var(--s${cls})` });

/* ---------------------------------------------------------------- chart primitives ----- */
function axes(svg, g) {
  /* g: {x0, x1, y0, y1 (pixel box), xt:[{v,label}], yt:[{v,label}], sx, sy, xTitle, yTitle} */
  for (const t of g.yt) {
    const y = g.sy(t.v);
    svg.append(sv('line', { x1: g.x0, x2: g.x1, y1: y, y2: y, class: 'gridline' }),
               sv('text', { x: g.x0 - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-text', text: t.label }));
  }
  svg.append(sv('line', { x1: g.x0, x2: g.x1, y1: g.y1, y2: g.y1, class: 'axisline' }));
  for (const t of g.xt) {
    svg.append(sv('text', { x: g.sx(t.v), y: g.y1 + 18, 'text-anchor': 'middle', class: 'chart-text', text: t.label }));
  }
  if (g.xTitle) svg.append(sv('text', { x: (g.x0 + g.x1) / 2, y: g.y1 + 36, 'text-anchor': 'middle', class: 'chart-text', text: g.xTitle }));
  if (g.yTitle) svg.append(sv('text', { x: g.x0 - 8, y: g.y0 - 10, 'text-anchor': 'start', class: 'chart-text', text: g.yTitle }));
}

/* Line chart over a shared categorical/numeric x list.
   o: {xs, series:[{name, cls, values, width?, label?}], y:{min,max,fmt}, xTitle, yTitle, height, refs:[{y,label,cls}], xFmt, valFmt} */
function lineChart(o) {
  return (W) => {
    const H = o.height || 320, wide = W >= 560;
    const m = { l: 48, r: wide ? (o.rightPad || 112) : 14, t: 26, b: 44 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const sx = lin(o.xs[0], o.xs[o.xs.length - 1], x0 + 6, x1 - 6), sy = lin(o.y.min, o.y.max, y1, y0);
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle || 'chart', tabindex: 0 });
    axes(svg, {
      x0, x1, y0, y1, sx, sy, xTitle: o.xTitle, yTitle: o.yTitle,
      xt: o.xs.map((v) => ({ v, label: (o.xFmt || String)(v) })),
      yt: ticksLinear(o.y.min, o.y.max, 6).map((v) => ({ v, label: (o.y.fmt || String)(v) })),
    });
    for (const r of o.refs || []) {
      const right = r.side === 'r';
      svg.append(sv('line', { x1: x0, x2: x1, y1: sy(r.y), y2: sy(r.y), class: `ref ${r.cls}` }),
                 sv('text', { x: right ? x1 - 6 : x0 + 6, y: sy(r.y) - 5, 'text-anchor': right ? 'end' : 'start', class: 'chart-text', text: wide || !r.short ? r.label : r.short }));
    }
    for (const s of o.series) {
      const pts = s.values.map((v, i) => [sx(o.xs[i]), sy(v)]);
      svg.append(sv('polyline', { points: pts.map((p) => p.join(',')).join(' '), class: `ln ${s.cls}${s.dash ? ' dash' : ''}`, style: s.width ? `stroke-width:${s.width}` : null }));
      if (!s.noMarkers) for (const p of pts) svg.append(sv('circle', { cx: p[0], cy: p[1], r: 4, class: `${s.cls.replace('c', 'f')} ring` }));
      if (wide && s.label !== false) {
        const e = pts[pts.length - 1];
        svg.append(sv('text', { x: e[0] + 10, y: e[1] + 4, class: 'chart-text ink b', text: s.label || s.name }));
      }
    }
    const cross = sv('line', { y1: y0, y2: y1, class: 'cross', visibility: 'hidden' });
    svg.append(cross);
    let cur = -1;
    const show = (i, ev, el) => {
      cur = i;
      cross.setAttribute('x1', sx(o.xs[i])); cross.setAttribute('x2', sx(o.xs[i])); cross.setAttribute('visibility', 'visible');
      const rows = o.tipRows ? o.tipRows(i) : o.series.map((s) => ({ name: s.name, cls: s.cls, value: (o.valFmt || String)(s.values[i]) }));
      const head = `${o.xTitle ? o.xTitle + ' ' : ''}${(o.xFmt || String)(o.xs[i])}`;
      if (ev) tipShow(ev.clientX, ev.clientY, head, rows); else tipAtEl(svg, head, rows);
    };
    const hide = () => { cross.setAttribute('visibility', 'hidden'); tipHide(); cur = -1; };
    const hit = sv('rect', { x: x0, y: y0, width: x1 - x0, height: y1 - y0, class: 'hit' });
    hit.addEventListener('pointermove', (ev) => {
      const r = svg.getBoundingClientRect(), px = ev.clientX - r.left;
      let best = 0, bd = 1e9;
      o.xs.forEach((v, i) => { const d = Math.abs(sx(v) - px); if (d < bd) { bd = d; best = i; } });
      show(best, ev);
    });
    hit.addEventListener('pointerleave', hide);
    svg.append(hit);
    svg.addEventListener('keydown', (ev) => {
      if (ev.key === 'ArrowRight') show(Math.min(o.xs.length - 1, cur + 1), null);
      else if (ev.key === 'ArrowLeft') show(Math.max(0, cur < 0 ? 0 : cur - 1), null);
      else if (ev.key === 'Escape') hide();
      else return;
      ev.preventDefault();
    });
    svg.addEventListener('blur', hide);
    return svg;
  };
}

/* Grouped columns: o: {cats, series:[{name,cls,values}], y:{min,max,fmt}, yTitle, height, valFmt, catTitle} */
function groupedBars(o) {
  return (W) => {
    const H = o.height || 300, m = { l: 52, r: 14, t: 26, b: 44 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const sy = lin(o.y.min, o.y.max, y1, y0);
    const slot = (x1 - x0) / o.cats.length, n = o.series.length;
    const bw = Math.min(16, Math.max(6, (slot - 14) / n - 2)), gap = 2;
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle });
    axes(svg, { x0, x1, y0, y1, sx: (i) => x0 + slot * (i + 0.5), sy, yTitle: o.yTitle, xt: o.cats.map((c, i) => ({ v: i, label: c })), xTitle: o.catTitle,
                yt: ticksLinear(o.y.min, o.y.max, 5).map((v) => ({ v, label: (o.y.fmt || String)(v) })) });
    o.cats.forEach((c, i) => {
      const cx = x0 + slot * (i + 0.5), gw = n * bw + (n - 1) * gap;
      o.series.forEach((s, j) => {
        const v = s.values[i], top = sy(Math.max(o.y.min, v)), bx = cx - gw / 2 + j * (bw + gap), r = Math.min(4, bw / 2, y1 - top);
        const d = `M${bx},${y1}V${top + r}Q${bx},${top} ${bx + r},${top}H${bx + bw - r}Q${bx + bw},${top} ${bx + bw},${top + r}V${y1}Z`;
        svg.append(sv('path', { d, class: s.cls.replace('c', 'f') }));
      });
      const band = sv('rect', { x: cx - slot / 2, y: y0, width: slot, height: y1 - y0, class: 'hit mark', tabindex: 0, 'aria-label': `${c}: ` + o.series.map((s) => `${s.name} ${(o.valFmt || String)(s.values[i])}`).join(', ') });
      const rows = o.series.map((s) => ({ name: s.name, cls: s.cls, value: (o.valFmt || String)(s.values[i]) }));
      band.addEventListener('pointermove', (ev) => tipShow(ev.clientX, ev.clientY, c, rows));
      band.addEventListener('pointerleave', tipHide);
      band.addEventListener('focus', () => tipAtEl(band, c, rows));
      band.addEventListener('blur', tipHide);
      svg.append(band);
    });
    return svg;
  };
}

/* Scatter with a nearest-point hit layer.  o: {points:[{x,y,cls,r,shape,label,tip:{head,rows}}], x:{min,max,fmt,log}, y:{min,max,fmt,log}, ...} */
function scatter(o) {
  return (W) => {
    const H = o.height || 340, m = { l: 58, r: 16, t: 26, b: 46 };
    const x0 = m.l, x1 = W - m.r, y0 = m.t, y1 = H - m.b;
    const f = (a) => (a.log ? Math.log10 : (v) => v);
    const sx = lin(f(o.x)(o.x.min), f(o.x)(o.x.max), x0 + 6, x1 - 6), sy = lin(f(o.y)(o.y.min), f(o.y)(o.y.max), y1, y0);
    const px = (v) => sx(f(o.x)(v)), py = (v) => sy(f(o.y)(v));
    const svg = sv('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.aria || o.yTitle });
    const yt = o.y.log
      ? Array.from({ length: Math.log10(o.y.max / o.y.min) + 1 }, (_, i) => o.y.min * Math.pow(10, i)).map((v) => ({ v, label: o.y.fmt(v) }))
      : ticksLinear(o.y.min, o.y.max, 5).map((v) => ({ v, label: o.y.fmt(v) }));
    axes(svg, { x0, x1, y0, y1, sx: px, sy: py, xTitle: o.xTitle, yTitle: o.yTitle, xt: ticksLinear(o.x.min, o.x.max, 8).map((v) => ({ v, label: o.x.fmt(v) })), yt });
    for (const l of o.lines || []) {
      svg.append(sv('polyline', { points: l.pts.map((p) => `${px(p[0])},${py(p[1])}`).join(' '), class: `ln ${l.cls}`, style: 'stroke-width:1.5' }));
    }
    const pts = o.points.map((p) => ({ ...p, X: px(p.x), Y: py(p.y) }));
    for (const p of pts.filter((q) => !q.top)) svg.append(markOf(p));
    for (const p of pts.filter((q) => q.top)) svg.append(markOf(p));
    for (const p of pts.filter((q) => q.label)) {
      svg.append(sv('text', { x: p.X + (p.dx ?? 10), y: p.Y + (p.dy ?? 4), class: 'chart-text ink b', 'text-anchor': p.anchor || 'start', text: p.label }));
    }
    const hit = sv('rect', { x: x0, y: y0, width: x1 - x0, height: y1 - y0, class: 'hit' });
    const ring = sv('circle', { r: 9, fill: 'none', class: 'ci-ink', 'stroke-width': 1.5, visibility: 'hidden', 'pointer-events': 'none' });
    hit.addEventListener('pointermove', (ev) => {
      const r = svg.getBoundingClientRect(), qx = ev.clientX - r.left, qy = ev.clientY - r.top;
      let best = null, bd = 1e9;
      for (const p of pts) { const d = (p.X - qx) ** 2 + (p.Y - qy) ** 2; if (d < bd) { bd = d; best = p; } }
      if (best && bd < 40 * 40) {
        ring.setAttribute('cx', best.X); ring.setAttribute('cy', best.Y); ring.setAttribute('visibility', 'visible');
        tipShow(ev.clientX, ev.clientY, best.tip.head, best.tip.rows);
      } else { ring.setAttribute('visibility', 'hidden'); tipHide(); }
    });
    hit.addEventListener('pointerleave', () => { ring.setAttribute('visibility', 'hidden'); tipHide(); });
    svg.append(ring, hit);
    return svg;
  };
  function markOf(p) {
    if (p.shape === 'diamond') {
      const r = p.r || 6;
      return sv('path', { d: `M${p.X},${p.Y - r}L${p.X + r},${p.Y}L${p.X},${p.Y + r}L${p.X - r},${p.Y}Z`, class: `${p.fill || 'fi'} ring` });
    }
    return sv('circle', { cx: p.X, cy: p.Y, r: p.r || 4, class: `${p.fill || 'fg'} ring`, style: p.opacity ? `opacity:${p.opacity}` : null });
  }
}

/* ================================================================================= live checks */
/* ================================================================================= live checks */
const MAN = JSON.parse(VEC['manifest.json']);
const VSETS = Object.keys(MAN);
const SUFFIX = { in: 'in.txt', out: 'out.txt', stim: 'stim.hex', expect: 'expect.hex' };
const KIND = { dct8: '8-point, streamed', dct2d8: '8 × 8 2-D, streamed', dct16: '16-point', dct32: '32-point', dct64: '64-point', dct128: '128-point' };
const STREAM = VSETS.filter((n) => MAN[n].kind === 'dct8' || MAN[n].kind === 'dct2d8');
const ofKinds = (...k) => VSETS.filter((n) => k.includes(MAN[n].kind));
const WORDS = (n) => MAN[n].outputs ?? MAN[n].frames * MAN[n].n;
const LIVE = { sets: null, faults: [], manifest: null, consts: null, ms: 0, pass: null };
const tick = () => new Promise((r) => setTimeout(r, 0));
const P2 = (s) => Math.pow(2, s);
const cloneJson = (o) => JSON.parse(JSON.stringify(o));
const sameSet = (x, y) => x.length === y.length && x.every((v) => y.includes(v));
const close = (a, b) => Math.abs(a - b) <= 1e-9 + 2e-6 * Math.abs(b);

function liveFaults() {
  const tab = (f) => { const t = cloneJson(Model.TABLES); f(t); return t; };
  const halfUp = (z, s) => { const q = Math.floor(z / P2(s)); return z - q * P2(s) >= P2(s - 1) ? q + 1 : q; };
  const byMode = (m) => VSETS.filter((n) => MAN[n].mode === m);
  const negIm = (r) => { r.im = r.im.map(([sh, g]) => [sh, -g]); };
  return [
    { layer: 'constant', name: 'COR.2 uses the Gaussian integer 50 + j20 instead of 50 + j21', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') c.rot[2].b = 20; } } },
    { layer: 'constant', name: 'x″4 and x″7 scaled by 0.1010₂ instead of 0.1011₂', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') c.ss2 = [[1, 1], [3, 1]]; } } },
    { layer: 'constant', name: 'RSD-1 without the negation of X7', exercised: byMode('paper'),
      opts: { over: (c, m) => { if (m === 'paper') negIm(c.rot[1]); } } },
    { layer: 'constant', name: 'fine constants: COR.3 scale-down without its last term', exercised: byMode('fine'),
      opts: { over: (c, m) => { if (m === 'fine') { c.rot[3].re.pop(); c.rot[3].im.pop(); } } } },
    { layer: 'constant', name: '16-point O3 without the negation of its imaginary part', exercised: ofKinds(...LONGK),
      opts: { over: (c) => negIm(c.rot16[3]) } },
    { layer: 'table unit', name: 'table unit A: the first direction bit of entry 1 inverted', exercised: ofKinds('dct32', 'dct64', 'dct128'),
      opts: { plan: (q) => { const e = q.unit_a.entries[1]; e[3] = (e[3][0] === '+' ? '-' : '+') + e[3].slice(1); } } },
    { layer: 'table unit', name: 'table unit P: two output positions exchanged', exercised: ofKinds('dct32', 'dct64', 'dct128'),
      opts: { plan: (q) => { [q.post_l[0], q.post_l[1]] = [q.post_l[1], q.post_l[0]]; } } },
    { layer: 'twiddle', name: 'W8 twiddle e^(j3π/4) applied as e^(jπ/4)', exercised: ofKinds('dct64', 'dct128'),
      opts: { plan: (q) => { for (const st of q.stages) if (st.twiddle === 'p4') st.table = st.table.map((k) => (k === 'jw8' ? 'w8' : k)); } } },
    { layer: 'rounding', name: 'FFT butterflies truncate instead of von Neumann rounding', exercised: ofKinds('dct32', 'dct64', 'dct128'),
      opts: { fftTrunc: true } },
    { layer: 'rounding', name: 'micro-rotations truncate the shifted word (no carry-in)', exercised: ofKinds('dct32', 'dct64', 'dct128'),
      opts: { microTrunc: true } },
    { layer: 'rounding', name: 'safe scaling ÷2 truncates instead of OR-ing the dropped bit into the LSB', slot: 'vn', alt: (z) => Math.floor(z / 2) },
    { layer: 'rounding', name: '√2/2 products rounded half to even instead of half to odd', slot: 'rho', alt: Model.rne },
    { layer: 'rounding', name: 'rotation outputs rounded half up instead of half to even', slot: 'rne', alt: halfUp },
    { layer: 'schedule', name: 'stage 1 sends x′7 in the slot of x′0 (register R1 instead of R2)', exercised: STREAM,
      opts: { tables: tab((t) => { t.s1Out[0] = 'R1'; }) } },
    { layer: 'schedule', name: 'stage 3 sends x‴7 before x‴4', exercised: STREAM,
      opts: { tables: tab((t) => { [t.s3Out[0], t.s3Out[1]] = [t.s3Out[1], t.s3Out[0]]; }) } },
    { layer: 'schedule', name: 'stage 4 starts COR.1 with delay tap 1 instead of tap 4', exercised: STREAM,
      opts: { tables: tab((t) => { t.s4Start[5] = [1, 0]; }) } },
    { layer: 'schedule', name: 'stage 4 takes X7 from delay tap 9 instead of tap 7', exercised: STREAM,
      opts: { tables: tab((t) => { t.s4Out[7] = 'DL8'; }) } },
    { layer: 'schedule', name: 'clock enable tied high: the pipeline runs on through input pauses',
      exercised: STREAM.filter((n) => Model.pauses(VEC.sets[n].stim) > 0), opts: { ignoreEnable: true } },
  ];
}
/* where a rounding rule matters: count the operations at which the faulty rule gives another value */
function differing(f) {
  const base = Model[f.slot], counts = {};
  for (const n of VSETS) {
    let k = 0;
    const spy = (...a) => { const x = base(...a); if (f.alt(...a) !== x) k += 1; return x; };
    Model.replay(MAN[n], VEC.sets[n], { round: { [f.slot]: spy } });
    counts[n] = k;
  }
  return counts;
}
function checkConstants() {
  const rows = [];
  for (const m of MODES) {
    for (const r of Model.analyse(m)) {
      const e = EV.constants[m].rotations.find((x) => x.k === r.k);
      rows.push({ mode: m, k: r.k, js: r, ok: close(r.angleErr, e.angle_err_rad) && close(r.gainErr, e.gain_err) });
    }
  }
  const fig = EV.constants.fig6_note.map((f) => {
    const r = Model.CONST.paper.rot[f.k];
    const U = f.rsu_fig6.reduce((a, s) => a + P2(-s), 0), D = f.rsd_fig6.reduce((a, s) => a + P2(s), 0);
    const prod = U * Math.hypot(r.a, r.b) * D, s = Math.round(Math.log2(prod / Model.GAIN[f.k]));
    const rel = prod / P2(s) / Model.GAIN[f.k] - 1;
    return { k: f.k, rel, s, ok: D === f.D_fig6 && s === f.best_shift && close(rel, f.relative_error) };
  });
  const tables = EV.plans.map((p) => {
    const rows2 = Model.tableCheck(p).map((r) => {
      const e = EV.table_units.find((u) => u.unit === r.unit && u.mode === p.mode && u.dct4 === p.N);
      return { ...r, mode: p.mode, N: p.N, rec: e, ok: r.ok && !!e && close(r.worst, Math.abs(e.max_angle_err)) && close(r.gainErr, e.gain_err) };
    });
    return { mode: p.mode, N: p.N, rows: rows2 };
  });
  const tabOk = tables.every((t) => t.rows.every((r) => r.ok));
  return { rows, fig, tables, ok: rows.every((r) => r.ok) && fig.every((f) => f.ok) && tabOk };
}
async function runLive(onProgress) {
  const t0 = performance.now();
  onProgress('hashing and replaying the vector sets');
  await tick();
  const sets = {};
  for (const n of VSETS) {
    const f = VEC.sets[n], dig = {};
    let match = 0, nf = 0;
    for (const [k, suf] of Object.entries(SUFFIX)) {
      if (f[k] === undefined) continue;
      nf += 1;
      dig[suf] = Sha256.hex(f[k]);
      if (dig[suf] === EV.vectors.sets[n].files[suf].sha256) match += 1;
    }
    sets[n] = { replay: Model.replay(MAN[n], f), digests: dig, match, nfiles: nf };
    sets[n].ok = sets[n].replay.ok && match === nf;
  }
  LIVE.sets = sets;
  LIVE.manifest = { got: Sha256.hex(VEC['manifest.json']), want: EV.vectors.manifest.sha256 };
  onProgress('injecting faults');
  await tick();
  LIVE.faults = liveFaults().map((f) => {
    let counts = null, exercised = f.exercised;
    if (f.slot) { counts = differing(f); exercised = VSETS.filter((n) => counts[n] > 0); }
    const opts = f.slot ? { round: { [f.slot]: f.alt } } : f.opts;
    const failing = VSETS.filter((n) => {
      try { return !Model.replay(MAN[n], VEC.sets[n], opts).ok; } catch (e) { return true; }
    });
    return { layer: f.layer, name: f.name, failing, exercised, counts, caught: failing.length > 0,
             inside: failing.every((n) => exercised.includes(n)), exact: sameSet(failing, exercised) };
  });
  onProgress('recomputing the rotation constants');
  await tick();
  LIVE.consts = checkConstants();
  LIVE.ms = performance.now() - t0;
  LIVE.setsOk = VSETS.every((n) => LIVE.sets[n].ok) && LIVE.manifest.got === LIVE.manifest.want;
  LIVE.faultsOk = LIVE.faults.every((f) => f.caught && f.inside);
  LIVE.pass = LIVE.setsOk && LIVE.faultsOk && LIVE.consts.ok;
  document.body.dataset.live = LIVE.pass ? 'pass' : 'fail';
  return LIVE;
}

/* ================================================================================= sections */
const A1 = EV.accuracy_1d, PH = EV.photos, LAD = EV.ladder, CMP = EV.compression, IMP = EV.implementation, OV = EV.overflow;
const WS = [8, 9, 10, 11, 12, 13, 14, 15, 16];
const WSI = [8, 10, 12, 14, 16];
const code = (t) => h('code', { text: t });
const countBasis = (b) => EV.claims.filter((c) => c.basis === b).length;
const LIVE_OF = { E1: 'vectors', E4: 'constants', E7: 'faults' };
const WP = [...new Set(EV.photos.rows.map((r) => r.w))].sort((a, b) => a - b);
const FROWS = EV.fpga.rows;
const proj = (t) => h('span', { class: 'proj', text: t });
const projR = (v, lo, hi, d) => h('span', { class: 'proj nowrap' }, fx(v, d), h('span', { class: 'rng', text: ` [${fx(lo, d)}–${fx(hi, d)}]` }));
const sqnr = (n, m, w) => A1.rows.find((r) => r.n === n && r.mode === m && r.w === w).sqnr;
const nice = (name) => name.replace(/_/g, ' ');
const primes = (t) => String(t).replace(/'''/g, '‴').replace(/''/g, '″').replace(/'/g, '′');
const mn = (t) => String(t).replace(/-/g, '−');
const fxm = (x, d) => mn(fx(x, d));
const scim = (x) => mn(sci(x));
const pctm = (x, d) => mn(pct(x, d));
const dif = (x, d) => (Math.abs(x) < 0.5 * Math.pow(10, -d) ? fx(0, d) : sign(x, d));
const PAPER_F8 = EV.paper.table3.Proposed[5], PAPER_F16 = EV.paper.table4.Proposed[5];

function seg(label, options, cur, onChange) {
  const btns = options.map(([v, t]) => h('button', { class: 'btn', type: 'button', 'aria-pressed': String(v === cur) }, t));
  btns.forEach((b, i) => b.addEventListener('click', () => {
    btns.forEach((x, j) => x.setAttribute('aria-pressed', String(j === i)));
    onChange(options[i][0]);
  }));
  return h('span', { class: 'row', style: 'gap:8px' }, h('span', { text: label }), h('span', { class: 'seg', role: 'group', 'aria-label': label }, btns));
}
function hoverable(el, head, rows) {
  el.addEventListener('pointermove', (ev) => tipShow(ev.clientX, ev.clientY, head, rows));
  el.addEventListener('pointerleave', tipHide);
  el.addEventListener('focus', () => tipAtEl(el, head, rows));
  el.addEventListener('blur', tipHide);
  return el;
}
function heatCell(t, text, head, rows) {
  const td = h('td', { class: `cell ${t > 0.55 ? 'hi' : 'lo'}`, text, tabindex: 0,
    style: `background: color-mix(in oklab, var(--seq-hi) ${(Math.max(0, Math.min(1, t)) * 100).toFixed(0)}%, var(--seq-lo))` });
  return hoverable(td, head, rows);
}

/* ---- hero -------------------------------------------------------------------------------- */
function renderHero() {
  const C = EV.meta.citation;
  $('cite').append(`Extends: ${C.authors}. ${C.title}. ${C.journal} ${C.volume}, ${C.article} (${C.year}). `,
    h('a', { href: `https://doi.org/${C.doi}`, rel: 'noopener' }, `doi:${C.doi}`), ' · base repository ',
    h('a', { href: EV.meta.base_repository, rel: 'noopener' }, EV.meta.base_repository.replace('https://github.com/', '')));
  const words = VSETS.reduce((s, n) => s + WORDS(n), 0);
  const num = h('div', { class: 'hero-num', text: '…' });
  const entries = EV.plans.reduce((a, p) => a + p.unit_a.entries.length + p.unit_p.entries.length
    + p.stages.reduce((b, st) => b + (st.unit ? st.unit.entries.length : 0), 0), 0);
  const tiles = [
    ['vec', 'golden vector sets reproduced in this browser'], ['flt', 'injected faults caught by the vectors'],
    ['tab', 'table-unit entries recomputed here against their target angles'], ['proj', '128-point processor at WL = 8: projected LUTs and mW, not measured'],
  ].map(([id, label]) => h('div', { class: 'stat' }, h('b', { id: `stat-${id}`, text: '…' }), h('span', { text: label })));
  $('hero').append(
    h('div', {}, num, h('div', { class: 'hero-cap', text: `of ${int(words)} output words of the 8- to 128-point processors reproduced bit for bit by a model written for this page` })),
    ...tiles);
  const p128 = FROWS.find((r) => r.M === 128 && r.mode === 'paper' && r.w === 8);
  $('stat-proj').textContent = `${int(Math.round(p128.lut))} · ${fx(p128.mw, 0)}`;
  $('stat-proj').classList.add('proj');
  const nb = countBasis('built'), nl = countBasis('local'), nc = countBasis('ci') + countBasis('pending'), np = countBasis('paper'), nq = countBasis('projected');
  $('hero-lede').textContent = `The paper's 16-point processor extended by recursive halving to 32, 64 and 128 points: stage 1 folds the input, the M/2-point processor takes the halved sums, a DCT-IV unit of M/2 points the differences. ${EV.claims.length} claims, each with its evidence and the command that reproduces it: ${nb} computed in this build, ${nl} checked on the build machine (RTL and netlist simulation, C simulation), ${nc} checked by CI jobs, ${np} quoted from the paper, ${nq} projected from the paper's measurements and this repository's counts (marked red; not measured).`;
  return () => {
    const okWords = VSETS.filter((n) => LIVE.sets[n].ok).reduce((a, n) => a + WORDS(n), 0);
    num.textContent = int(okWords);
    $('stat-vec').textContent = `${VSETS.filter((n) => LIVE.sets[n].ok).length} / ${VSETS.length}`;
    $('stat-flt').textContent = `${LIVE.faults.filter((f) => f.caught).length} / ${LIVE.faults.length}`;
    const tabs = LIVE.consts.tables.flatMap((t) => t.rows);
    $('stat-tab').textContent = `${int(entries)}${tabs.every((r) => r.ok) ? '' : ' (FAIL)'}`;
  };
}

/* ---- claims ------------------------------------------------------------------------------ */
function renderClaims() {
  const host = $('claims-card');
  const liveChips = [];
  const tbody = h('tbody');
  let cur = 'all';
  const matches = (c) => cur === 'all' || c.basis === cur || (cur === 'live' && LIVE_OF[c.id]);
  const fill = () => {
    tbody.replaceChildren();
    liveChips.length = 0;
    for (const c of EV.claims.filter(matches)) {
      const pend = c.basis === 'pending' || c.basis === 'projected';
      const chips = [BASIS[c.basis] ? chip(c.basis) : status('fail', c.basis)];
      if (LIVE_OF[c.id]) { const lc = chip('live'); liveChips.push([lc, LIVE_OF[c.id]]); chips.push(lc); }
      tbody.append(h('tr', {},
        h('td', { class: 'nowrap', text: c.id }),
        h('td', { class: `claim${pend ? ' pending-ink' : ''}`, text: c.claim }),
        h('td', {}, h('div', { class: 'row' }, chips)),
        h('td', { class: 'small', 'data-label': 'Evidence', text: c.evidence }),
        h('td', { class: 'cmd small', 'data-label': 'Run' }, code(c.reproduce))));
    }
    paintLive();
  };
  const keys = ['all', 'built', 'live', 'local', 'ci', 'paper', 'projected', 'measured', 'pending'].filter((k) => k === 'all' || k === 'live' || countBasis(k) > 0);
  const buttons = keys.map((k) => {
    const n = k === 'all' ? EV.claims.length : k === 'live' ? EV.claims.filter((c) => LIVE_OF[c.id]).length : countBasis(k);
    return h('button', { class: 'btn', type: 'button', 'aria-pressed': String(k === 'all') }, `${k === 'all' ? 'All' : BASIS[k][1]} (${n})`);
  });
  buttons.forEach((b, i) => b.addEventListener('click', () => {
    cur = keys[i];
    buttons.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    fill();
  }));
  host.append(h('div', { class: 'row' }, buttons),
    h('div', { class: 'tw' }, h('table', { class: 'fixed' },
      h('colgroup', {}, ['46px', '40%', '150px', '22%', 'auto'].map((w) => h('col', { style: `width:${w}` }))),
      h('thead', {}, h('tr', {}, ['ID', 'Claim', 'Basis', 'Evidence', 'Reproduce'].map((t) => h('th', { text: t })))), tbody)));
  function paintLive() {
    for (const [el, kind] of liveChips) {
      const res = LIVE.pass === null ? null : kind === 'vectors' ? LIVE.setsOk : kind === 'faults' ? LIVE.faultsOk : LIVE.consts.ok;
      el.replaceChildren(icon(res === false ? 'cross' : 'live', res !== false), res === null ? 'live: running' : res ? 'live: pass' : 'live: FAIL');
      el.className = `chip live${res === false ? ' pending' : ''}`;
    }
  }
  fill();
  return paintLive;
}

/* ---- verification panel ------------------------------------------------------------------- */
function renderVerify() {
  const host = $('verify-body');
  const prog = h('span', { class: 'sub' });
  const btn = h('button', { class: 'btn', type: 'button' }, 'Run again');
  const vec = h('div'), flt = h('div'), py = h('div');
  const head = (t, s) => h('header', {}, h('div', {}, h('h3', { text: t }), h('div', { class: 'sub', text: s })));
  host.append(
    h('div', { class: 'row', style: 'margin-bottom:12px' }, btn, prog),
    h('div', { class: 'card' }, head('Golden vector sets',
      'The files the RTL, HLS and MATLAB test benches read. Their SHA-256 is computed here and compared with the digest recorded at build time; then the page model replays every set: the 8-point and 8 × 8 sets clock by clock (input pauses included); the 16- to 128-point sets frame by frame, from in.txt and from the enabled words of stim.hex, with the first output after exactly the latency in enabled clocks. Their cycle-exact schedule is checked by the RTL simulation and the Python cycle model (claims E1, E9).'), vec),
    h('div', { class: 'card' }, head('Can the vectors fail? Deliberate faults in the page model',
      'Each fault changes one constant, rounding rule, schedule entry or table-unit entry. The vectors must notice it, and only sets in which the fault changes a value may fail.'), flt),
    h('div', { class: 'card' }, head('The same test in Python, and second routes',
      'Recorded when the page was built: faults injected into the Python bit-accurate and cycle-accurate models, and checks that reach the same numbers another way.'), py));
  const fill = () => {
    vec.replaceChildren(tableEl({
      head: ['Set', 'Transform', 'Constants', 'W', 'Frames', 'Words', 'Pauses', 'SHA-256', 'Replay'], num: [3, 4, 5, 6],
      rows: VSETS.map((n) => {
        const s = LIVE.sets[n], e = MAN[n], r = s.replay;
        const where = `${int(r.words)} words, first at clock ${r.first} (expected ${r.expectedFirst})`;
        return [code(n), KIND[e.kind], MODE_NAME[e.mode], e.w, int(e.frames), int(WORDS(n)),
                VEC.sets[n].stim === undefined ? '–' : int(Model.pauses(VEC.sets[n].stim)),
                status(s.match === s.nfiles ? 'pass' : 'fail', `${s.match}/${s.nfiles} files`),
                status(r.ok ? 'pass' : 'fail', r.ok ? where : `${int(r.mismatches)} mismatches; ${where}`)];
      }),
    }), h('p', { class: 'note' }, status(LIVE.manifest.got === LIVE.manifest.want ? 'pass' : 'fail',
      `vectors/manifest.json: SHA-256 ${LIVE.manifest.got.slice(0, 16)}… ${LIVE.manifest.got === LIVE.manifest.want ? 'matches' : 'differs from'} the build record.`)));
    const exactAll = LIVE.faults.every((f) => f.exact);
    flt.replaceChildren(tableEl({
      head: ['Layer', 'Fault', 'Sets where it changes a value', 'Sets that fail', 'Verdict'],
      rows: LIVE.faults.map((f) => [f.layer, f.name,
        h('span', { class: 'small', text: f.counts ? f.exercised.map((n) => `${n} (${int(f.counts[n])})`).join(', ') || 'none' : `${f.exercised.length}: ${f.exercised.join(', ')}` }),
        h('span', { class: 'small', text: `${f.failing.length} of ${VSETS.length}` }),
        status(f.caught && f.inside ? 'caught' : 'fail', !f.caught ? 'not noticed' : !f.inside ? 'fails a set it does not touch' : f.exact ? 'caught by exactly those sets' : 'caught')]),
    }), h('p', { class: 'note' },
      'For a rounding fault the third column counts the operations at which the faulty rule gives another value than the correct one: a set in which no such operation occurs cannot fail. At W ≥ 11 the inputs carry enough zero fraction bits that the ÷2 of stages 2 and 3 is exact in the 8-point sets; the 2-D sets exercise it through the column pass. ',
      exactAll ? 'Every fault is noticed by exactly the sets in which it changes a value.' : 'A fault that changes a value in a set can still leave that set\'s outputs unchanged, when a later rounding absorbs the difference; such sets are listed but do not fail.'));
    const C = EV.controls;
    py.replaceChildren(
      tableEl({ head: ['Layer', 'Fault in the Python models', 'Sets that fail', 'Verdict'],
        rows: C.map((c) => [c.layer, c.fault, h('span', { class: 'small', text: `${c.failing.length}: ${c.failing.join(', ')}` }), status(c.detected ? 'caught' : 'fail', c.detected ? 'caught' : 'missed')]) }),
      h('div', { style: 'margin-top:12px' }, EV.cross_checks.map((c) => h('div', {}, status(c.ok ? 'pass' : 'fail', c.check), h('span', { class: 'muted small', text: `  ${c.detail}` })))));
    prog.textContent = `${LIVE.pass ? 'all checks pass' : 'a check failed'} · ${LIVE.ms.toFixed(0)} ms`;
  };
  return { fill, prog, btn };
}

/* ---- accuracy ---------------------------------------------------------------------------- */
function pooledPsnr(n, m, w) {
  const rs = PH.rows.filter((r) => r.n === n && r.mode === m && r.w === w);
  if (!rs.length) return null;
  const mse = rs.reduce((a, r) => a + (r.exact ? 0 : (255 * 255) / Math.pow(10, r.psnr / 10)), 0) / rs.length;
  return mse === 0 ? Infinity : 10 * Math.log10((255 * 255) / mse);
}
const pp = (v) => (v === null ? '–' : v === Infinity ? 'exact' : fx(v, 1));

function renderAccuracy() {
  const host = $('accuracy-body');
  const lim = EV.ss2_limit;
  const sq = (m) => card({
    title: `1-D SQNR against word length W, ${MODE_NAME[m]}`,
    sub: `uniform random 8-bit frames (${SIZES.map((n) => `${n} points: ${int(A1.frames[n])}`).join(', ')}); reference: the double-precision DCT scaled like the processor's output`,
    legend: SIZES.map((n) => legendKey(SIZE_CLS[n], `${n} points`)),
    fig: figure(lineChart({
      xs: WS, xTitle: 'W', yTitle: 'SQNR (dB)', y: m === 'paper' ? { min: 15, max: 40, fmt: String } : { min: 15, max: 90, fmt: String }, height: 300, rightPad: 48,
      series: SIZES.map((n) => ({ name: `${n} points`, cls: `c${SIZE_CLS[n]}`, values: WS.map((w) => sqnr(n, m, w)), label: String(n) })),
      valFmt: (v) => `${fx(v, 2)} dB`,
    })),
    table: { head: ['W', ...SIZES.map((n) => `${n} points`)], num: [0, 1, 2, 3, 4, 5], rows: [...WS, 24].map((w) => [w, ...SIZES.map((n) => fx(sqnr(n, m, w), 2))]) },
  });
  const meanOf = (n, m, w, key) => {
    const rs = PH.rows.filter((r) => r.n === n && r.mode === m && r.w === w);
    return { v: rs.reduce((a, r) => a + r[key], 0) / rs.length };
  };
  const ss = (n) => {
    const tab = n === 8 ? 'table6' : 'table7';
    return card({
      title: `${n} × ${n} blocks: mean SSIM of the reconstructed photographs`,
      sub: `this repository: ${PH.images.length} photographs; the paper: Table ${n === 8 ? 6 : 7}, BSD-100 (quoted)`,
      legend: [legendKey(MODE_CLS.paper, `this repository, ${MODE_NAME.paper}`), legendKey('g', `paper, Table ${n === 8 ? 6 : 7} (quoted)`, '', true)],
      fig: figure(lineChart({
        xs: WSI, xTitle: 'W', yTitle: 'SSIM', y: { min: 0.5, max: 1, fmt: (v) => fx(v, 1) }, height: 280, rightPad: 16,
        series: [{ name: `this repository, ${MODE_NAME.paper}`, cls: `c${MODE_CLS.paper}`, values: WSI.map((w) => meanOf(n, 'paper', w, 'ssim').v), label: false },
                 { name: `Table ${n === 8 ? 6 : 7} (paper)`, cls: 'cg', dash: true, values: EV.paper[tab].Proposed, label: false }],
        valFmt: (v) => fx(v, 4),
      })),
      table: { head: ['W', ...MODES.map((m) => MODE_NAME[m]), `Table ${n === 8 ? 6 : 7} (paper, BSD-100)`], num: [0, 1, 2, 3],
               rows: WSI.map((w, i) => [w, ...MODES.map((m) => fx(meanOf(n, m, w, 'ssim').v, 4)), fx(EV.paper[tab].Proposed[i], 3)]) },
    });
  };
  const lim24 = SIZES.map((n) => [n, ...MODES.map((m) => fx(sqnr(n, m, 24), 2))]);
  host.append(h('div', { class: 'grid2' }, sq('paper'), sq('fine')),
    card({ title: 'PSNR of the reconstructed photographs (dB)', sub: `PSNR of the mean squared error over the ${PH.images.length} photographs ("exact": every pixel of every photograph reconstructed); reconstruction: double-precision inverse DCT of the processor's coefficients, rounded to 8 bits`, fig: null,
      extra: tableEl({ head: ['W', ...MODES.flatMap((m) => SIZES.map((n) => `${n} × ${n}, ${m === 'paper' ? "paper's" : 'fine'}`))], num: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        rows: WP.map((w) => [w, ...MODES.flatMap((m) => SIZES.map((n) => pp(pooledPsnr(n, m, w))))]) }, 'compact'),
      note: `Each doubling of the block side divides the 2-D coefficients by 2 more (the 1-D gain is 1/√(M/4), once per pass) and adds one more fold to the path, so the larger blocks need about one more bit of W for the same error: with the fine constants the 8 × 8 result at W = 12 is reached at W = 12, 13, 14, 15, 16 for 8 × 8 … 128 × 128. The paper's constants stop each size at its own ceiling, whatever W (last rows).` }),
    h('div', { class: 'grid2' }, ss(8), ss(16)),
    card({ title: 'SQNR at W = 24: the limit set by the constants (dB)', fig: null, extra: tableEl({ head: ['Points', ...MODES.map((m) => MODE_NAME[m])], num: [0, 1, 2], rows: lim24 }),
      note: `With the paper's constants the 8-point SQNR stops at ${fx(sqnr(8, 'paper', 24), 1)} dB: the stage-3 scaling by 0.1011₂ = 0.6875 instead of √2/2 (−2.8 %) sets that level (${fx(lim['0.1011_2'], 1)} dB in floating point; ${fx(lim.exact, 1)} dB with √2/2 exact). The 16- to 128-point processors reuse that constant in stage A and in the W8 twiddles, and their table units with eight micro-rotations add angle errors up to 7.6e-3 rad, so they stop near 31–33 dB; the fine constants (16 micro-rotations, angle errors below 3.1e-5 rad) leave the word length as the only limit.` }));
}

/* ---- photographs and sizes --------------------------------------------------------------- */
function renderPhotos() {
  const host = $('photos-body');
  const st = { n: 8, mode: 'paper', metric: 'psnr' };
  const box = h('div');
  const paint = () => {
    const rows = PH.rows.filter((r) => r.n === st.n && r.mode === st.mode);
    const val = (r) => (st.metric === 'psnr' ? (r.exact ? null : r.psnr) : r.ssim);
    const vals = rows.map(val).filter((v) => v !== null);
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const head = h('tr', {}, h('th', { text: 'Photograph' }), h('th', { text: 'Size' }), WP.map((w) => h('th', { text: `W = ${w}` })));
    const body = PH.images.map((im) => h('tr', {}, h('th', { text: nice(im.name) }), h('td', { class: 'small nowrap', text: `${im.shape[1]} × ${im.shape[0]}` }),
      WP.map((w) => {
        const r = rows.find((q) => q.image === im.name && q.w === w), v = val(r);
        const t = v === null ? 1 : hi > lo ? (v - lo) / (hi - lo) : 1;
        const text = v === null ? 'exact' : st.metric === 'psnr' ? fx(v, 1) : fx(v, 4);
        return heatCell(t, text, `${nice(im.name)}, ${st.n} × ${st.n}, ${MODE_NAME[st.mode]}, W = ${w}`, [
          { name: 'PSNR', value: r.exact ? '∞ (exact reconstruction)' : `${fx(r.psnr, 2)} dB` }, { name: 'SSIM', value: fx(r.ssim, 5) },
          { name: 'coefficient error (RMS, pixel units)', value: fx(r.coef_err_rms, 4) }]);
      })));
    box.replaceChildren(h('div', { class: 'tw' }, h('table', { class: 'heat' }, h('thead', {}, head), h('tbody', {}, body))));
  };
  const ctl = h('div', { class: 'ctl' },
    seg('Blocks', SIZES.map((n) => [n, `${n} × ${n}`]), st.n, (v) => { st.n = v; paint(); }),
    seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paint(); }),
    seg('Measure', [['psnr', 'PSNR (dB)'], ['ssim', 'SSIM']], st.metric, (v) => { st.metric = v; paint(); }));
  paint();
  host.append(card({ title: 'Photographs at their own sizes', sub: `${PH.images.length} photographs from ${Math.min(...PH.images.map((i) => i.shape[0] * i.shape[1])).toLocaleString('en-US')} to ${Math.max(...PH.images.map((i) => i.shape[0] * i.shape[1])).toLocaleString('en-US')} pixels, through the 2-D processors (rows, transpose, columns) with blocks of 8 × 8 to 128 × 128; luma of the colour images; edges repeated up to a multiple of the block`,
    fig: null, extra: h('div', {}, ctl, box),
    note: 'Colour runs from the lowest to the highest value shown. "exact" marks a reconstruction equal to the original in every pixel (PSNR infinite). All are scikit-image sample images.' }));

  /* resolution ladder */
  const RS = ['QCIF', 'CIF', 'VGA', '720p', '1080p'];
  const SRC = [...new Set(LAD.rows.map((r) => r.source))];
  const lst = { n: 8, w: 12, metric: 'psnr' };
  const ladRow = (src, size, n, w) => LAD.rows.find((r) => r.source === src && r.size === size && r.n === n && r.w === w);
  const lfig = figure(lineChart({
    xs: [0, 1, 2, 3, 4], xFmt: (i) => RS[i], xTitle: '', height: 290, rightPad: 16,
    get yTitle() { return lst.metric === 'psnr' ? 'PSNR (dB)' : 'SSIM'; },
    get y() {
      const v = SRC.flatMap((s) => RS.map((z) => { const r = ladRow(s, z, lst.n, lst.w); return lst.metric === 'psnr' ? r.psnr : r.ssim; })).filter((x) => x !== null);
      if (lst.metric === 'psnr') return { min: Math.floor((Math.min(...v) - 1) / 5) * 5, max: Math.ceil((Math.max(...v) + 1) / 5) * 5, fmt: String };
      return { min: Math.max(0, Math.floor((Math.min(...v) - 0.02) * 20) / 20), max: 1, fmt: (x) => fx(x, 2) };
    },
    get series() {
      return SRC.map((s, i) => ({ name: nice(s), cls: `c${i + 1}`, label: false,
        values: RS.map((z) => { const r = ladRow(s, z, lst.n, lst.w); return lst.metric === 'psnr' ? r.psnr : r.ssim; }) }));
    },
    valFmt: (v) => (lst.metric === 'psnr' ? `${fx(v, 2)} dB` : fx(v, 4)),
  }));
  const rerender = () => lfig.render();
  const lctl = h('div', { class: 'ctl' },
    seg('Blocks', SIZES.map((n) => [n, `${n} × ${n}`]), lst.n, (v) => { lst.n = v; rerender(); }),
    seg('W', [8, 12, 16].map((w) => [w, String(w)]), lst.w, (v) => { lst.w = v; rerender(); }),
    seg('Measure', [['psnr', 'PSNR (dB)'], ['ssim', 'SSIM']], lst.metric, (v) => { lst.metric = v; rerender(); }));
  host.append(card({ title: 'Resolution ladder: the same scenes from QCIF to 1080p (paper\'s constants)', sub: `${SRC.map(nice).join(', ')}: centre crop to the aspect ratio, then Lanczos resampling to each size`,
    fig: lfig, legend: SRC.map((s, i) => legendKey(String(i + 1), nice(s))), extra: h('div', {}, lctl,
      h('details', {}, h('summary', { text: 'All ladder results' }), tableEl({ head: ['Scene', 'Size', 'Blocks', 'W', 'PSNR (dB)', 'SSIM'], num: [3, 4, 5],
        rows: LAD.rows.map((r) => [nice(r.source), r.size, `${r.n} × ${r.n}`, r.w, r.exact ? 'exact' : fx(r.psnr, 2), fx(r.ssim, 4)]) }))),
    note: 'Larger blocks of a larger frame hold smoother content, so their AC coefficients are small and the error of the constants, which grows with them, falls: PSNR rises from QCIF to 1080p for every block size at W = 16. At W = 8 and W = 12 the rounding of the larger blocks dominates.' }));
  /* frame timing at the clocks */
  const clk = (n) => (n === 8 ? [LAD.paper_clock_mhz['8-point (Table 3)'], false] : n === 16 ? [LAD.paper_clock_mhz['16-point (Table 4)'], false] : [LAD.projected_clock_mhz[String(n)], true]);
  const trows = RS.map((z) => {
    const cells = [z, h('span', { class: 'nowrap', text: `${ladRow(SRC[0], z, 8, 12).shape[1]} × ${ladRow(SRC[0], z, 8, 12).shape[0]}` })];
    for (const n of SIZES) {
      const r = ladRow(SRC[0], z, n, 12), [f, isProj] = clk(n), fps = (f * 1e6) / r.clocks_per_frame;
      cells.push(isProj ? proj(fx(fps, 1)) : fx(fps, 1));
    }
    return cells;
  });
  host.append(card({ title: '2-D frame rate at one pixel per clock (frames/s)', sub: 'clock counts of every padded frame from the cycle models; 8 × 8 at the paper\'s 8-point clock, 16 × 16 at its 16-point clock (Tables 3 and 4, quoted), 32 × 32 … 128 × 128 at the projected clocks (red: projected, not measured)',
    fig: null, extra: tableEl({ head: ['Size', 'Pixels', ...SIZES.map((n) => `${n} × ${n}`)], num: [2, 3, 4, 5, 6], rows: trows }),
    note: `Clocks used: ${SIZES.map((n) => { const [f, isProj] = clk(n); return `${n}: ${fx(f, 1)} MHz${isProj ? ' (projected)' : ''}`; }).join(', ')}.` }));

  /* zonal compression */
  const cr = CMP.rows, RAT = ['64:1', '16:1', '4:1'];
  const crow = [];
  for (const im of [...new Set(cr.map((r) => r.image))]) {
    for (const n of SIZES) {
      const rs = RAT.map((k) => cr.find((r) => r.image === im && r.n === n && r.ratio === k));
      crow.push([nice(im), `${n} × ${n}`, ...rs.map((r) => fx(r.psnr_float, 2)),
        ...rs.map((r) => h('span', {}, fx(r.psnr_w12, 2), h('span', { class: 'muted small', text: ` (${dif(r.psnr_w12 - r.psnr_float, 2)})` }))),
        ...rs.map((r) => h('span', {}, fx(r.psnr_w16, 2), h('span', { class: 'muted small', text: ` (${dif(r.psnr_w16 - r.psnr_float, 2)})` })))]);
    }
  }
  host.append(card({ title: 'Zonal compression from the processor\'s coefficients (paper\'s constants)', sub: 'the lowest-frequency coefficients of each block in zig-zag order are kept (1/64, 1/16 or 1/4 of them), the rest set to zero; PSNR in dB',
    fig: null, extra: h('details', {}, h('summary', { text: `${crow.length} rows: four photographs, five block sizes` }),
      tableEl({ head: ['Photograph', 'Blocks', ...RAT.map((k) => `double, ${k}`), ...RAT.map((k) => `W = 12, ${k}`), ...RAT.map((k) => `W = 16, ${k}`)], num: [2, 3, 4, 5, 6, 7, 8, 9, 10], rows: crow }, 'compact')),
    note: 'In brackets: processor minus double precision. With 8 × 8 blocks W = 12 is enough at every ratio; the larger blocks lose more at 4:1, where the kept coefficients reach the processor\'s rounding level, and need W = 16.' }));
}

/* ---- pipeline ---------------------------------------------------------------------------- */
function timingDiagram() {
  const S = IMP.stages, T = Model.TABLES, NF = 4, LAT = IMP.latency;
  const t4 = S[3].starts, ncol = LAT + NF * 8 + 1;
  const rows = [{ name: 'input x(n)', cells: [] }];
  for (let t = 0; t < NF * 8; t++) rows[0].cells.push({ t, f: Math.floor(t / 8), lab: String(t % 8), what: `x${t % 8}` });
  const prime = ['′', '″', '‴'];
  S.forEach((s, i) => {
    const T0 = s.starts + s.latency, order = s.output_order.split(' ');
    const row = { name: i < 3 ? `stage ${s.stage} → ${s.stage + 1}` : 'output X(k)', cells: [] };
    for (let t = T0; t < T0 + NF * 8; t++) {
      const idx = (t - T0) % 8, digit = order[idx].replace(/[^0-9]/g, '');
      row.cells.push({ t, f: Math.floor((t - T0) / 8), lab: digit, what: i < 3 ? `x${prime[i]}${digit}` : `X${digit}` });
    }
    if (i === 3) {
      const unit = [['RSU → PA', 1], ['Gaussian rotation → PB', 2], ['RSD → PC', 3]].map(([name, d]) => {
        const r = { name, cells: [], rot: true };
        for (let t = t4; t < t4 + NF * 8; t++) {
          const j = (t - t4) % 8;
          if (T.s4Start[j]) r.cells.push({ t: t + d, f: Math.floor((t - t4) / 8), lab: `C${T.s4Start[j][0]}`, what: `COR.${T.s4Start[j][0]}` });
        }
        return r;
      });
      rows.push(...unit);
    }
    rows.push(row);
  });
  return (W) => {
    const L = W >= 700 ? 150 : 112, cw = Math.max(14, Math.floor((W - L - 8) / ncol)), ch = 22, top = 26;
    const H = top + rows.length * ch + 46, Wd = L + ncol * cw + 8;
    const svg = sv('svg', { width: Wd, height: H, viewBox: `0 0 ${Wd} ${H}`, role: 'img',
      'aria-label': `Timing of four frames through the four stages; first output ${LAT} clocks after the first input` });
    for (let t = 0; t < ncol; t += 4) {
      svg.append(sv('text', { x: L + t * cw + cw / 2, y: top - 9, 'text-anchor': 'middle', class: 'chart-text', text: String(t) }),
                 sv('line', { x1: L + t * cw, x2: L + t * cw, y1: top - 4, y2: top + rows.length * ch, class: 'gridline' }));
    }
    svg.append(sv('text', { x: L - 8, y: top - 9, 'text-anchor': 'end', class: 'chart-text', text: 'clock' }));
    rows.forEach((r, i) => {
      const y = top + i * ch;
      svg.append(sv('text', { x: L - 8, y: y + ch / 2 + 4, 'text-anchor': 'end', class: 'tm-lab', text: r.name }));
      for (const c of r.cells) {
        const g = sv('g', { class: `tm ${r.rot ? 'r ' : ''}${c.f % 2 ? 'b' : 'a'}` },
          sv('rect', { x: L + c.t * cw, y: y + 1, width: cw, height: ch - 2, rx: 3 }),
          sv('text', { x: L + c.t * cw + cw / 2, y: y + ch / 2 + 4, text: cw >= 17 || !r.rot ? c.lab : String(c.lab).slice(1) }));
        hoverable(g, `clock ${c.t}`, [{ name: r.name, value: c.what }, { name: 'frame', value: String(c.f) }]);
        svg.append(g);
      }
    });
    const yb = top + rows.length * ch + 12, x0 = L + cw / 2, x1 = L + LAT * cw + cw / 2;
    svg.append(sv('path', { d: `M${x0},${yb - 6}V${yb}H${x1}V${yb - 6}`, class: 'tm-br' }),
               sv('text', { x: (x0 + x1) / 2, y: yb + 16, 'text-anchor': 'middle', class: 'chart-text ink', text: `${LAT} clocks from x0 to X0 of the same frame` }));
    return svg;
  };
}
function renderPipeline() {
  const host = $('pipeline-body');
  const S = IMP.stages;
  host.append(card({ title: 'Four frames through the pipeline', sub: 'what every stage register sends on, clock by clock; colours alternate per frame, the shared rotation unit is shown in orange',
    fig: figure(timingDiagram(), 760),
    extra: tableEl({ head: ['Stage', 'Controller phase 0 at clock', 'Latency (clocks)', 'Output order', 'Storage'], num: [1, 2],
      rows: S.map((s) => [s.stage, s.starts, s.latency, h('span', { class: 'small', text: primes(s.output_order) }), h('span', { class: 'small', text: s.storage })]) }),
    note: `Stage 1 holds x0 in a seven-word line until x7 arrives; stages 2 and 3 are butterflies with four- and two-word feedback lines; stage 4 starts COR.2, COR.1 and COR.3 at phases 4, 5 and 7 of its controller, so the one rotation unit is busy three clocks in eight and every rotation passes RSU, Gaussian rotation and RSD in three clocks. All registers advance only when the input is valid.` }));
  /* registers */
  const st = { w: 12, mode: 'paper' };
  const regBox = h('div');
  const paintRegs = () => {
    const R = IMP.registers[`${st.mode}_w${st.w}`];
    const rows = [];
    let total = 0;
    for (const stg of [1, 2, 3, 4, 0]) {
      const rs = R.filter((r) => r.stage === stg);
      const sub = rs.reduce((a, r) => a + r.total_bits, 0);
      total += sub;
      rs.forEach((r) => rows.push([stg ? `stage ${stg}` : 'control', code(r.name), r.count, r.bits, r.total_bits, h('span', { class: 'small', text: primes(r.role) })]));
      rows.push({ cells: ['', h('b', { text: 'subtotal' }), '', '', h('b', { text: int(sub) }), ''], hl: true });
    }
    rows.push({ cells: [h('b', { text: 'total' }), '', '', '', h('b', { text: int(total) }), h('span', { class: 'small', text: 'flip-flops of the 8-point datapath and control' })], hl: true });
    regBox.replaceChildren(tableEl({ head: ['Stage', 'Register', 'Words', 'Bits each', 'Bits', 'Role'], num: [2, 3, 4], rows }, 'compact'));
  };
  paintRegs();
  const ad = IMP.adders;
  host.append(
    card({ title: 'Registers of the 8-point pipeline', sub: 'every flip-flop of the RTL, by stage', fig: null,
      extra: h('div', {}, h('div', { class: 'ctl' },
        seg('W', [8, 12, 16].map((w) => [w, String(w)]), st.w, (v) => { st.w = v; paintRegs(); }),
        seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paintRegs(); })), regBox),
      note: 'The rotation unit\'s PA and PB registers are wider than W: PA carries the scale-up guard bits, PB the product of the Gaussian rotation before the scale-down.' }),
    card({ title: 'Adders and subtractors', sub: 'by stage and unit; constant multiplications are shift-and-add', fig: null,
      extra: tableEl({ head: ['Stage', 'Unit', MODE_NAME.paper, MODE_NAME.fine, 'Note'], num: [2, 3],
        rows: [...ad.paper.map((r, i) => [r.stage, r.unit, r.adders, ad.fine[i].adders, h('span', { class: 'small', text: r.note || ad.fine[i].note })]),
               { cells: [h('b', { text: 'total' }), '', h('b', { text: String(ad.paper.reduce((a, r) => a + r.adders, 0)) }), h('b', { text: String(ad.fine.reduce((a, r) => a + r.adders, 0)) }), ''], hl: true }] }, 'compact') }));
  /* switching activity */
  const tg = { w: 8, mode: 'paper' };
  const SW = EV.switching;
  const inputs = [...new Set(SW.rows.map((r) => r.input))];
  const swRow = (inp, n) => SW.rows.find((q) => q.input === inp && q.n === n && q.w === tg.w && q.mode === tg.mode);
  const tfig = figure(groupedBars({
    cats: SIZES.map((n) => `${n} points`), height: 280, yTitle: 'bits switched per clock',
    get y() { const mx = Math.max(...SW.rows.map((r) => r.reg + r.srl + r.ram)); return { min: 0, max: Math.ceil(mx / 50) * 50, fmt: String }; },
    get series() {
      return inputs.map((inp, i) => ({ name: inp, cls: `c${i + 1}`, values: SIZES.map((n) => { const r = swRow(inp, n); return r.reg + r.srl + r.ram; }) }));
    },
    valFmt: (v) => fx(v, 1),
  }));
  host.append(card({ title: 'Switching activity of the 8- to 128-point processors', sub: `cycle models, ${int(SW.samples)} samples: Hamming distance between the values of every register, delay line and memory word on consecutive clocks; a leaf switches only on the clocks it is enabled`,
    legend: inputs.map((inp, i) => legendKey(String(i + 1), inp, 'box')), fig: tfig,
    extra: h('div', {}, h('div', { class: 'ctl' },
      seg('W', [8, 12, 16].map((w) => [w, String(w)]), tg.w, (v) => { tg.w = v; tfig.render(); }),
      seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), tg.mode, (v) => { tg.mode = v; tfig.render(); })),
      h('details', {}, h('summary', { text: 'By part: the 16-point part and the units the larger processors add' }),
        tableEl({ head: ['Input', 'Points', 'Constants', 'W', 'registers', 'delay lines', 'memories', '16-point part', 'added units'], num: [1, 3, 4, 5, 6, 7, 8],
          rows: SW.rows.map((r) => [r.input, r.n, MODE_NAME[r.mode], r.w, fx(r.reg, 1), fx(r.srl, 1), fx(r.ram, 1), fx(r.p16, 1), fx(r.new, 1)]) }, 'compact'))),
    note: 'Toggle counts are an input of the power projection, not a power measurement. Inside the larger processors the 16-point part is enabled on 16 of every M clocks, so its share falls with M while the DCT-IV units, enabled on half, a quarter … of the clocks, take over.' }));
}

/* ---- architecture of the 16- to 128-point processors ---------------------------------------- */
function renderArchitecture() {
  const host = $('architecture-body');
  const TM = (n, m) => EV.timing.find((r) => r.n === n && r.mode === m);
  const RC = (n) => EV.rotation_counts.find((r) => r.n === n);
  host.append(card({ title: 'The processors', sub: 'M-point processor = stage 1 (a memory of M/2 words) + the M/2-point processor on the halved sums + a DCT-IV unit of M/2 points on the differences; one sample in and one coefficient out per clock, in natural order', fig: null,
    extra: tableEl({ head: ['Points', 'Latency, paper\'s constants (clocks)', 'Latency, fine constants', 'Output memory (frames)', 'Words rotated per frame', 'Micro-rotation pipelines', 'Rotation units'], num: [0, 1, 2, 3, 4, 5],
      rows: [16, 32, 64, 128].map((n) => [n, TM(n, 'paper').latency, TM(n, 'fine').latency, `${TM(n, 'paper').banks} / ${TM(n, 'fine').banks}`, RC(n).general_rotations, RC(n).micro_pipelines,
        h('span', { class: 'small', text: RC(n).units.join(', ') })]) }),
    note: 'Latency: enabled clocks from x0 to X0 (cycle model; the RTL reproduces it). The 16-point figure is that of this repository\'s streaming 16-point processor, whose arithmetic is the paper\'s 16-point graph bit for bit; the paper reports 89 clocks for its own 16-point design. Words rotated: complex words that pass a Gaussian-integer unit or the micro-rotations of a table unit, including the angle-0 entries of units A, which apply their gain √2; the other twiddles are sign changes, swaps and the √2/2 pair unit.' }));
  const t128 = TM(128, 'paper');
  const NAME = { dct8: '8-point core (the paper\'s pipeline, reversed frame)', dct4_8: 'DCT-IV of 8 (the paper\'s O1–O4 unit)', dct4_16: 'DCT-IV of 16', dct4_32: 'DCT-IV of 32', dct4_64: 'DCT-IV of 64' };
  host.append(card({ title: 'Leaves of the 128-point processor', sub: 'every clock enables exactly one leaf: a child\'s enable is its parent\'s enable and the part (s or d) its parent\'s stage 1 sends on that clock', fig: null,
    extra: tableEl({ head: ['Leaf', 'Enabled on', 'Latency (its clocks)', 'First output word (its clocks)', 'Output index'], num: [2, 3],
      rows: Object.entries(t128.leaves).map(([k, l]) => [NAME[k] || k, `${l.frame} of every 128 clocks`, l.latency, l.start, `${l.base} + ${l.stride} k`]) }),
    note: `The output memory holds ${t128.banks} frames of 128 words: the leaves write their coefficients at their own times (spread ${t128.spread} clocks), the read port starts at clock ${t128.R0} of frame 0 and reads in natural order.` }));
  const RSC = EV.range_scan.rows;
  host.append(card({ title: 'Word ranges: no word leaves its register', sub: 'every node driven to its extremes by the sign pattern of its exact linear coefficients, plus random and random extreme frames', fig: null,
    extra: tableEl({ head: ['Points', 'Constants', 'W', 'Frames', 'Words probed', 'Fullest word (of the range)', 'Where', 'Overflow'], num: [0, 2, 3, 4, 5],
      rows: RSC.map((r) => [r.n, MODE_NAME[r.mode], r.w, int(r.inputs), int(r.words), fx(r.max_fill, 4), code(r.max_node), status(r.overflow ? 'fail' : 'pass', r.overflow ? 'overflow' : 'none')]) }, 'compact'),
    note: 'The fullest words are the stage-1 differences, whose range is the input range itself; the units are designed for |A| ≤ 0.652 and |B| ≤ 0.93 of full scale (MAG_A, MAG_B) and stay below.' }));
  const tb = h('div');
  const paintTables = () => {
    tb.replaceChildren(tableEl({ head: ['Unit', 'DCT-IV', 'Constants', 'Entries', 'Rotations', 'n', 'Guard bits G', 'U', 'D', 'Gain error', 'Largest angle error (rad)', 'ROM bits', 'Page'], num: [1, 3, 4, 5, 6, 7, 8, 9, 10, 11],
      rows: EV.table_units.map((u) => {
        const t = LIVE.consts && LIVE.consts.tables.find((x) => x.mode === u.mode && x.N === u.dct4);
        const r = t && t.rows.find((x) => x.unit === u.unit);
        return [u.unit, u.dct4, MODE_NAME[u.mode], u.entries, u.rotations, u.n, u.G, fx(u.U, 6), fx(u.D, 7), scim(u.gain_err), scim(u.max_angle_err), int(u.rom_bits),
          r ? status(r.ok ? 'pass' : 'fail', r.ok ? 'recomputed' : 'differs') : h('span', { class: 'st run', text: '…' })];
      }) }, 'compact'));
  };
  paintTables();
  host.append(card({ title: 'Table rotation units', sub: 'a table unit multiplies the k-th complex sample of its period by an entry: x j^q, scale-up U, n micro-rotations by 2^-s ± j (directions from a ROM, found by exhaustive search over the 2^n sequences), scale-down D, round half to even', fig: null, extra: tb,
    note: '"Page": the page recomputes the target angle of every entry from its position in the stream (πm/N and 5πm/N for unit A, 2πm/L for the FFT twiddles, π(4l + 1)/(4N) for unit P), the realised angle from the directions and the gain from U, D and the shifts, and compares the largest error with the build record.' }));
  return paintTables;
}

/* ---- constants --------------------------------------------------------------------------- */
function renderConstants() {
  const host = $('constants-body');
  const st = { mode: 'paper' };
  const box = h('div');
  const p2 = (s) => (s === 0 ? '1' : `2⁻${String(s).split('').map((c) => SUP[c]).join('')}`);
  const terms = (list) => list.map(([s, g], i) => `${i === 0 ? (g < 0 ? '−' : '') : (g < 0 ? ' − ' : ' + ')}${p2(s)}`).join('');
  const paint = () => {
    const C = EV.constants[st.mode];
    const live = (k) => {
      if (!LIVE.consts) return h('span', { class: 'st run', text: '…' });
      const r = LIVE.consts.rows.find((x) => x.mode === st.mode && x.k === k);
      return status(r.ok ? 'pass' : 'fail', r.ok ? 'recomputed' : 'differs');
    };
    box.replaceChildren(
      tableEl({ head: ['Rotation', 'Inputs → outputs', 'Gaussian integer', 'Angle → realised', 'Angle error (rad)', 'Scale-up U', 'Scale-down D (real part)', 'Gain error', 'Page model'],
        num: [3, 4, 7],
        rows: C.rotations.map((r) => [r.name, h('span', { class: 'nowrap', text: `x‴${r.inputs.join(', x‴')} → X${r.outputs.join(', X')}` }), h('span', { class: 'nowrap', text: `${r.a} ${r.b < 0 ? '−' : '+'} j${Math.abs(r.b)}` }),
          `${fxm(r.angle_deg, 3)}° → ${fxm(r.realised_deg, 3)}°`, scim(r.angle_err_rad), h('span', { class: 'small nowrap', text: terms(r.rsu_terms_list) }),
          h('span', { class: 'small nowrap', text: terms(r.rsd_re_list) }), pctm(r.gain_err, 3), live(r.k)]) }),
      h('h3', { style: 'margin-top:16px', text: '16-point processor: rotations of the shared units' }),
      tableEl({ head: ['Unit', 'Rotation', 'Gaussian integer', 'Angle', 'Angle error (rad)', 'U', 'D', 'Gain needed', 'Gain error'], num: [3, 4, 5, 6, 7, 8],
        rows: C.sixteen.map((r) => [r.unit === 'A' ? 'stage 4 (odd half)' : 'stage 5 (even half)', r.name, `${r.a} ${r.b < 0 ? '−' : '+'} j${Math.abs(r.b)}`, `${fxm(r.angle_deg, 3)}°`, scim(r.angle_err_rad),
          fx(r.U, 5), fx(Math.abs(r.D), 6), fx(r.gain_needed, 4), pctm(r.gain_err, 3)]) }),
      h('p', { class: 'note', text: `${MODE_NAME[st.mode]}: x″4 and x″7 are scaled by ${terms(C.ss2.terms_list)} = ${fx(C.ss2.value, 8)} (${pctm(C.ss2.relative_error, 3)} from √2/2). Guard bits of the scale-up G = ${C.G}, of the scale-down E = ${C.E}; at W = 12 the registers PA and PB are ${C.widths_w12.rsu} and ${C.widths_w12.rot} bits wide.` }));
  };
  paint();
  const fig6 = h('div');
  const paintFig6 = () => {
    const P = EV.constants.paper.rotations;
    fig6.replaceChildren(tableEl({
      head: ['Rotation', 'RSU as drawn', 'RSD as drawn', 'RSD as an integer', 'Binary point', 'Gain U·|a + jb|·RSD', 'Gain needed', 'Error', 'This repository: RSD', 'Error', 'Page model'],
      num: [3, 5, 6, 7, 9],
      rows: EV.constants.fig6_note.map((f) => {
        const r = P.find((x) => x.k === f.k), lv = LIVE.consts && LIVE.consts.fig.find((x) => x.k === f.k);
        const bad = Math.abs(f.relative_error) > 0.01;
        return { cells: [`COR.${f.k}`, h('span', { class: 'small nowrap', text: f.rsu_fig6.map((s) => p2(s)).join(' + ') }), h('span', { class: 'small nowrap', text: `${f.neg_fig6 ? 'NEG, ' : ''}bits ${f.rsd_fig6.join(', ')}` }),
          f.D_fig6, p2(f.best_shift), fx(f.gain_at_best_shift, 4), fx(f.needed, 4), h('span', { class: bad ? 'pending-ink' : '', text: pctm(f.relative_error, 2) }),
          h('span', { class: 'small nowrap', text: terms(r.rsd_re_list) }), pctm(r.gain_err, 3),
          lv ? status(lv.ok ? 'pass' : 'fail', lv.ok ? 'recomputed' : 'differs') : h('span', { class: 'st run', text: '…' })] };
      }) }));
  };
  paintFig6();
  host.append(card({ title: 'Rotation unit of stage 4', sub: 'COR.1 = −π/16 with gain 1, COR.2 = π/8 with gain √2, COR.3 = 3π/16 with gain 1; scale-up, Gaussian-integer rotation and scale-down share one datapath',
    fig: null, extra: h('div', {}, h('div', { class: 'ctl' }, seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paint(); })), box),
    note: 'The paper\'s constants are those of Table 1 and Fig. 6; the fine constants are a second set chosen for this repository to show where the datapath\'s accuracy ends (Gaussian integers of larger radius, a single power of two for the scale-up). "Page model" compares the angle and gain errors the page model computes from its own transcription of the constants with the build record.' }),
  card({ title: 'Fig. 6 radius scale-down blocks against the gains the flow graph needs', sub: 'U from the RSU shifts as drawn, the RSD shift set read as an integer with its binary point placed where it comes closest to the needed gain', fig: null, extra: fig6,
    note: 'RSU-1, RSU-2, RSU-3 and RSD-1 are used as drawn. RSD-2 and RSD-3 as drawn cannot reach the needed gains at any binary point, so this repository uses the three-term scale-downs in the second-to-last column, which keep the shift-and-add structure of Fig. 6.' }));
  return () => { paint(); paintFig6(); };
}

/* ---- FPGA -------------------------------------------------------------------------------- */
function renderHardware() {
  const host = $('hardware-body');
  const F = EV.fpga, P = F.paper, A = F.assumptions;
  if (FPGA) {
    host.append(card({ title: `Measured with ${FPGA.tool}: ${FPGA.config}`, sub: `${FPGA.device}; read from the reports of scripts/vivado_synth.tcl (artifact/data/fpga_measured.json)`, fig: null,
      extra: tableEl({ head: ['WL', 'LUT', 'FF', 'DSP', 'Clock (MHz)', 'Power (mW)'], num: [0, 1, 2, 3, 4, 5],
        rows: [[FPGA.wl, int(FPGA.lut), int(FPGA.ff), FPGA.dsp, fx(FPGA.fmax_mhz, 1), fx(FPGA.power_mw, 1)]] }) }));
  }
  host.append(card({ title: `Measured by the paper (quoted): ${EV.paper.device}, WL = ${EV.paper.wl_tables_3_4}, ${EV.paper.tool}`, sub: 'Tables 3 and 4 of the paper; the anchors of every projection below', fig: null,
    extra: tableEl({ head: ['Design', 'LUT', 'FF', 'DSP', 'Clock (MHz)', 'Throughput (Msps)', 'Power (mW)', 'Latency (clocks)', 'PDP (mW × clocks)'], num: [1, 2, 3, 4, 5, 6, 7, 8],
      rows: [['8-point (Table 3)', P['8']], ['16-point (Table 4)', P['16']]].map(([n, r]) => [n, int(r.lut), int(r.ff), r.dsp, r.mhz, r.msps, r.mw, r.latency, int(r.pdp)]) }) }));
  const st = { w: 8, mode: 'paper' };
  const box = h('div');
  const paint = () => {
    const rows = FROWS.filter((r) => r.mode === st.mode && r.w === st.w);
    box.replaceChildren(tableEl({ head: ['Points', 'LUT', 'FF', 'RAMB18', 'DSP', 'Clock (MHz)', 'Power (mW)', 'Latency (clocks)', 'Latency (ns)', 'PDP (mW × clocks)', 'Energy per sample (nJ)', 'Energy per transform (nJ)', 'LUT of the device'], num: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
      rows: rows.map((r) => [r.M, projR(r.lut, r.low.lut, r.high.lut, 0), projR(r.ff, r.low.ff, r.high.ff, 0), proj(fx(r.bram18, 0)), proj('0'),
        projR(r.mhz, r.low.mhz, r.high.mhz, 1), projR(r.mw, r.low.mw, r.high.mw, 1), r.latency, projR(r.latency_ns, r.low.latency_ns, r.high.latency_ns, 0),
        projR(r.pdp, r.low.pdp, r.high.pdp, 0), projR(r.nj_per_sample, r.low.nj_per_sample, r.high.nj_per_sample, 3),
        projR(r.nj_per_transform, r.low.nj_per_transform, r.high.nj_per_transform, 1), proj(`${fx(r.lut_pct, 1)} %`)]) }, 'compact'));
  };
  paint();
  host.append(card({ title: 'Projected for the 32-, 64- and 128-point processors (not measured)', sub: `same device and tool flow as the paper; red: projected, nominal value [lowest – highest over every combination of the assumption ranges]; the latency in clocks is cycle-exact (cycle model and RTL)`, fig: null,
    extra: h('div', {}, h('div', { class: 'ctl' },
      seg('W', [8, 12, 16].map((w) => [w, String(w)]), st.w, (v) => { st.w = v; paint(); }),
      seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), st.mode, (v) => { st.mode = v; paint(); })), box),
    note: 'Resources: the paper\'s 16-point design (468 LUT, 621 FF at WL = 8, scaled with W like this repository\'s 16-point RTL) plus the units the larger processors add, counted primitive by primitive from the generated RTL (±15 % for the mapping). Clock: the 16-point critical path (198 MHz) plus routing growth of τ per doubling of the LUT count, plus 0.114 ns per four bits of W on three carry chains. Power: static + the 16-point part (its measured dynamic power, clock share every clock, switching share on its 16 of M clocks) + the added units (energy per cell clock and per switched bit taken from the paper\'s 8-point processor). Energy per sample = P / f; PDP = P × latency in clocks, the paper\'s definition.' }));
  const sa = { w: 8, mode: 'paper' }, boxA = h('div'), luts = (r) => r.lut + r.lut_ram;
  const paintA = () => {
    const at = (n) => EV.area.rows.find((r) => r.n === n && r.mode === sa.mode && r.w === sa.w);
    boxA.replaceChildren(tableEl({ head: ['Points', 'LUT', 'of these as memory', 'FF', 'CARRY4', 'DSP', 'Block RAM', 'LUTs beyond 16 points', 'the same, projected', 'Netlist simulation'], num: [0, 1, 2, 3, 4, 5, 6, 7, 8],
      rows: SIZES.map((n) => {
        const r = at(n), q = FROWS.find((f) => f.M === n && f.mode === sa.mode && f.w === sa.w);
        return [n, int(luts(r)), r.lut_ram, int(r.ff), int(r.carry4), r.dsp, r.bram, q ? int(luts(r) - luts(at(16))) : '–',
          q ? projR(q.lut_new, q.low.lut - q.lut_16part, q.high.lut - q.lut_16part, 0) : '–', status(r.netlist_simulation ? 'pass' : 'fail', r.netlist_simulation ? 'pass' : 'differs')];
      }) }, 'compact'));
  };
  paintA();
  host.append(card({ title: `The RTL of this repository in FPGA cells (${EV.area.tool})`, sub: 'synthesised for Xilinx 7-series, the FPGA family of the paper, before placement; delay lines in flip-flops; not projected', fig: null,
    extra: h('div', {}, h('div', { class: 'ctl' },
      seg('W', [8, 12, 16].map((w) => [w, String(w)]), sa.w, (v) => { sa.w = v; paintA(); }),
      seg('Constants', MODES.map((m) => [m, MODE_NAME[m]]), sa.mode, (v) => { sa.mode = v; paintA(); })), boxA),
    note: 'The 16-point processor written here is larger than the design that the paper placed (468 LUT), and the projection starts from the paper\'s design, so its totals lie below those of this RTL. The LUTs beyond the 16-point processor can be compared. In the simulation every netlist returned every word of the models on its clock.' }));
  host.append(card({ title: 'Power, part by part (WL = 8, paper\'s constants, nominal assumptions)', fig: null,
    extra: tableEl({ head: ['Points', 'Static (mW)', '16-point part (mW)', 'Added units (mW)', 'Total (mW)', 'Clock share γ of the 16-point part'], num: [0, 1, 2, 3, 4, 5],
      rows: F.power_parts.filter((r) => r.mode === 'paper').map((r) => [r.M, proj(fx(r.static, 1)), proj(fx(r.p16part, 1)), proj(fx(r.new, 1)), proj(fx(r.total, 1)), fx(r.gamma, 3)]) }) }),
    card({ title: 'Sensitivity of the 128-point projection (WL = 8)', sub: 'one assumption at a time, the others at their nominal values', fig: null,
      extra: tableEl({ head: ['Assumption', 'Value', 'Clock (MHz)', 'Power (mW)', 'Change of clock', 'Change of power'], num: [2, 3, 4, 5],
        rows: F.sensitivity.map((r) => [r.parameter, String(r.value), proj(fx(r.mhz, 1)), proj(fx(r.mw, 1)), sign(r.d_mhz, 1), sign(r.d_mw, 1)]) }) }),
    card({ title: 'Assumptions and how the anchors agree', fig: null,
      extra: h('dl', { class: 'kv' },
        h('dt', { text: 'Nominal' }), h('dd', { text: `routing τ = ${A.tau_ns} ns per doubling of the LUTs; static power ${A.p_static_mw} mW; energy of a switched bit = ${A.ratio_tog} cell clocks; activity from ${A.data} rows; energy per unit from the paper's ${A.anchor}-point processor` }),
        h('dt', { text: 'Ranges' }), h('dd', { text: Object.entries(F.ranges).map(([k, v]) => `${k}: ${v.join(' … ')}`).join('; ') }),
        h('dt', { text: 'Energy per unit' }), h('dd', { text: `${fx(F.validation.fJ_per_unit_8, 1)} fJ from the 8-point processor, ${fx(F.validation.fJ_per_unit_16, 1)} fJ from the 16-point one (ratio ${fx(F.validation.ratio_16_to_8, 2)}); the 16-point power predicted from the 8-point anchor is ${fx(F.validation.p16_from_8_mw, 1)} mW against ${F.validation.p16_measured_mw} mW measured, which is why the 16-point part keeps its measured power and the 16-point anchor sets the upper end of the power range` })),
      note: 'None of these figures is a measurement. scripts/vivado_synth.tcl synthesises, places and routes the generated RTL on the paper\'s device; artifact/data/fpga_measured.template.json shows the fields that would replace the projection once measured.' }));
  const BD = EV.breakdown['128_paper_w8'];
  host.append(card({ title: 'Where the LUTs and flip-flops of the 128-point processor go (WL = 8)', sub: 'this repository\'s inventory of the generated RTL, unit by unit (counted, before any synthesis optimisation)', fig: null,
    extra: h('details', {}, h('summary', { text: `${BD.length} units` }), tableEl({ head: ['Unit', 'Part', 'LUT (logic)', 'LUT (memory)', 'FF', 'Adders'], num: [2, 3, 4, 5],
      rows: BD.map((r) => [r.unit, r.part === 'p16' ? '16-point part' : 'added', fx(r.lut, 0), fx(r.lut_mem, 0), fx(r.ff, 0), r.adders]) }, 'compact')),
    note: 'The projection takes the 16-point part at the paper\'s measured 468 LUT and 621 FF instead of this inventory (which counts it at 1,635 LUT); the added units are counted as listed.' }));
}

/* ---- reproduce --------------------------------------------------------------------------- */
function renderReproduce() {
  const host = $('reproduce-body');
  const cmds = [
    ['bash scripts/smoke_test.sh', 'a two-minute end-to-end check: unit tests, generated files, vectors, RTL and HLS where the tools are installed'],
    ['pip install -e "python[test,figures]"', 'install the package with the test and figure dependencies'],
    ['pytest -q python/tests', 'unit tests: rounding, flow graphs, rotation units, ranges, cycle models, generated files up to date'],
    ['python3 scripts/run_rtl_vsim.py', 'every vector set through the RTL in the repository\'s cycle-based Verilog simulator (no tools needed)'],
    ['python3 scripts/run_rtl.py', 'every vector set through the Verilog test benches (Icarus Verilog)'],
    ['python3 scripts/run_rtl.py --sweep', 'the Verilog of every length and constant set at every word length from 8 to 16 bits'],
    ['python3 scripts/yosys_synth.py', 'LUTs and flip-flops of every processor (Yosys), and a simulation of every netlist'],
    ['python3 -m pdct info', 'constants, table units, rotation counts, timing and 1-D accuracy of every size'],
    ['python3 -m pdct project', 'the projected FPGA figures with their ranges (not measured)'],
    ['python3 scripts/run_hls_csim.py', 'the HLS kernels in C simulation against the same vectors'],
    ['octave --eval "addpath(\'matlab\'); run_tests"', 'the MATLAB model against the same vectors (MATLAB or Octave)'],
    ['python3 scripts/make_figures.py', 'the figures of the README, from the models'],
    ['python3 scripts/make_artifact.py --check', 'recompute every number of this page and compare with the committed data and page'],
    ['node artifact/tests/selfcheck.js', 'the page model and SHA-256 against the vectors, without a browser'],
    ['vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct128_paper', 'FPGA resources, timing and power of a processor (needs Vivado)'],
  ];
  const digestRows = [], live = [];
  for (const n of VSETS) {
    for (const [suf, f] of Object.entries(EV.vectors.sets[n].files)) {
      const st = h('span', { class: 'st run' }, '…');
      live.push([st, n, suf]);
      digestRows.push([code(`${n}_${suf}`), int(f.bytes), h('span', { class: 'mono small', text: f.sha256 }), st]);
    }
  }
  const env = EV.meta.environment;
  host.append(
    card({ title: 'Commands', sub: 'from the repository root', fig: null, extra: tableEl({ head: ['Command', 'What it does'], rows: cmds.map(([c, d]) => [h('span', { class: 'cmd-row' }, code(c)), d]) }) }),
    card({ title: 'This build', fig: null,
      extra: h('dl', { class: 'kv' },
        h('dt', { text: 'Source digest' }), h('dd', {}, h('span', { class: 'mono', text: EV.meta.source.sha256 }), ` (${EV.meta.source.n_files} files: python/pdct/*.py and vectors/*)`),
        h('dt', { text: 'Computed with' }), h('dd', { text: `Python ${env.python}, NumPy ${env.numpy}${env['scikit-image'] ? ', scikit-image ' + env['scikit-image'] : ''}` }),
        h('dt', { text: 'Photographs' }), h('dd', { text: PH.images.map((i) => `${nice(i.name)} ${i.shape[1]}×${i.shape[0]}`).join(', ') })),
      note: 'The digest changes with any edit of the model sources or the vectors, so a page built from other sources can be told apart. python3 scripts/make_artifact.py --check fails when evidence.json or index.html no longer match.' }),
    card({ title: 'Vector files', sub: 'SHA-256 of the files embedded in this page, recomputed in the browser and compared with the digest recorded at build time', fig: null,
      extra: h('details', {}, h('summary', { text: `${digestRows.length} files` }), tableEl({ head: ['File', 'Bytes', 'SHA-256', 'Match'], num: [1], rows: digestRows })) }));
  return () => {
    for (const [st, n, suf] of live) {
      const ok = LIVE.sets[n].digests[suf] === EV.vectors.sets[n].files[suf].sha256;
      st.replaceChildren(icon(ok ? 'check' : 'cross'), ok ? 'match' : 'differs');
      st.className = `st ${ok ? 'pass' : 'fail'}`;
    }
  };
}

/* ---- theme and start --------------------------------------------------------------------- */
function setupTheme() {
  const btn = $('theme'), order = ['auto', 'light', 'dark'];
  let cur = 'auto';
  try { cur = localStorage.getItem('pdct-theme') || 'auto'; } catch (e) { /* storage unavailable */ }
  const apply = () => {
    if (cur === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.dataset.theme = cur;
    btn.textContent = `Theme: ${cur}`;
  };
  btn.addEventListener('click', () => {
    cur = order[(order.indexOf(cur) + 1) % order.length];
    try { localStorage.setItem('pdct-theme', cur); } catch (e) { /* storage unavailable */ }
    apply();
  });
  apply();
}

async function init() {
  setupTheme();
  Model.usePlans(EV.plans);
  const heroUpdate = renderHero();
  const paintClaims = renderClaims();
  const verify = renderVerify();
  renderAccuracy();
  renderPhotos();
  renderPipeline();
  const archUpdate = renderArchitecture();
  const constUpdate = renderConstants();
  renderHardware();
  const reproUpdate = renderReproduce();
  $('foot').append(`Built from source digest ${EV.meta.source.sha256.slice(0, 12)} · `,
    h('a', { href: EV.meta.repository, rel: 'noopener' }, EV.meta.repository.replace('https://', '')), ' · ',
    h('a', { href: `https://doi.org/${EV.meta.citation.doi}`, rel: 'noopener' }, `doi:${EV.meta.citation.doi}`));
  const run = async () => {
    verify.prog.textContent = 'running …';
    await runLive((s) => { verify.prog.textContent = `${s} …`; });
    heroUpdate(); paintClaims(); verify.fill(); constUpdate(); archUpdate(); reproUpdate();
  };
  verify.btn.addEventListener('click', run);
  await run();
}
init().catch((e) => {
  document.body.dataset.live = 'fail';
  document.body.prepend(h('pre', { class: 'pending-ink', style: 'padding:12px;white-space:pre-wrap', text: `Page error: ${e && e.stack || e}` }));
  throw e;
});
})();
