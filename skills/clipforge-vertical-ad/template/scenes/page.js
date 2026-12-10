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
})();
