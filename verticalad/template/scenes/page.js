// Site page under the overlay (2026-12-10, from the Cygana react «site feito por IA», frentes A and
// B of 07/12): outlines, seals and labels pinned to a website that scrolls in the plate, read from
// the <id>.scroll.json that renderer/site.cjs writes next to the video (scrollY of every frame,
// target boxes, text boxes, fixed header). The edit hands it to the page with overlay.data, under
// the id of the source that shows the site; build.py writes window.DATA (the files) and
// window.DATA_TAKES (for each take showing a page: page name, the take's frame and zoom).
// Timelines no longer copy scroll keys nor the easing (frente A spent iterations on a SCROLL table
// that slipped whenever a spec changed).
//
//   Scenes.page.at(take, x, y[, t, {pinned}]) -> {x, y, s, on, sy}: output px of the page point
//     (page px CSS, viewport 360 wide) at output time t (default: the frame being rendered); s = output
//     px per page px; on = the take is on screen at t; sy = the page scrollY. window.pageAt is the same.
//   Scenes.page.box(take, target, t) -> {x, y, w, h, on}: a target of the scroll.json by name, or a
//     page box [x, y, w, h], in output px.
//   Scenes.page.text(take, t) -> [[x0, y0, x1, y1]]: output boxes of the site's text and icons on screen.
//   Scenes.page.header(take) -> output y below the page's fixed/sticky header (0 without one).
//   Scenes.page.scrollY(take, t), Scenes.page.data(take): the raw values.
// Everything is a pure function of t (memoized per frame), like every scene.
(function () {
  'use strict';
  const NS = window.Scenes = window.Scenes || {};
  const now = t => (typeof t === 'number' ? t : (typeof window.cfTime === 'number' ? window.cfTime : 0));
  const takeOf = id => {
    const k = (window.TIMING && TIMING.takes || []).find(x => x.id === id);
    if (!k) throw new Error(`Scenes.page: unknown take ${id}`);
    return k;
  };

  function info(take) {
    const T = (window.DATA_TAKES || {})[take];
    if (T) return T;
    const k = takeOf(take), src = k.picture ? k.picture.source : '<fonte>';
    throw new Error(`Scenes.page: take ${take} shows no page; add "overlay": {"data": {"${src}": "<id>.scroll.json"}} to edit.json`);
  }
  function data(take) { return window.DATA[info(take).page]; }

  // Second of the take's image source at output time t, and whether the take is on screen. Off the
  // take, the nearest frame of it (an element fading out after a cut keeps its last position).
  function sourceTime(take, t) {
    const k = takeOf(take), fps = TIMING.fps;
    const s = typeof srcTime === 'function' ? srcTime(t) : null;
    if (s && s.take === take) return { time: s.time, on: true };
    const tt = Math.min(Math.max(t, k.out), k.end - 1 / fps);
    const s2 = typeof srcTime === 'function' ? srcTime(tt) : null;
    if (s2 && s2.take === take) return { time: s2.time, on: false };
    return { time: k.src[0] + (tt - k.out), on: s === null && t >= k.out && t < k.end };   // timing.js before 2026-12-09
  }

  function frameAt(take, t) {
    const d = data(take), st = sourceTime(take, now(t));
    const f = Math.max(0, Math.min(d.frames - 1, Math.round(st.time * d.fps)));
    return { d, f, on: st.on, sy: d.scroll[f] };
  }

  // page px -> output px: the plate shows the page at 1080 px wide; then the take's frame
  // (build.take_video_filter: scale, crop) and zoom (punch-in around frame.face)
  function mapper(take, d) {
    const T = info(take), k = 1080 / d.viewport.width;
    let zx = 1, zy = 1, ox = 0, oy = 0;
    if (Math.abs(T.zoom - 1) > 1e-3) {
      zx = Math.round(1080 * T.zoom / 2) * 2 / 1080; zy = Math.round(1920 * T.zoom / 2) * 2 / 1920;
      ox = Math.trunc(T.face[0] * T.zoom - T.face[0]); oy = Math.trunc(T.face[1] * T.zoom - T.face[1]);
    }
    return {
      s: k * T.scale * zx,
      x: px => (px * k * T.scale - T.cropX) * zx - ox,
      y: py => (py * k * T.scale - T.cropY) * zy - oy,
    };
  }

  function at(take, x, y, t, opts) {
    const { d, on, sy } = frameAt(take, t), m = mapper(take, d);
    const py = opts && opts.pinned ? y : y - sy;
    return { x: m.x(x), y: m.y(py), s: m.s, on, sy };
  }

  function box(take, target, t) {
    let b = target, pinned = false;
    if (typeof target === 'string') {
      const d = data(take), tg = d.targets && d.targets[target];
      if (!tg) throw new Error(`Scenes.page: target "${target}" not in the scroll.json of take ${take} (spec targets: ${Object.keys(d.targets || {}).join(', ')})`);
      b = tg.box; pinned = !!tg.pinned;
    }
    const a = at(take, b[0], b[1], t, { pinned }), c = at(take, b[0] + b[2], b[1] + b[3], t, { pinned });
    return { x: a.x, y: a.y, w: c.x - a.x, h: c.y - a.y, on: a.on };
  }

  const textMemo = new Map();
  function text(take, t) {
    const { d, f } = frameAt(take, t), key = take + '@' + f;
    if (textMemo.has(key)) return textMemo.get(key);
    const m = mapper(take, d), sy = d.scroll[f], out = [];
    const add = (r, dy) => {
      const x0 = m.x(r[0]), y0 = m.y(r[1] - dy), x1 = m.x(r[0] + r[2]), y1 = m.y(r[1] + r[3] - dy);
      if (x1 > 0 && x0 < 1080 && y1 > 0 && y0 < 1920) out.push([x0, y0, x1, y1]);
    };
    for (const r of d.text || []) add(r, sy);
    for (const r of d.textFixed || []) add(r, 0);
    textMemo.set(key, out);
    return out;
  }

  function header(take) {
    const d = data(take), h = d.header ? d.header.height : 0;
    return h ? mapper(take, d).y(h) : 0;
  }

  NS.page = {
    at, box, text, header, data,
    scrollY: (take, t) => frameAt(take, t).sy,
  };
  window.pageAt = at;

  // ---------- Scenes.avoid(el, take, opts) -> {o, dx, dy, hit}
  // A seal or label that never covers the site's text (frente A: «SITE FICTÍCIO» hid only in free
  // windows of 0.8 s; frente B: it faded out while a word passed under it). For the take's frames:
  //   blocked = the element's box (+ margin) crosses a text box of the page, the band under the
  //             page's fixed header (opts.header !== false) or one of opts.rects (output boxes);
  //   o       = 0 on blocked frames, easing back to 1 over opts.fade s (0.15) around them, and 0 in
  //             free stretches shorter than opts.minOn s (0 = no minimum);
  //   dx, dy  = with opts.moves [[dx, dy], ...] (output px), the move with the most free frames over
  //             the whole take, chosen once per take (the element never jumps between positions).
  // opts.box [x, y, w, h] is the element's output box before the move (default: its layout box) and
  // opts.t the time (default: the frame being rendered). Outside the take: {o: 1, dx: 0, dy: 0}.
  // The timeline applies the result: S(seal, base * a.o, a.dx, a.dy).
  const blockMemo = new Map(), moveMemo = new Map();
  const cross = (a, b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1];

  function avoid(el, take, opts) {
    const o = Object.assign({ margin: 8, fade: 0.15, minOn: 0, moves: [[0, 0]], rects: [], header: true }, opts || {});
    const t = now(o.t), k = takeOf(take), fps = TIMING.fps;
    const f0 = Math.round(k.out * fps), f1 = Math.round(k.end * fps), F = Math.round(t * fps);
    if (F < f0 || F >= f1) return { o: 1, dx: 0, dy: 0, hit: false };
    const b = o.box || [el.offsetLeft, el.offsetTop, el.offsetWidth, el.offsetHeight];
    const hb = o.header ? header(take) : 0;
    const base = JSON.stringify([take, b, o.margin, o.rects, hb]);
    const blocked = (f, mv) => {
      if (f < f0 || f >= f1) return false;
      const key = base + '|' + f + '|' + mv;
      if (blockMemo.has(key)) return blockMemo.get(key);
      const r = [b[0] + mv[0] - o.margin, b[1] + mv[1] - o.margin, b[0] + mv[0] + b[2] + o.margin, b[1] + mv[1] + b[3] + o.margin];
      const hit = (hb > 0 && r[1] < hb) || o.rects.some(x => cross(r, x)) || text(take, f / fps).some(x => cross(r, x));
      blockMemo.set(key, hit);
      return hit;
    };
    const mkey = base + '|' + JSON.stringify(o.moves);
    let mv = moveMemo.get(mkey);
    if (!mv) {
      let best = -1;
      for (const m of o.moves) {
        let free = 0;
        for (let f = f0; f < f1; f++) if (!blocked(f, m)) free++;
        if (free > best) { best = free; mv = m; }
      }
      moveMemo.set(mkey, mv);
    }
    const res = a => ({ o: a, dx: mv[0], dy: mv[1], hit: a === 0 && blocked(F, mv) });
    if (blocked(F, mv)) return res(0);
    if (o.minOn > 0) {
      const need = Math.round(o.minOn * fps);
      let a = F, z = F;
      while (a - 1 >= f0 && !blocked(a - 1, mv) && F - a < need) a--;
      while (z + 1 < f1 && !blocked(z + 1, mv) && z - F < need) z++;
      if (z - a + 1 < need) return res(0);
    }
    const span = Math.max(1, Math.round(o.fade * fps));
    let d = span;
    for (let i = 1; i < span; i++) if (blocked(F - i, mv) || blocked(F + i, mv)) { d = i; break; }
    return res(eIO(clamp(d / span)));
  }
  NS.avoid = avoid;
})();
