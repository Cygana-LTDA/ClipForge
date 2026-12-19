// F0 benchmark scene. Mirrors the runtime contract of docs/index.html#animacao-pacote:
//   window.__clipforge = { ready, durationFrames, seek(frame) }
// Determinism rules (§6.5): no Date, Math.random, timers, rAF or free-running CSS
// animation. Every value below is a pure function of the frame number and of a
// seeded PRNG, so rendering frame N twice must give the same pixels.
(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  const HEAVY = params.get('scene') === 'heavy';
  const FONT_DIR = params.get('fonts') || 'file:///C:/Windows/Fonts/';
  const FPS = 30;
  const DURATION = 900; // 30 s
  const SEGMENT = 150; // 5 s per metric, like a DataSound cut
  const COLORS = ['#22d3ee', '#f472b6', '#a78bfa', '#fb923c', '#4ade80', '#f87171'];
  const TITLES = ['World population', 'CO2 emissions', 'Internet users', 'Coffee exports', 'Forest area', 'Life expectancy'];
  const UNITS = ['', 'MT', '', 'T', ' KM²', ' YEARS'];
  const POINTS = 240;

  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const easeOut = t => 1 - Math.pow(1 - t, 3);

  // Per-segment data series: a seeded random walk, rising overall.
  const series = COLORS.map((_, index) => {
    const rand = mulberry32(1000 + index);
    const values = [];
    let v = 1;
    for (let i = 0; i < POINTS; i++) { v = Math.max(0.2, v + (rand() - 0.35) * 0.4); values.push(v); }
    return values;
  });

  const stage = document.getElementById('stage');
  function el(tag, cls, parent, ns) {
    const node = ns ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
    if (cls) node.setAttribute('class', cls);
    (parent || stage).appendChild(node);
    return node;
  }

  // ---- build the DOM once ----
  const bg = el('div', 'abs'); bg.id = 'bg';
  let blobs = [], glass = null, cards = [], conic = null, grain = null, grainCtx = null;
  if (HEAVY) {
    conic = el('div', 'abs'); conic.id = 'conic';
    for (let i = 0; i < 10; i++) blobs.push(el('div', 'abs blob'));
    for (let i = 0; i < 30; i++) cards.push(el('div', 'abs card'));
    glass = el('div', 'abs'); glass.id = 'glass';
  }
  const ghost = el('svg', 'abs', stage, true); ghost.id = 'ghost'; ghost.setAttribute('viewBox', '0 0 100 100');
  const ghostHead = el('circle', null, ghost, true); ghostHead.setAttribute('cx', 50); ghostHead.setAttribute('cy', 30); ghostHead.setAttribute('r', 16);
  const ghostBody = el('path', null, ghost, true); ghostBody.setAttribute('d', 'M18 92 Q18 52 50 52 Q82 52 82 92');
  for (const part of [ghostHead, ghostBody]) { part.setAttribute('fill', 'none'); part.setAttribute('stroke-width', '2.2'); }

  const chart = el('svg', 'abs', stage, true); chart.id = 'chart'; chart.setAttribute('viewBox', '0 0 1000 960');
  const defs = el('defs', null, chart, true);
  const grad = el('linearGradient', null, defs, true); grad.id = 'area'; grad.setAttribute('x1', 0); grad.setAttribute('y1', 0); grad.setAttribute('x2', 0); grad.setAttribute('y2', 1);
  const stopA = el('stop', null, grad, true); stopA.setAttribute('offset', '0');
  const stopB = el('stop', null, grad, true); stopB.setAttribute('offset', '1'); stopB.setAttribute('stop-opacity', '0');
  const gridLines = [];
  for (let i = 0; i < 6; i++) {
    const line = el('line', null, chart, true);
    line.setAttribute('x1', 40); line.setAttribute('x2', 980); line.setAttribute('stroke', '#ffffff'); line.setAttribute('stroke-opacity', '0.12'); line.setAttribute('stroke-width', '2');
    gridLines.push(line);
  }
  const area = el('path', null, chart, true); area.setAttribute('fill', 'url(#area)');
  const line = el('path', null, chart, true); line.setAttribute('fill', 'none'); line.setAttribute('stroke-width', '7'); line.setAttribute('stroke-linejoin', 'round'); line.setAttribute('stroke-linecap', 'round');
  const head = el('circle', null, chart, true); head.setAttribute('r', '14'); head.setAttribute('fill', '#fff');
  const halo = el('circle', null, chart, true); halo.setAttribute('r', '34'); halo.setAttribute('fill', '#fff'); halo.setAttribute('fill-opacity', '0.18');
  const ticks = [];
  for (let i = 0; i < 5; i++) {
    const text = el('text', null, chart, true);
    text.setAttribute('y', '940'); text.setAttribute('fill', '#aaa'); text.setAttribute('font-family', 'CFMono'); text.setAttribute('font-size', '28'); text.setAttribute('text-anchor', 'middle');
    text.setAttribute('data-crop', 'axis-' + i);
    ticks.push(text);
  }

  const shapes = [];
  const shapeRand = mulberry32(42);
  for (let i = 0; i < 24; i++) {
    const node = el('div', 'abs shape');
    shapes.push({ node, x: shapeRand() * 1000, y: 500 + shapeRand() * 1000, speed: 0.5 + shapeRand() * 2, round: shapeRand() > 0.5, phase: shapeRand() * 6.28 });
  }

  const pill = el('div', 'abs'); pill.id = 'pill'; pill.textContent = 'If History Had Sound'; pill.setAttribute('data-crop', 'pill');
  const title = el('div', 'abs'); title.id = 'title'; title.setAttribute('data-crop', 'title');
  const dots = el('div', 'abs'); dots.id = 'dots';
  const dotNodes = COLORS.map(() => el('div', 'dot', dots));
  const scale = el('div', 'abs'); scale.id = 'scale'; scale.setAttribute('data-crop', 'scale');
  const year = el('div', 'abs'); year.id = 'year'; year.setAttribute('data-crop', 'year');
  const value = el('div', 'abs'); value.id = 'value'; value.setAttribute('data-crop', 'value');
  const source = el('div', 'abs'); source.id = 'source'; source.setAttribute('data-crop', 'source');

  if (HEAVY) {
    grain = el('canvas', 'abs'); grain.id = 'grain'; grain.width = 540; grain.height = 960;
    grainCtx = grain.getContext('2d');
  }

  function formatValue(v) {
    if (v >= 1e9) return (v / 1e9).toFixed(2) + 'B';
    if (v >= 1e6) return (v / 1e6).toFixed(1) + 'M';
    if (v >= 1e3) return (v / 1e3).toFixed(1) + 'K';
    return v.toFixed(1);
  }

  function seekSync(frame) {
    const f = clamp(Math.floor(frame), 0, DURATION - 1);
    const seg = Math.floor(f / SEGMENT);
    const local = f - seg * SEGMENT;
    const color = COLORS[seg];
    const data = series[seg];
    const progress = clamp(local / (SEGMENT - 10), 0, 1);
    const visible = Math.max(2, Math.round(progress * (POINTS - 1)) + 1);

    const angle = 160 + 25 * Math.sin(f / 45);
    bg.style.background = 'linear-gradient(' + angle.toFixed(2) + 'deg, #000 0%, #05060a 55%, ' + color + '22 100%)';
    title.textContent = TITLES[seg]; title.style.color = color;
    dotNodes.forEach((node, index) => { node.style.background = index === seg ? color : '#3a3a3a'; node.style.transform = 'scale(' + (index === seg ? 1.25 : 1) + ')'; });

    // Y axis rescales so the running maximum reaches the top, as in DataSound.
    let max = 0; for (let i = 0; i < visible; i++) max = Math.max(max, data[i]);
    const top = 60, bottom = 880, left = 40, right = 980;
    const yOf = v => bottom - (v / (max * 1.05)) * (bottom - top);
    const xOf = i => left + (i / (POINTS - 1)) * (right - left);
    let d = '';
    for (let i = 0; i < visible; i++) d += (i ? 'L' : 'M') + xOf(i).toFixed(1) + ' ' + yOf(data[i]).toFixed(1);
    line.setAttribute('d', d); line.setAttribute('stroke', color);
    area.setAttribute('d', d + 'L' + xOf(visible - 1).toFixed(1) + ' ' + bottom + 'L' + left + ' ' + bottom + 'Z');
    stopA.setAttribute('stop-color', color); stopA.setAttribute('stop-opacity', '0.45'); stopB.setAttribute('stop-color', color);
    const hx = xOf(visible - 1), hy = yOf(data[visible - 1]);
    head.setAttribute('cx', hx.toFixed(1)); head.setAttribute('cy', hy.toFixed(1));
    halo.setAttribute('cx', hx.toFixed(1)); halo.setAttribute('cy', hy.toFixed(1)); halo.setAttribute('r', (30 + 6 * Math.sin(f / 4)).toFixed(2));
    gridLines.forEach((node, i) => { const y = top + i * (bottom - top) / 5; node.setAttribute('y1', y); node.setAttribute('y2', y); });
    const startYear = 1800 + seg * 10;
    ticks.forEach((node, i) => { node.setAttribute('x', (90 + i * 820 / 4).toFixed(1)); node.textContent = String(startYear + i * 55); });
    scale.textContent = 'max ' + formatValue(max * 1e8);
    ghostHead.setAttribute('stroke', color); ghostBody.setAttribute('stroke', color);
    ghost.style.opacity = (0.18 + 0.04 * Math.sin(f / 20)).toFixed(3);

    const currentYear = Math.round(startYear + progress * 220);
    year.textContent = String(currentYear); year.style.color = color;
    const entry = easeOut(clamp(local / 8, 0, 1));
    value.textContent = formatValue(data[visible - 1] * 1e8) + UNITS[seg];
    value.style.transform = 'translateY(' + ((1 - entry) * 40).toFixed(2) + 'px)';
    value.style.opacity = entry.toFixed(3);
    source.innerHTML = 'Source: <b style="color:' + color + '">Our World in Data</b> · synthetic series ' + (seg + 1) + ' · frame ' + f;

    shapes.forEach((shape, i) => {
      const x = (shape.x + f * shape.speed * 3) % 1080;
      const y = shape.y + 40 * Math.sin(f / 15 + shape.phase);
      shape.node.style.transform = 'translate(' + x.toFixed(2) + 'px,' + y.toFixed(2) + 'px) rotate(' + ((f * shape.speed * 4) % 360).toFixed(2) + 'deg)';
      shape.node.style.background = COLORS[(seg + i) % COLORS.length];
      shape.node.style.borderRadius = shape.round ? '50%' : '6px';
    });

    if (HEAVY) {
      conic.style.background = 'conic-gradient(from ' + ((f * 2) % 360) + 'deg, ' + color + ', #000, ' + COLORS[(seg + 2) % 6] + ', #000, ' + color + ')';
      blobs.forEach((blob, i) => {
        const r = mulberry32(500 + i);
        const bx = r() * 900 - 200 + 180 * Math.sin(f / (25 + i * 3) + i);
        const by = r() * 1700 - 200 + 220 * Math.cos(f / (30 + i * 2) + i);
        blob.style.transform = 'translate(' + bx.toFixed(2) + 'px,' + by.toFixed(2) + 'px) scale(' + (0.8 + 0.3 * Math.sin(f / 18 + i)).toFixed(3) + ')';
        blob.style.background = 'radial-gradient(circle, ' + COLORS[(i + seg) % 6] + ' 0%, transparent 70%)';
      });
      cards.forEach((card, i) => {
        const r = mulberry32(900 + i);
        const cx = r() * 960 - 60 + 60 * Math.sin(f / 22 + i);
        const cy = r() * 1800 + 50 * Math.cos(f / 27 + i);
        card.style.transform = 'translate(' + cx.toFixed(2) + 'px,' + cy.toFixed(2) + 'px) rotate(' + (12 * Math.sin(f / 35 + i)).toFixed(2) + 'deg)';
        card.style.background = 'linear-gradient(135deg, ' + COLORS[i % 6] + '55, #ffffff10)';
        card.style.boxShadow = '0 20px 60px ' + COLORS[i % 6] + '88, 0 4px 12px rgba(0,0,0,0.6)';
        card.style.filter = i % 3 === 0 ? 'blur(' + (4 + 3 * Math.sin(f / 10 + i)).toFixed(2) + 'px)' : 'none';
      });
      title.style.textShadow = '0 0 30px ' + color + ', 0 0 70px ' + color;
      value.style.textShadow = '0 0 40px ' + color + 'aa, 0 10px 30px #000';
      // Seeded grain: a new pattern per frame, identical for the same frame.
      const rand = mulberry32(7000 + f);
      const img = grainCtx.createImageData(540, 960);
      const px = img.data;
      for (let i = 0; i < px.length; i += 4) { const g = (rand() * 255) | 0; px[i] = g; px[i + 1] = g; px[i + 2] = g; px[i + 3] = 255; }
      grainCtx.putImageData(img, 0, 0);
    }
    return f;
  }

  const fontFiles = [['CFBlack', 'seguibl.ttf'], ['CFBold', 'segoeuib.ttf'], ['CFRegular', 'segoeui.ttf'], ['CFMono', 'consola.ttf']];
  const ready = (async () => {
    // A missing local font fails ready instead of falling back silently (§6.3 "Assets e fontes").
    for (const [family, file] of fontFiles) {
      const face = new FontFace(family, 'url(' + FONT_DIR + file + ')');
      await face.load();
      document.fonts.add(face);
    }
    await document.fonts.ready;
    seekSync(0);
  })();

  window.__clipforge = {
    ready,
    fps: FPS,
    durationFrames: DURATION,
    scene: HEAVY ? 'heavy' : 'typical',
    // Synchronous DOM writes; the frame is stable once the promise resolves.
    seek(frame) { return Promise.resolve(seekSync(frame)); },
    // Text regions used by the legibility (SSIM) comparison, in CSS pixels.
    cropRects() {
      return [...document.querySelectorAll('[data-crop]')].map(node => {
        const r = node.getBoundingClientRect();
        const x = Math.max(0, Math.floor(r.left) - 6), y = Math.max(0, Math.floor(r.top) - 6);
        const w = Math.min(1080 - x, Math.ceil(r.width) + 12), h = Math.min(1920 - y, Math.ceil(r.height) + 12);
        return { id: node.getAttribute('data-crop'), x: x - (x % 2), y: y - (y % 2), w: w - (w % 2), h: h - (h % 2) };
      }).filter(rect => rect.w >= 16 && rect.h >= 16);
    },
  };
})();
