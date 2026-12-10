// scenes.fitSafe (edit.json, opt-in, 2026-12-10): the Scenes cards placed by Scenes.place stay in
// the safe area of the edit's destinations. IRISAC «O desconto das duas» (09/12): the panel card
// took three preview rounds (button columns of TikTok and Shorts, then +40 px into TikTok's left
// margin) before x 120 and width 640 passed.
//
// A page script kept out of template/ on purpose: build.py copies the template into every overlay
// (and the frames receipt hashes that folder), so a template file would touch every video. Only
// when the edit asks does the overlay stage copy this file next to safe.js (window.SAFE = {w, h,
// zones: the covered rectangles of the destinations, zones.py}) and load both after the scene
// library; every other overlay stays byte for byte.
//
// Rule (the same as zones.free_box, which the preview prints): the card's resting box (opts x, y,
// scale, and the intro position when there is one) is moved below the top band and above the
// bottom band, and shrunk when it is taller than the space between them; then, in its height band,
// moved into the free interval left by the side zones and action columns (the one it overlaps
// most) and shrunk when it is wider. The entry and exit animations run around the fitted position.
// opts.fitSafe = false keeps one card where it is; data-safe="ignore" cards are never moved. Only
// the card's own layout box counts (offsetWidth x offsetHeight, transform-origin 0 0 as .scn).
(function () {
  'use strict';
  const NS = window.Scenes, SAFE = window.SAFE;
  if (!NS || !SAFE || NS.place.fitSafe) return;
  const W = SAFE.w || 1080, H = SAFE.h || 1920, Z = SAFE.zones || [];
  const full = z => z[0] <= 0 && z[2] >= W;
  const TOP = Math.max(0, ...Z.filter(z => full(z) && z[1] <= 0).map(z => z[3]));
  const BOTTOM = Math.min(H, ...Z.filter(z => full(z) && z[3] >= H).map(z => z[1]));

  // [x0, x1] free in the band y0..y1, the interval that overlaps bx0..bx1 most (then the widest)
  function freeX(y0, y1, bx0, bx1) {
    const blocked = Z.filter(z => !full(z) && z[1] < y1 && z[3] > y0).map(z => [z[0], z[2]]).sort((a, b) => a[0] - b[0]);
    const free = [];
    let cur = 0;
    for (const [a, b] of blocked) { if (a > cur) free.push([cur, a]); cur = Math.max(cur, b); }
    if (cur < W) free.push([cur, W]);
    let best = [0, W], score = -Infinity;
    for (const f of free) {
      const s = [Math.min(f[1], bx1) - Math.max(f[0], bx0), f[1] - f[0]];
      if (s[0] > score || (s[0] === score && f[1] - f[0] > best[1] - best[0])) { score = s[0]; best = f; }
    }
    return best;
  }

  // Page box (x, y, x + w*s, y + h*s) -> {x, y, s} inside the free area of its height.
  NS.fitBox = function (x, y, s, w, h) {
    if (!(w > 0 && h > 0 && s > 0)) return { x, y, s };
    if (h * s > BOTTOM - TOP) s = (BOTTOM - TOP) / h;
    y = Math.min(Math.max(y, TOP), BOTTOM - h * s);
    const f = freeX(y, y + h * s, x, x + w * s);
    if (w * s > f[1] - f[0]) s = (f[1] - f[0]) / w;           // y stays: the band only gets shorter
    x = Math.min(Math.max(x, f[0]), f[1] - w * s);
    return { x, y, s };
  };

  const place = NS.place;
  NS.place = function (t, el, o, m) {
    if (o.fitSafe === false || el.closest('[data-safe="ignore"]')) return place(t, el, o, m);
    const w = el.offsetWidth, h = el.offsetHeight;
    const p = el.offsetParent ? el.offsetParent.getBoundingClientRect() : { left: 0, top: 0 };
    const bx = p.left + el.offsetLeft, by = p.top + el.offsetTop;
    const fit = (x, y, s) => { const r = NS.fitBox(bx + x, by + y, s, w, h); return { x: r.x - bx, y: r.y - by, scale: r.s }; };
    const x = o.x || 0, y = o.y || 0, s = o.scale || 1;
    const o2 = Object.assign({}, o, fit(x, y, s));
    if (o.intro) {
      const i = o.intro;
      o2.intro = Object.assign({}, i, fit(i.x !== undefined ? i.x : x, i.y !== undefined ? i.y : y, i.scale !== undefined ? i.scale : s));
    }
    return place(t, el, o2, m);
  };
  NS.place.fitSafe = true;
})();
