// Scene: thermometer card (extracted from Shiva Labs "O notebook esquenta só na cama?", lote 30/11).
// A vertical gauge fills while the number climbs; past `hot` (fraction of the climb) the number
// turns to the problem colour. Optional noise meter row (animated bars).
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;
  const BARS = 14;

  NS.thermometer = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 290, width: 500 });
    const d = data || {}, from = num(d.from) ? d.from : 0, to = num(d.to) ? d.to : 100, unit = d.unit === undefined ? ' °C' : d.unit;
    const html = `<div class="scn-card">
      <div class="scn-head">${NS.icon.alert()}<span class="scn-lab">${txt(d.title)}</span></div>
      <div style="display:flex;align-items:center;gap:22px;padding:10px 26px 6px">
        <div style="position:relative;width:46px;height:190px;border-radius:23px;border:4px solid rgba(255,255,255,.5);flex:none">
          <div class="scn-abs scn-th-bar" style="left:7px;right:7px;bottom:7px;height:40px;border-radius:14px;background:var(--problem)"></div></div>
        <div><div class="scn-th-val" style="font-size:104px;font-weight:800;line-height:1;white-space:nowrap"></div><div class="scn-muted" style="font-size:22px;font-weight:700;margin-top:6px">${txt(d.sub)}</div></div>
      </div>
      ${d.noiseLabel ? `<div class="scn-th-noise" style="display:flex;align-items:center;gap:16px;padding:16px 26px 10px;border-top:1px solid rgba(255,255,255,.06);margin-top:12px">
        <svg width="34" height="34" viewBox="0 0 24 24"><path d="M4 9h4l5-4v14l-5-4H4z" fill="#fff"/><path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round"/></svg>
        <div style="height:56px;display:flex;align-items:flex-end">${Array.from({ length: BARS }, () => '<i class="scn-th-nb"></i>').join('')}</div>
        <span style="font-size:22px;font-weight:800">${txt(d.noiseLabel)}</span></div>` : ''}
      <div class="scn-foot">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'thermometer', html, o);
    const bar = el.querySelector('.scn-th-bar'), val = el.querySelector('.scn-th-val');
    const noise = el.querySelector('.scn-th-noise'), nbs = [...el.querySelectorAll('.scn-th-nb')];

    // marks: in, dock, out, alpha + rise [t0, t1] (value climbs from -> to), noise (bars start)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const r = Array.isArray(m.rise) ? m.rise : (num(m.rise) ? [m.rise, m.rise + .8] : null);
      const h = r ? eOut(P(t, r[0], r[1] - r[0] + .3)) : 0;
      bar.style.height = lerp(40, 168, h) + 'px';
      val.innerHTML = Math.round(lerp(from, to, h)) + txt(unit);
      val.style.color = h > (num(d.hot) ? d.hot : .8) ? 'var(--problem)' : '#fff';
      if (noise) {
        const nz = num(m.noise) ? P(t, m.noise, .2) : 0;
        nbs.forEach((b, i) => { b.style.height = (8 + nz * (14 + 34 * Math.abs(Math.sin(t * 11 + i * 1.7) * Math.cos(t * 4.3 + i)))) + 'px'; });
        noise.style.opacity = lerp(.45, 1, nz);
      }
    }
    return { el, render };
  };
})();
