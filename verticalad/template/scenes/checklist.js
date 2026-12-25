// Scene: checklist card (extracted from Shiva Labs "Compare nas mesmas tarefas", lote 30/11).
// Boxes fill and tick at their marks; an optional badge chip pops under the card.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;

  NS.checklist = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 690, width: 500, tone: 'accent' });
    const d = data || {}, items = d.items || [];
    // ticks on the problem colour use the kit's optional problemInk (dark on a light pink); without it
    // currentColor is #fff, the historical tick, so kits without the key render unchanged
    const ink = o.tone === 'problem' ? ' style="color:var(--problemInk,#fff)"' : '';
    const html = `<div class="scn-card">
      ${d.title ? `<div style="padding:16px 20px 12px;font-size:calc(25px*var(--scnText,1));font-weight:600">${txt(d.title)}</div>` : ''}
      ${items.map(s => `<div class="scn-ck-row"><div class="scn-ck"${ink}>${NS.icon.check(o.tone === 'problem' ? 'currentColor' : 'var(--scnAccentInk,#fff)', 22)}</div><span>${txt(s)}</span></div>`).join('')}
      <div class="scn-foot">${txt(d.footnote)}</div></div>
      ${d.badge ? `<div class="scn-chip scn-tone-light scn-ck-badge" style="position:absolute;left:76px;top:100%;margin-top:16px;font-size:calc(24px*var(--scnText,1))">${NS.icon.check('var(--scnLightInk,#111)', 26)}<span>${txt(d.badge)}</span></div>` : ''}`;
    const el = NS.mount(root, 'checklist', html, o);
    const boxes = [...el.querySelectorAll('.scn-ck')], badge = el.querySelector('.scn-ck-badge');
    const col = o.tone === 'problem' ? 'var(--problem)' : 'var(--accent)';

    // marks: in, dock, out, alpha + checks [t per item], badge
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const ck = m.checks || [];
      NS.beat(el, t, ck.slice(0, boxes.length));
      boxes.forEach((b, i) => {
        const k = num(ck[i]) ? P(t, ck[i], .16) : 0;
        b.style.background = k > .5 ? col : 'transparent'; b.style.borderColor = k > .5 ? col : 'rgba(var(--scnInkRgb,255,255,255),.35)';
        b.firstChild.style.opacity = k; b.style.transform = `scale(${1 + Math.sin(k * Math.PI) * .25})`;
      });
      if (badge) NS.pop(badge, t, m.badge, null);
    }
    return { el, render };
  };
})();
