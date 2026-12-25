// Scene: order lane / pipeline (extracted from Cygana "Antes de automatizar...", lote 30/11).
// Items travel from the start to the end node and are counted; an exception item stops before the
// end, shakes, and the line breaks (dashed problem colour + "!"). Card is 640x400.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;
  const X0 = 70, X_END = 370, X_STUCK = 190, Y = 136;

  NS.lane = function (root, data, opts) {
    const o = NS.opts(opts, { x: 40, y: 280, scale: .72 });
    const d = data || {}, items = d.items || [];
    const html = `<div class="scn-card scn-lane-card">
      <div class="scn-head"><b class="scn-title" style="font-size:calc(28px*var(--scnText,1))">${txt(d.title)}</b>${d.tag ? `<span class="scn-pill">${txt(d.tag)}</span>` : ''}</div>
      <div class="scn-abs" style="left:24px;top:146px;width:46px;height:46px;border-radius:var(--scnDisc,50%);border:calc(3px*var(--scnLine,1)) solid rgba(var(--scnInkRgb,255,255,255),.5)"></div>
      <div class="scn-abs" style="left:14px;top:200px;font-size:calc(15px*var(--scnText,1));font-weight:700;color:rgba(var(--scnInkRgb,255,255,255),.55)">${txt(d.startLabel)}</div>
      <div class="scn-abs" style="left:70px;top:167px;width:450px;height:5px;border-radius:calc(3px*var(--scnCorner,1));background:rgba(var(--scnInkRgb,255,255,255),.28)"></div>
      <div class="scn-abs scn-lane-broken" style="left:330px;top:167px;width:190px;height:5px;background:repeating-linear-gradient(90deg,var(--problem) 0 14px,transparent 14px 26px)"></div>
      <div class="scn-abs scn-lane-gap">${d.mark === undefined ? '!' : txt(d.mark)}</div>
      <div class="scn-node" style="left:520px;top:120px;width:100px;height:100px;flex-direction:column;gap:2px"><span style="font-size:calc(15px*var(--scnText,1));color:rgba(var(--scnInkRgb,255,255,255),.6)">${txt(d.endLabel)}</span><span class="scn-lane-count" style="font-size:calc(34px*var(--scnText,1))"></span></div>
      ${items.map(it => `<div class="scn-lane-item${it.exception ? ' x' : ''}"><b>${txt(it.label)}</b><span>${txt(it.sub)}</span></div>`).join('')}
      <div class="scn-foot scn-abs" style="left:0;bottom:0">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'lane', html, o);
    const itemEls = [...el.querySelectorAll('.scn-lane-item')];
    const gap = el.querySelector('.scn-lane-gap'), broken = el.querySelector('.scn-lane-broken'), count = el.querySelector('.scn-lane-count');

    // marks: in, dock, out, alpha + pass: [[item, t0, t1], ...] (travels and is counted at t1),
    // stuck: [[item, at, stop, leave?], ...] (travels to the gap by stop, shakes, leaves at leave)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const pass = m.pass || [], stuck = m.stuck || [];
      const shown = new Set();
      let isStuck = 0;
      pass.forEach(([i, t0, t1]) => {
        const e = itemEls[i];
        if (!e || t < t0 - 0.001 || t > t1 + .25) return;
        const k = eIO(P(t, t0, t1 - t0)), a = clamp((t - t0) / .15), out = P(t, t1, .25);
        S(e, a * (1 - out), lerp(X0, X_END, k) + out * 60, Y, lerp(1, .8, out)); shown.add(i);
      });
      stuck.forEach(([i, at, stop, leave]) => {
        const e = itemEls[i];
        if (!e || shown.has(i) || t < at - 0.001 || (num(leave) && t > leave + .3)) return;
        const k = eOut(P(t, at, stop - at + .1)), out = num(leave) ? P(t, leave, .3) : 0;
        const sh = t > stop + .1 && t < stop + .45 ? Math.sin(t * 70) * 6 * (1 - P(t, stop + .1, .35)) : 0;
        S(e, clamp((t - at) / .15) * (1 - out), lerp(X0, X_STUCK, k) + sh, Y - out * 60, 1); shown.add(i);
        if (t >= stop + .15) isStuck = Math.max(isStuck, 1 - out);
      });
      itemEls.forEach((e, i) => { if (!shown.has(i)) S(e, 0); });
      const pulse = isStuck ? Math.sin(Math.max(0, t) * 8) * .08 : 0;
      S(gap, isStuck, 0, 0, isStuck ? 1 + pulse : .6);
      S(broken, isStuck);
      count.textContent = String((num(d.count) ? d.count : 0) + pass.filter(([, , t1]) => t >= t1).length);
    }
    return { el, render };
  };
})();
