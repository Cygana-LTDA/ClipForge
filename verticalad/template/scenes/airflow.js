// Scene: airflow through a device. Air enters by two intakes under the body and leaves by the side; a
// blocked intake closes, its arrows stop and the body warms to the problem colour, and `clear`
// undoes it. A schematic: when the shot needs the real device, use a scene3d source.
// Geometry is in the SVG's own units (460 x 330). See references/scenes.md.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;
  const SHAPES = {
    laptop: '<path d="M334 200L392 44" stroke="rgba(var(--scnInkRgb,255,255,255),.55)" stroke-width="9" stroke-linecap="round"/><rect x="70" y="196" width="270" height="40" rx="12" fill="var(--scnSurface,#26262B)" stroke="rgba(var(--scnInkRgb,255,255,255),.55)" stroke-width="4"/>',
    box: '<rect x="70" y="86" width="270" height="150" rx="18" fill="var(--scnSurface,#26262B)" stroke="rgba(var(--scnInkRgb,255,255,255),.55)" stroke-width="4"/>',
  };
  const HEAT = {
    laptop: '<rect x="72" y="198" width="266" height="36" rx="10"/>',
    box: '<rect x="72" y="88" width="266" height="146" rx="16"/>',
  };
  const INTAKE_X = [140, 270], FLOOR = 236, OUT_X = 344, ARROWS = 3, RUN = 46;
  const arrow = 'M-11 0L0 -11L11 0';                      // points up; the outlet turns it 90 degrees

  NS.airflow = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 290, width: 500 });
    const d = data || {}, shape = SHAPES[d.device] ? d.device : 'laptop', outY = shape === 'box' ? 160 : 216;
    const blocked = d.blocked === 'both' ? [0, 1] : d.blocked === 'right' ? [1] : [0];
    const arrows = (cls, colour) => Array.from({ length: ARROWS }, () => `<path class="${cls}" d="${arrow}" fill="none" stroke="${colour}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>`).join('');
    const vent = x => `<path d="M${x - 24} ${FLOOR}h48" stroke="#0E0E10" stroke-width="7" stroke-dasharray="7 5"/>`;
    const lid = i => `<g class="scn-af-lid"><rect x="${INTAKE_X[i] - 36}" y="${FLOOR + 6}" width="72" height="16" rx="8" fill="var(--problem)"/></g>`;
    const label = (x, y, s, anchor) => `<text x="${x}" y="${y}" text-anchor="${anchor}" style="font-size:calc(20px*var(--scnText,1))" font-weight="800" fill="rgba(var(--scnInkRgb,255,255,255),.7)">${txt(s)}</text>`;
    const html = `<div class="scn-card">
      <div class="scn-head"><span class="scn-title">${txt(d.title)}</span><div class="scn-pill scn-af-note"></div></div>
      <div style="padding:0 20px"><svg viewBox="0 0 460 330" width="460" height="330" style="display:block">
        ${INTAKE_X.map(() => `<g class="scn-af-in">${arrows('scn-af-a', 'var(--accentHi)')}</g>`).join('')}
        <g class="scn-af-out">${arrows('scn-af-c', 'var(--accentHi)')}${arrows('scn-af-h', 'var(--problem)')}</g>
        ${SHAPES[shape]}<g class="scn-af-heat" fill="var(--problem)">${HEAT[shape]}</g>
        ${INTAKE_X.map(vent).join('')}${blocked.map(lid).join('')}
        ${label(205, 322, d.inLabel, 'middle')}${label(400, outY + 44, d.outLabel, 'middle')}</svg></div>
      <div class="scn-foot">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'airflow', html, o);
    const q = s => [...el.querySelectorAll(s)];
    const ins = q('.scn-af-in').map(g => [...g.children]), cold = q('.scn-af-c'), hot = q('.scn-af-h');
    const lids = q('.scn-af-lid'), heatEl = el.querySelector('.scn-af-heat'), note = el.querySelector('.scn-af-note');

    // Arrow i of a stream: it runs RUN units along its path, appearing and vanishing at the ends.
    const step = (t, i) => { const u = t * .9 + i / ARROWS; return u - Math.floor(u); };

    // marks: in, dock, out, alpha + flow (arrows start; absent = always), block (the intake closes),
    // clear (it opens again and the body cools)
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const flow = num(m.flow) ? P(t, m.flow, .3) : 1;
      const open = num(m.clear) ? 1 - eOut(P(t, m.clear, .3)) : 1, cool = num(m.clear) ? 1 - eIO(P(t, m.clear, 1.2)) : 1;
      const shut = num(m.block) ? eOut(P(t, m.block, .3)) * open : 0, heat = num(m.block) ? eIO(P(t, m.block, 1.2)) * cool : 0;
      ins.forEach((arr, k) => arr.forEach((a, i) => {
        const u = step(t, i), left = blocked.includes(k) ? 1 - shut : 1;
        a.setAttribute('transform', `translate(${INTAKE_X[k]},${306 - RUN * u})`);
        a.style.opacity = flow * left * Math.sin(u * Math.PI);
      }));
      const thin = 1 - .35 * shut * blocked.length;            // less air comes out while an intake is closed
      [[cold, 1 - heat], [hot, heat]].forEach(([arr, k]) => arr.forEach((a, i) => {
        const u = step(t, i);
        a.setAttribute('transform', `translate(${OUT_X + 16 + RUN * u},${outY}) rotate(90)`);
        a.style.opacity = flow * k * thin * Math.sin(u * Math.PI);
      }));
      lids.forEach(g => { g.style.opacity = shut; g.setAttribute('transform', `translate(0,${lerp(26, 0, shut)})`); });
      heatEl.style.opacity = heat * .72;
      const n = d.note || {}, s = shut > .5 ? n.blocked : n.free;
      note.innerHTML = txt(s);
      note.style.display = note.innerHTML ? 'block' : 'none';
      note.style.color = shut > .5 ? 'var(--problem)' : 'var(--scnInk,#fff)';
      NS.beat(el, t, [m.flow, m.block, m.clear]);
    }
    return { el, render };
  };
})();
