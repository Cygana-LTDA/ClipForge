// Scene: pending items card (extracted from Cygana "Aguardando aprovação", lote 30/11). Rows enter
// at their marks with an age that keeps counting ("parado há 52 h"); the lock snaps shut and the card
// shakes on the `lock` mark.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;

  NS.pending = function (root, data, opts) {
    const o = NS.opts(opts, { x: 40, y: 300, width: 460 });
    const d = data || {}, items = d.items || [];
    const label = d.label || '{n} h', rate = num(d.rate) ? d.rate : 6;
    const html = `<div class="scn-card">
      <div class="scn-head">${NS.icon.clock()}<b style="font-size:calc(24px*var(--scnText,1))">${txt(d.title)}</b>
        ${d.lock === false ? '' : '<svg class="scn-pd-lock" style="margin-left:auto" width="40" height="40" viewBox="0 0 24 24"><path class="scn-pd-arc" d="M7.5 11V8a4.5 4.5 0 0 1 9 0v3" stroke="var(--scnInk,#fff)" stroke-width="2.4" fill="none"/><rect x="5" y="11" width="14" height="10" rx="2.5" fill="var(--problem)"/></svg>'}</div>
      ${items.map(it => `<div class="scn-pd-row"><div><div class="scn-pd-n">${txt(it.title)}</div><div class="scn-pd-s">${txt(it.sub)}</div></div><div class="scn-pd-h"></div></div>`).join('')}
      <div class="scn-foot">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'pending', html, o);
    const rows = [...el.querySelectorAll('.scn-pd-row')], ages = [...el.querySelectorAll('.scn-pd-h')];
    const lock = el.querySelector('.scn-pd-lock'), arc = el.querySelector('.scn-pd-arc');

    // marks: in, dock, out, alpha + items [t per row], lock (snap + shake)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (num(m.lock) && !num(m.shake)) m.shake = m.lock;   // the card shakes when the lock snaps
      if (!NS.place(t, el, o, m)) return;
      const ti = m.items || [];
      NS.beat(el, t, ti.slice(0, rows.length).concat([m.lock]));
      rows.forEach((r, i) => {
        const t0 = ti[i];
        if (!num(t0)) { S(r, 0); ages[i].textContent = ''; return; }
        const b = P(t, t0, .22); S(r, clamp(b * 3), (1 - eOut(b)) * -40, 0, 1);
        const h = (num(items[i].hours) ? items[i].hours : 0) + Math.floor(Math.max(0, t - t0) * rate);
        ages[i].innerHTML = label.replace('{n}', String(h));
      });
      if (lock) {
        const lp = num(m.lock) ? P(t, m.lock, .18) : 0;
        arc.setAttribute('transform', `translate(0,${lerp(-3, 0, eOut(lp))})`);
        lock.style.transform = `scale(${num(m.lock) && t >= m.lock ? lerp(1.35, 1, eBack(lp)) : 1})`;
      }
    }
    return { el, render };
  };
})();
