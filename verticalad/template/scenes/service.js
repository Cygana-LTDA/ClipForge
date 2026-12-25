// Scene: service card (generalises the AtomX two-step plan "Planejar -> Executar", lote 30/11):
// logo + title + subtitle, numbered steps that turn into ticks at their marks, optional button that
// pulses on its mark. Use it for "how we do it" / "what is included" beats; the template's CTA card
// (toggles + button) stays the offer card of the D take.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;

  NS.service = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 860, width: 500 });
    const d = data || {}, steps = d.steps || [];
    const html = `<div class="scn-card" style="padding:18px 20px">
      ${d.title ? `<div style="display:flex;align-items:center;gap:12px;padding-bottom:8px">${NS.logo(d.logo, 40)}<div style="font-size:calc(30px*var(--scnText,1));font-weight:800">${txt(d.title)}</div></div>` : ''}
      ${d.sub ? `<div class="scn-muted" style="font-size:calc(19px*var(--scnText,1));padding-bottom:8px">${txt(d.sub)}</div>` : ''}
      ${steps.map((s, i) => `<div style="display:flex;align-items:center;gap:14px;padding:8px 0"><div class="scn-sv-n">${i + 1}</div><div style="font-size:calc(26px*var(--scnText,1));font-weight:800">${txt(s)}</div></div>`).join('')}
      ${d.button ? `<div class="scn-sv-btn">${txt(d.button)}</div>` : ''}
      ${d.footnote ? `<div class="scn-foot" style="padding:10px 0 0">${txt(d.footnote)}</div>` : ''}</div>`;
    const el = NS.mount(root, 'service', html, o);
    const nums = [...el.querySelectorAll('.scn-sv-n')], btn = el.querySelector('.scn-sv-btn');
    const done = d.mark === undefined ? '✓' : txt(d.mark);

    // marks: in, dock, out, alpha + steps [t per step], button (pulse)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const st = m.steps || [];
      NS.beat(el, t, st.slice(0, nums.length));
      nums.forEach((n, i) => {
        const t0 = st[i], on = num(t0) ? eOut(P(t, t0, .2)) : 0;
        n.style.background = on > .5 ? 'var(--accent)' : 'transparent';
        n.style.borderColor = on > .5 ? 'var(--accent)' : 'rgba(var(--scnInkRgb,255,255,255),.3)';
        n.style.color = on > .5 ? 'var(--scnAccentInk,inherit)' : 'inherit';
        n.innerHTML = on > .5 ? done : String(i + 1);
        n.style.transform = `scale(${num(t0) ? 1 + Math.sin(P(t, t0, .3) * Math.PI) * .18 : 1})`;
      });
      if (btn) {
        const pu = num(m.button) && t >= m.button ? Math.sin(P(t, m.button, .35) * Math.PI) : 0;
        btn.style.transform = `scale(${1 + pu * .06})`;
        btn.style.boxShadow = `0 calc(10px*var(--scnShadow,1)) calc(${30 + pu * 40}px*var(--scnShadow,1)) rgba(var(--accentRgb),${.45 + pu * .4})`;
      }
    }
    return { el, render };
  };
})();
