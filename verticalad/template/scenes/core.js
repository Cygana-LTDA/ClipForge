// Scene library core (item 3): reusable, data-driven interface scenes for the vertical-ad UI layer.
// Loaded by overlay.html after engine.js (uses $, S, P, lerp, clamp, eOut, eIO, eBack, popWin) and
// before the video's timeline.js. Catalogue and usage: references/scenes.md.
//
// Contract every scene follows:
// - `Scenes.<name>(root, data, opts)` builds its DOM only when called, so a video that does not use
//   a scene pays nothing and old timelines render exactly as before. Texts come from `data` (the
//   video's CONTENT); the library holds no client text.
// - It returns `{el, render(t, marks)}`. render is a pure function of t and of the marks (output
//   seconds, usually word('R1','x') anchors): every property a scene animates is written on every
//   visible frame, because frames are rendered out of order by several processes. No CSS
//   transitions, timers or state carried between frames.
// - Only one global is exported (`Scenes`) and every class is prefixed `scn-`, so timelines written
//   by hand before the library (lote 30/11) can never collide with it.
(function () {
  'use strict';
  const NS = window.Scenes = window.Scenes || {};

  // Default mount point: a transparent layer created on first use, placed where overlay.html has
  // its <!--SCENE--> marker (just before the CTA card), so the CTA, end card, cursor, caption and
  // glitch stay on top of every scene.
  function layer() {
    let l = document.getElementById('scnLayer');
    if (!l) {
      l = document.createElement('div');
      l.id = 'scnLayer'; l.className = 'scn-layer';
      const stage = document.getElementById('stage') || document.body, cta = document.getElementById('cta');
      if (cta && cta.parentNode === stage) stage.insertBefore(l, cta); else stage.appendChild(l);
    }
    return l;
  }
  NS.root = function (r) {
    if (r == null) return layer();
    if (typeof r === 'string') {
      const el = document.getElementById(r.replace(/^#/, ''));
      if (!el) throw new Error(`Scenes: root "${r}" not found`);
      return el;
    }
    return r;
  };

  // Text from data is inserted as HTML on purpose (CONTENT strings carry <b>/<span class="hl-accent">
  // like the template's data-k fields). Missing values become empty strings, never "undefined".
  NS.txt = v => (v === undefined || v === null) ? '' : String(v);

  // The brand's symbol in a card header, or '' without one (`logo: false`). `logo: "<key>"` is another logo of the
  // kit, for a light card where the white symbol disappears; build.py copies them all to logos/. A key the kit lacks
  // stops the render: an <img> that fails would only leave a hole in the video.
  NS.logo = function (v, width) {
    if (v === false) return '';
    if (typeof v !== 'string') return `<img src="logo-symbol.svg" style="width:${width}px">`;
    if (!/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(v) || v === 'onDark') throw new Error(`Scenes: logo must be the name of a logo of the brand kit, got "${v}"`);
    return `<img src="logos/${v}.svg" style="width:${width}px" onerror="throw new Error('Scenes: the brand kit has no logo ${v}')">`;
  };

  NS.opts = function (opts, defaults) { return Object.assign({ exit: 'left' }, defaults || {}, opts || {}); };

  // Colours the video picks: `opts.colors` paints one scene, `Scenes.colors({...})` at the top of
  // timeline.js paints the whole page. One mechanism for every scene: each name becomes --<name> (a
  // brand colour) or --scn<Name> (the rest) plus its Rgb triplet, and a name nobody picked keeps the
  // fallback written where it is used, the look of the videos already approved. problemInk writes
  // both: the kit's --problemInk never reached the pieces that had a fixed ink, and reading it there
  // now would repaint those videos.
  const BRAND_COLORS = ['accent', 'accentDeep', 'accentHi', 'accentLight', 'problem', 'problemInk', 'bg'];
  const SCENE_COLORS = ['ink', 'card', 'surface', 'accentInk', 'problemInk', 'ok', 'light', 'lightInk', 'avatarInk', 'glitch'];
  NS.colors = function (map, el) {
    const style = (el || document.documentElement).style;
    for (const [name, value] of Object.entries(map || {})) {
      const vars = [BRAND_COLORS.includes(name) && name, SCENE_COLORS.includes(name) && 'scn' + name[0].toUpperCase() + name.slice(1)].filter(Boolean);
      if (!vars.length) throw new Error(`Scenes.colors: unknown colour "${name}"; use ${[...new Set([...BRAND_COLORS, ...SCENE_COLORS])].join(', ')}`);
      if (!/^#[0-9a-f]{6}$/i.test(value)) throw new Error(`Scenes.colors: ${name} must be #RRGGBB, got "${value}"`);
      const rgb = [1, 3, 5].map(i => parseInt(value.slice(i, i + 2), 16)).join(',');
      vars.forEach(v => { style.setProperty('--' + v, value); style.setProperty(`--${v}Rgb`, rgb); });
    }
  };

  // Shapes the video picks, the same few for every scene: `opts.shape` for one of them; the whole video is `scenes.shape`
  // in edit.json, which build.py writes in brand.css. Each multiplies what the style sheet draws (1 is today's look), but
  // `discs`, the round pieces (avatars, numbers, window dots): "square" gives them corners.
  const SCENE_SHAPE = ['text', 'corners', 'lines', 'shadow', 'discs'];
  const SHAPE_VAR = { text: 'scnText', corners: 'scnCorner', lines: 'scnLine', shadow: 'scnShadow', discs: 'scnDisc' };
  NS.DISCS = { round: '50%', square: 'calc(10px*var(--scnCorner,1))' };
  NS.shape = function (map, el) {
    const style = (el || document.documentElement).style;
    for (const [name, value] of Object.entries(map || {})) {
      if (!SCENE_SHAPE.includes(name)) throw new Error(`Scenes.shape: unknown field "${name}"; use ${SCENE_SHAPE.join(', ')}`);
      const css = name === 'discs' ? NS.DISCS[value] : NS.num(value) && value >= (name === 'text' ? .1 : 0) && value <= 10 ? String(value) : null;
      if (!css) throw new Error(`Scenes.shape: ${name} must be ${name === 'discs' ? '"round" or "square"' : `a number from ${name === 'text' ? .1 : 0} to 10`}, got "${value}"`);
      style.setProperty('--' + SHAPE_VAR[name], css);
    }
  };

  // Creates the scene root (absolute, top-left origin, hidden until its first render).
  NS.mount = function (root, name, html, o) {
    const el = document.createElement('div');
    el.className = `scn scn-${name}` + (o.className ? ' ' + o.className : '');
    if (o.width) el.style.width = o.width + 'px';
    el.innerHTML = html;
    el.style.opacity = 0; el.style.visibility = 'hidden';
    NS.colors(o.colors, el);
    NS.shape(o.shape, el);
    NS.root(root).appendChild(el);
    if (o.slot) reserve(el, name, o);
    return el;
  };

  // Marks given at creation (opts.marks) are defaults; marks passed to render(t, marks) win.
  NS.marks = (o, m) => Object.assign({}, o.marks || {}, m || {});
  const num = x => typeof x === 'number' && isFinite(x);
  NS.num = num;

  // Slots (opts.slot, opt-in): scenes that take turns in the same place. A scene leaves on its own
  // `out` without knowing the next one, so at a cut the two overlapped for up to EXIT seconds; in a
  // slot the exit ends when the next scene of that slot enters. The windows are read once, from
  // opts.marks, when the scene is created: render(t) stays a pure function of t whatever frame a
  // worker draws first, which marks seen only during render could not give.
  const EXIT = .35, MIN_EXIT = .12, slots = {};
  function reserve(el, name, o) {
    const m = o.marks || {}, tin = num(m.in) ? m.in : -Infinity, tout = num(m.out) ? m.out : Infinity;
    if (!num(m.in) && !num(m.out)) throw new Error(`Scenes.${name}: slot "${o.slot}" needs the in/out marks in opts.marks`);
    const list = slots[o.slot] = slots[o.slot] || [];
    if (list.some(w => w.tin === tin)) throw new Error(`Scenes.${name}: two scenes of slot "${o.slot}" enter at the same time`);
    list.push({ el, tin, tout });
  }
  // {start, dur} of the exit, or null when the scene stays. Without a slot: the scene's own `out`.
  // In a slot a scene with no `out` leaves for the next one, and an exit that would begin too late
  // begins MIN_EXIT before the end instead of turning into a hard cut.
  NS.leave = function (el, o, m, dur) {
    const tout = num(m.out) ? m.out : null;
    if (!o.slot) return tout === null ? null : { start: tout, dur };
    const own = slots[o.slot].find(w => w.el === el);
    if ((num(m.in) ? m.in : -Infinity) !== own.tin || (tout === null ? Infinity : tout) !== own.tout)
      throw new Error(`Scenes: slot "${o.slot}" scenes take in/out from opts.marks, not from render(t, marks)`);
    const next = Math.min(...slots[o.slot].filter(w => w.tin > own.tin).map(w => w.tin));
    const end = Math.min(own.tout + dur, next);
    if (end === Infinity) return null;
    if (end === own.tout + dur) return { start: own.tout, dur };
    const start = Math.max(own.tin, Math.min(Math.max(own.tout, end - dur), end - MIN_EXIT));
    return { start, dur: end - start };
  };

  // Placement shared by all card scenes. Returns false when the scene is hidden at t (callers skip
  // their inner updates; the next visible frame rewrites everything).
  //   opts: x, y, scale (column position), intro {x, y, scale, push} (optional big intro position),
  //         exit 'left' | 'right' | 'fade' | 'none', slot (NS.leave above).
  //   marks: in (pop-in; absent = visible from frame 0, e.g. on the cover), dock (intro -> column),
  //          out (exit), alpha (opacity multiplier, e.g. dimming under the logo flash),
  //          shake (horizontal shake for .35 s, e.g. when something locks or fails).
  NS.place = function (t, el, o, m) {
    const tin = num(m.in) ? m.in : null, lv = NS.leave(el, o, m, EXIT), tout = lv && lv.start;
    if ((tin !== null && t < tin) || (lv && t > tout + lv.dur)) { S(el, 0); return false; }
    let x = o.x || 0, y = o.y || 0, s = o.scale || 1;
    if (o.intro) {
      const k = num(m.dock) ? eIO(P(t, m.dock, .45)) : 0;
      const push = lerp(1, 1 + (o.intro.push || 0), num(m.dock) ? eIO(P(t, 0, m.dock)) : 0);
      const ix = o.intro.x !== undefined ? o.intro.x : x, iy = o.intro.y !== undefined ? o.intro.y : y;
      const is = (o.intro.scale !== undefined ? o.intro.scale : s) * push;
      x = lerp(ix, x, k); y = lerp(iy, y, k); s = lerp(is, s, k);
    }
    let op = 1;
    if (tin !== null) {
      const a = P(t, tin, .3);
      op = clamp(a * 3); y += (1 - eOut(a)) * 40; s *= lerp(.9, 1, eBack(a));
    }
    if (tout !== null) {
      const ex = eIO(P(t, tout, lv.dur));
      if (o.exit === 'left') x -= ex * (x + el.offsetWidth * s + 60);
      else if (o.exit === 'right') x += ex * (1080 - x + 60);
      if (o.exit !== 'none') op *= 1 - ex;
      else if (t > tout) op = 0;
    }
    if (num(m.shake) && t > m.shake && t < m.shake + .35) x += Math.sin(t * 80) * 9 * (1 - P(t, m.shake, .35));
    if (num(m.alpha)) op *= m.alpha;
    S(el, op, x, y, s);
    return op > 0.001;
  };

  // Beats (2026-12-10): the number of inner marks already reached at t (a message, its typing
  // dots, a checked item, a step), written as data-beat on the scene root. renderer/probe.js adds
  // it to the unit's text hash, so the rhythm check of review.py counts a change INSIDE a card as
  // a visual event (IRISAC 09/12: typing dots in the panel still left "4.5 s sem evento visual").
  // Pure function of t like the rest of render; it paints nothing.
  NS.beat = function (el, t, times) {
    el.dataset.beat = String((times || []).filter(x => num(x) && t >= x).length);
  };

  // Small pop for an inner element that appears at t0 (and optionally leaves at t1).
  NS.pop = function (el, t, t0, t1, dy = 20) {
    if (!num(t0)) { S(el, 0); return 0; }
    const c = popWin(t, t0, num(t1) ? t1 : 1e9, .26, .2, dy);
    S(el, c.o, 0, c.y, c.s);
    return c.o;
  };

  // Icons shared by several scenes (stroke/fill follow currentColor unless a colour is given).
  NS.icon = {
    check: (c = 'currentColor', w = 26) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24"><path d="M4 12.5l5 5L20 6.5" stroke="${c}" stroke-width="3.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    alert: (c = 'var(--problem)', w = 30) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24"><path d="M12 3L2 20h20z" fill="${c}"/><path d="M12 9v5" stroke="var(--scnProblemInk,#111)" stroke-width="2.6" stroke-linecap="round"/><circle cx="12" cy="17" r="1.4" fill="var(--scnProblemInk,#111)"/></svg>`,
    clock: (c = 'var(--problem)', w = 30) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="${c}" stroke-width="2.6"/><path d="M12 6.5v5.8l3.8 2.2" stroke="${c}" stroke-width="2.6" fill="none" stroke-linecap="round"/></svg>`,
    error: (c = 'currentColor', w = 30) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="${c}" stroke-width="2.4"/><path d="M12 6.5v7M12 16.6v.6" stroke="${c}" stroke-width="2.6" stroke-linecap="round"/></svg>`,
    thermo: (c = 'currentColor') => `<svg width="26" height="30" viewBox="0 0 24 28"><path d="M9 3a3 3 0 0 1 6 0v12.5a5.5 5.5 0 1 1-6 0z" fill="none" stroke="${c}" stroke-width="2.4"/><circle cx="12" cy="20.5" r="3" fill="${c}"/><path d="M12 9v11" stroke="${c}" stroke-width="2.4"/></svg>`,
    x: (c = 'currentColor', w = 26) => `<svg width="${w}" height="${w}" viewBox="0 0 24 24"><path d="M5 5l14 14M19 5L5 19" stroke="${c}" stroke-width="3.6" stroke-linecap="round"/></svg>`,
  };
  NS.iconHtml = v => (typeof v === 'string' && NS.icon[v]) ? NS.icon[v]() : NS.txt(v);

  // Chip: a single pill with icon + text, popped in and out (popWin). tone: problem | brand | light.
  NS.chip = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 1010 });
    const d = typeof data === 'string' ? { text: data } : (data || {});
    const el = NS.mount(root, 'chip', `${d.icon ? NS.iconHtml(d.icon) : ''}<span>${NS.txt(d.text)}</span>`, o);
    el.classList.add('scn-tone-' + (d.tone || 'problem'));
    el.style.left = o.x + 'px'; el.style.top = o.y + 'px';
    return {
      el, render(t, marks) {
        const m = NS.marks(o, marks);
        if (!num(m.in)) { S(el, 0); return; }
        const lv = NS.leave(el, o, m, .2), c = popWin(t, m.in, lv ? lv.start : 1e9, .26, lv ? lv.dur : .2, 24);
        S(el, c.o * (num(m.alpha) ? m.alpha : 1), 0, c.y, c.s);
      },
    };
  };
})();
