// Scene: office floor plan (extracted from AtomX "Mudou o layout?", lote 30/11).
// Desks move to a new layout while the old network points stay put (the problem), lost desks get
// an X, then pins, room and equipment points and new cables are drawn (the solution).
// Geometry is in the SVG's own units (data.size, default 460x520). See references/scenes.md.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;
  const EQUIP_ICON = {
    printer: '<path d="M-16 -6h32v16h-32z M-10 -16h20v10h-20z" fill="var(--scnInk,#DDD)"/>',
    tv: '<path d="M-20 -12h40v24h-40z" fill="var(--scnInk,#DDD)"/><path d="M-6 14h12" stroke="var(--scnInk,#DDD)" stroke-width="3"/>',
    wifi: '<path d="M-14 -4a20 20 0 0 1 28 0M-9 2a12 12 0 0 1 18 0" stroke="var(--scnInk,#DDD)" stroke-width="3.5" fill="none" stroke-linecap="round"/><circle cy="8" r="3.5" fill="var(--scnInk,#DDD)"/>',
    camera: '<path d="M-16 -8h22v16h-22z M6 -4l10 -6v20l-10 -6z" fill="var(--scnInk,#DDD)"/>',
  };

  NS.floorplan = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 280, width: 500 });
    const d = data || {};
    const [W, H] = d.size || [460, 520];
    const rack = d.rack || { x: 30, y: H - 50 };
    const desks = d.desks || [];
    const room = d.room || null;
    const equip = d.equipment || [];
    const roomPts = room ? (room.points || [[50, room.h - 20], [120, room.h - 20]]) : [];
    // Targets that get a pin and a new cable: desks' new spots, room points, equipment.
    const targets = [
      ...desks.map(k => { const [x, y] = k.to || k.at; return [x + 35, y - 10, 'desk']; }),
      ...roomPts.map(([dx, dy]) => [room.x + dx, room.y + dy, 'room']),
      ...equip.map(e => [e.at[0], e.at[1], 'equip']),
    ];
    const deskSvg = desks.map(() => '<g class="scn-fp-desk"><rect width="70" height="44" rx="6" fill="var(--scnSurface,#2A2A2E)" stroke="rgba(var(--scnInkRgb,255,255,255),.35)"/><rect x="22" y="48" width="26" height="10" rx="4" fill="var(--scnSurface,#3A3A40)"/></g>').join('');
    const oldPts = desks.map(k => `<rect class="scn-fp-op" x="${k.at[0] + 29}" y="${k.at[1] - 14}" width="12" height="12" rx="2" fill="#9A9AA0"/>`).join('');
    const oldCables = desks.map(k => `<path class="scn-fp-oc" d="M${rack.x} ${rack.y} L${rack.x} ${k.at[1] - 8} L${k.at[0] + 35} ${k.at[1] - 8}" stroke="rgba(var(--scnInkRgb,255,255,255),.28)" stroke-width="3" fill="none"/>`).join('');
    const lost = desks.map(k => { if (!k.lost) return ''; const [x, y] = k.to || k.at; return `<g class="scn-fp-lx" transform="translate(${x + 35},${y + 22})"><circle r="20" fill="var(--problem)"/><path d="M-8 -8L8 8M8 -8L-8 8" stroke="var(--scnProblemInk,#fff)" stroke-width="4" stroke-linecap="round"/></g>`; }).join('');
    // a CSS transform on an SVG <g> overrides its transform attribute, so each pin animates on an
    // inner <g> while the outer <g> keeps the position
    const pins = targets.map(([x, y]) => `<g transform="translate(${x},${y})"><g class="scn-fp-pin"><path d="M0 0 C-12 -16 -12 -30 0 -30 C12 -30 12 -16 0 0Z" fill="var(--accent)" stroke="var(--scnAccentInk,#fff)" stroke-width="2"/><circle cy="-20" r="4.5" fill="var(--scnAccentInk,#fff)"/></g></g>`).join('');
    const newCables = targets.map(([x, y], i) => `<path class="scn-fp-nc" d="M${rack.x} ${rack.y} L${rack.x + 8 * (i % 4)} ${y} L${x} ${y}" stroke="var(--accent)" stroke-width="3.5" fill="none" stroke-dasharray="1000" stroke-dashoffset="1000"/>`).join('');
    const equipSvg = equip.map(e => `<g class="scn-fp-eq" transform="translate(${e.at[0]},${e.at[1] + 24})">${EQUIP_ICON[e.icon] || e.icon || ''}<text y="34" text-anchor="middle" style="font-size:calc(19px*var(--scnText,1))" font-weight="800" fill="rgba(var(--scnInkRgb,255,255,255),.85)">${txt(e.label)}</text></g>`).join('');
    const roomSvg = room ? `<rect class="scn-fp-room" x="${room.x}" y="${room.y}" width="${room.w}" height="${room.h}" rx="6" fill="rgba(var(--scnInkRgb,255,255,255),.04)" stroke="rgba(var(--scnInkRgb,255,255,255),.45)" stroke-width="3"/>
      <rect x="${room.x + room.w / 2 - 40}" y="${room.y + room.h / 2 - 25}" width="80" height="50" rx="20" fill="var(--scnSurface,#2A2A2E)" stroke="rgba(var(--scnInkRgb,255,255,255),.3)"/>` : '';
    const svg = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" style="display:block">
      <rect x="6" y="6" width="${W - 12}" height="${H - 12}" rx="10" fill="rgba(var(--scnInkRgb,255,255,255),.03)" stroke="rgba(var(--scnInkRgb,255,255,255),.55)" stroke-width="4"/>
      <defs><pattern id="scnFpGrid" width="23" height="23" patternUnits="userSpaceOnUse"><path d="M23 0H0V23" fill="none" stroke="rgba(var(--scnInkRgb,255,255,255),.05)"/></pattern></defs>
      <rect x="8" y="8" width="${W - 16}" height="${H - 16}" fill="url(#scnFpGrid)"/>
      ${roomSvg}
      <g transform="translate(${rack.x - 16},${rack.y - 30})"><rect width="32" height="44" rx="4" fill="var(--scnSurface,#1A1A1E)" stroke="var(--scnInk,#DDD)" stroke-width="2"/><path d="M6 10h20M6 18h20M6 26h20M6 34h20" stroke="var(--accentHi)" stroke-width="2"/></g>
      <text x="${rack.x + 26}" y="${rack.y + 6}" style="font-size:calc(16px*var(--scnText,1))" font-weight="800" fill="var(--scnInk,#DDD)">${txt(rack.label)}</text>
      ${oldCables}${oldPts}${newCables}${equipSvg}${deskSvg}${lost}${pins}</svg>`;
    const html = `<div class="scn-card">
      <div class="scn-head">${NS.logo(d.logo, 34)}<div class="scn-title">${txt(d.title)}</div><div class="scn-pill scn-fp-note"></div></div>
      <div style="padding:0 20px">${svg}</div>
      <div class="scn-foot">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'floorplan', html, o);
    const q = s => [...el.querySelectorAll(s)];
    const deskEls = q('.scn-fp-desk'), opEls = q('.scn-fp-op'), ocEls = q('.scn-fp-oc'), lxEls = q('.scn-fp-lx');
    const pinEls = q('.scn-fp-pin'), ncEls = q('.scn-fp-nc'), eqEls = q('.scn-fp-eq'), note = el.querySelector('.scn-fp-note');
    const roomEl = el.querySelector('.scn-fp-room');

    // marks: in, dock, out, alpha (see core) + move, lost, clear, desks, room, equipment, cables, oldCables
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const moved = num(m.move) && t >= m.move;
      note.innerHTML = txt(moved ? (d.note || {}).after : (d.note || {}).before);
      note.style.display = note.innerHTML ? 'block' : 'none';
      note.style.color = moved ? 'var(--accentLight)' : 'var(--scnInk,#fff)';
      const mv = num(m.move) ? eIO(P(t, m.move, .6)) : 0;
      desks.forEach((k, i) => {
        const [x0, y0] = k.at, [x1, y1] = k.to || k.at, kk = eIO(clamp(mv * 1.6 - i * .12));
        deskEls[i].setAttribute('transform', `translate(${lerp(x0, x1, kk)},${lerp(y0, y1, kk)})`);
      });
      // old cables/points: lit before the move, dimmed after it, gone once the plan is redrawn
      const cleared = num(m.clear) && t >= m.clear;
      const oldOn = cleared ? 0 : (moved ? .55 : 1), oc0 = num(m.oldCables) ? m.oldCables : (num(m.in) ? m.in : 0);
      ocEls.forEach((p, i) => { p.style.opacity = oldOn * clamp(P(t, oc0 + i * .1, .2) * 2); });
      opEls.forEach(p => { p.style.opacity = oldOn; });
      lxEls.forEach((g, j) => { g.style.opacity = !cleared && num(m.lost) ? clamp(P(t, m.lost + j * .12, .2) * 3) : 0; });
      // pins: desks staggered .06 s, room .1 s, equipment .15 s; cables draw from the rack
      let di = 0, ri = 0, ei = 0;
      targets.forEach(([, , kind], i) => {
        const base = kind === 'desk' ? m.desks : kind === 'room' ? m.room : m.equipment;
        const step = kind === 'desk' ? .06 * di++ : kind === 'room' ? .1 * ri++ : .15 * ei++;
        const pin = pinEls[i];
        if (num(base)) {
          const a = P(t, base + step, .22);
          pin.style.opacity = clamp(a * 3); pin.style.transform = `translateY(${(1 - eOut(a)) * -26}px)`;
        } else { pin.style.opacity = 0; pin.style.transform = 'translateY(-26px)'; }
        const dc = num(m.cables) ? eIO(P(t, m.cables - 0.05 + i * .03, .45)) : 0;
        ncEls[i].setAttribute('stroke-dashoffset', String(1000 * (1 - dc)));
        ncEls[i].style.opacity = dc > 0 ? 1 : 0;
      });
      eqEls.forEach((g, i) => { g.style.opacity = num(m.equipment) ? clamp(P(t, m.equipment + i * .15 - .05, .2) * 3) : 0; });
      if (roomEl) roomEl.setAttribute('stroke', num(m.room) && t >= m.room ? 'var(--accent)' : 'rgba(var(--scnInkRgb,255,255,255),.45)');
    }
    return { el, render };
  };
})();
