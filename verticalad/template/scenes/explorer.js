// Scene: file explorer where one file vanishes (extracted from Pixel "Você já testou seu backup?",
// lote 30/11). The lost row blinks, dissolves into pixels and fades with a blur; an error toast
// pops below the window.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;
  const TYPE = {
    folder: ['#D9A520'], xls: ['#1D6F42', 'X'], doc: ['#2B5797', 'W'], pdf: ['#B3261E', 'P'], file: ['#4A4A52', '·'],
  };
  // The usual colour and letter of each file type; a file's own `color` and `letter` replace them.
  function fileIcon(f) {
    const [color, letter] = TYPE[f.type] || TYPE.file, bg = f.color || color;
    return f.type === 'folder'
      ? `<div style="width:50px;height:40px;border-radius:calc(6px*var(--scnCorner,1));background:${bg};position:relative;flex:none"><div style="position:absolute;left:0;top:-7px;width:22px;height:10px;border-radius:calc(4px*var(--scnCorner,1)) calc(4px*var(--scnCorner,1)) 0 0;background:${bg}"></div></div>`
      : `<div class="scn-ex-doc" style="background:${bg}">${f.letter === undefined ? letter : txt(f.letter)}</div>`;
  }
  // deterministic pseudo-random (same as engine.js rnd), so the dissolve is identical in every worker
  const rnd = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const TILES = 6;

  NS.explorer = function (root, data, opts) {
    const o = NS.opts(opts, { x: 90, y: 540, width: 900 });
    const d = data || {}, files = d.files || [];
    const lostI = files.findIndex(f => f.lost);
    const tiles = Array.from({ length: TILES * TILES }, (_, i) => `<i class="scn-ex-px" style="left:${(i % TILES) * 9}px;top:${Math.floor(i / TILES) * 10}px"></i>`).join('');
    const html = `<div class="scn-card">
      <div class="scn-ex-bar"><i></i><i></i><i></i><span style="margin-left:12px">${txt(d.title)}</span></div>
      ${files.map(f => `<div class="scn-ex-row">${fileIcon(f)}<span>${txt(f.name)}</span><span class="scn-ex-meta">${txt(f.meta)}</span></div>`).join('')}
      <div class="scn-foot">${txt(d.footnote)}</div>
      <div class="scn-abs scn-ex-pxwrap">${lostI >= 0 ? tiles : ''}</div></div>`;
    const el = NS.mount(root, 'explorer', html, o);
    const pxWrap = el.querySelector('.scn-ex-pxwrap');
    const rows = [...el.querySelectorAll('.scn-ex-row')], px = [...el.querySelectorAll('.scn-ex-px')];
    const toast = d.toast ? NS.mount(root, 'toast', `${NS.icon.error()}<span>${txt(d.toast)}</span>`, { colors: o.colors }) : null;
    if (toast) toast.classList.add('scn-ex-toast');

    // marks: in, dock, out, alpha + lost (the file vanishes; it blinks .45 s before), toast,
    // toastOut (default: out)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      const vis = NS.place(t, el, o, m);
      if (toast) {
        const tOut = num(m.toastOut) ? m.toastOut : (num(m.out) ? m.out - .1 : null);
        if (vis && num(m.toast)) {
          // under the window, centred on it (the window scales/moves with dock, the toast follows)
          const c = popWin(t, m.toast, num(tOut) ? tOut : 1e9, .25, .2, 30);
          const r = el.getBoundingClientRect(), w = toast.offsetWidth;
          S(toast, c.o, (num(o.toastX) ? o.toastX : r.left + r.width / 2 - w / 2), (num(o.toastY) ? o.toastY : r.bottom + 40) + c.y, c.s);
        } else S(toast, 0);
      }
      if (!vis || lostI < 0) return;
      const row = rows[lostI], tl = num(m.lost) ? m.lost : null;
      const lost = tl !== null ? P(t, tl, .25) : 0;
      const blink = tl !== null && t >= tl - .45 && t < tl ? (Math.floor(t * 12) % 2 ? .35 : 1) : 1;
      row.style.opacity = (1 - lost) * blink;
      row.style.background = tl !== null && t >= tl - .45 ? `rgba(var(--problemRgb),${.25 * (1 - lost)})` : 'transparent';
      row.style.filter = lost > 0 ? `blur(${lost * 6}px)` : 'none';
      // the dissolve tiles sit outside the row (which fades and blurs), over its file icon
      pxWrap.style.left = (row.offsetLeft + 21) + 'px'; pxWrap.style.top = (row.offsetTop + row.offsetHeight / 2 - 30) + 'px';
      px.forEach((p, i) => {
        const pp = tl !== null ? P(t, tl - .1 + rnd(i * 7.3) * .3, .25) : 0;
        p.style.opacity = pp > 0 && pp < 1 ? Math.sin(pp * Math.PI) : 0;
        p.style.transform = `translate(${(rnd(i) - .5) * 40 * pp}px,${-pp * 30}px)`;
        p.style.background = i % 3 ? 'var(--scnInk,#fff)' : 'var(--problem)';
      });
    }
    return { el, render };
  };
})();
