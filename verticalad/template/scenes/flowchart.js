// Scene: approval flowchart (extracted from Cygana "Antes de automatizar...", lote 30/11).
// Start -> decision diamond -> "yes" to the target; the exception goes down the "no" branch to an
// approver card, is approved (click) and reaches the target. Card is 460x745.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;

  NS.flowchart = function (root, data, opts) {
    const o = NS.opts(opts, { x: 40, y: 280 });
    const d = data || {}, ap = d.approver || {}, tok = d.tokens || {}, tags = d.tags || [];
    const html = `<div class="scn-card scn-fc-card">
      <div class="scn-head"><b class="scn-title" style="font-size:calc(25px*var(--scnText,1))">${txt(d.title)}</b></div>
      <svg class="scn-abs" style="left:0;top:0" width="460" height="745">
        <path d="M150 140 V178" stroke="rgba(var(--scnInkRgb,255,255,255),.35)" stroke-width="4" fill="none"/>
        <path d="M222 250 H288" stroke="rgba(var(--scnInkRgb,255,255,255),.35)" stroke-width="4" fill="none"/>
        <path class="scn-fc-no" d="M150 322 V402" stroke="var(--problem)" stroke-width="4" fill="none" stroke-dasharray="80" stroke-dashoffset="80"/>
      </svg>
      <div class="scn-abs" style="left:236px;top:214px;font-size:calc(16px*var(--scnText,1));font-weight:800;color:rgba(var(--scnInkRgb,255,255,255),.6)">${txt(d.yes)}</div>
      <div class="scn-abs scn-fc-nolbl" style="left:164px;top:345px;font-size:calc(16px*var(--scnText,1));font-weight:800;color:var(--problem)">${txt(d.no)}</div>
      <div class="scn-node" style="left:50px;top:80px;width:200px;height:60px;font-size:calc(20px*var(--scnText,1))">${txt(d.start)}</div>
      <div class="scn-abs" style="left:80px;top:180px;width:140px;height:140px">
        <div class="scn-abs" style="left:20px;top:20px;width:100px;height:100px;transform:rotate(45deg);border-radius:calc(12px*var(--scnCorner,1));background:var(--scnSurface,#202024);border:calc(2px*var(--scnLine,1)) solid rgba(var(--scnInkRgb,255,255,255),.22)"></div>
        <div class="scn-abs" style="left:0;right:0;top:44px;text-align:center;font-size:calc(17px*var(--scnText,1));font-weight:800;line-height:1.2">${txt(d.question)}</div>
        <div class="scn-abs scn-fc-ring" style="left:8px;top:8px;width:124px;height:124px;border-radius:calc(18px*var(--scnCorner,1));border:calc(4px*var(--scnLine,1)) solid var(--accent);box-shadow:0 0 calc(28px*var(--scnShadow,1)) rgba(var(--accentRgb),.7)"></div>
      </div>
      <div class="scn-node" style="left:290px;top:218px;width:150px;height:64px;font-size:calc(18px*var(--scnText,1));flex-direction:column;gap:0">${txt(d.target)}<span class="scn-fc-done" style="font-size:calc(15px*var(--scnText,1));color:var(--scnOk,#7BE0A0)">${txt(d.targetDone)}</span></div>
      ${d.badge ? `<div class="scn-abs scn-chip scn-tone-light scn-fc-badge" style="left:250px;top:300px;color:var(--accentDeep);font-size:calc(19px*var(--scnText,1));padding:8px 14px">${txt(d.badge)}</div>` : ''}
      <div class="scn-abs scn-fc-appr">
        <div style="display:flex;align-items:center;gap:12px">
          <div class="scn-av" style="width:52px;height:52px;font-size:calc(20px*var(--scnText,1));background:${ap.color || '#7A4FD0'}">${txt(ap.initials)}</div>
          <div><div style="font-size:calc(22px*var(--scnText,1));font-weight:800">${txt(ap.name)}</div><div style="font-size:calc(16px*var(--scnText,1));color:rgba(var(--scnInkRgb,255,255,255),.6)">${txt(ap.role)}</div></div>
        </div>
        <div class="scn-fc-btns" style="display:flex;gap:12px;margin-top:18px">
          <div class="scn-fc-ok" style="flex:1;text-align:center;padding:12px 0;border-radius:calc(30px*var(--scnCorner,1));background:var(--accent);color:var(--scnAccentInk,inherit);font-size:calc(20px*var(--scnText,1));font-weight:800">${txt(d.approve)}</div>
          <div style="flex:1;text-align:center;padding:12px 0;border-radius:calc(30px*var(--scnCorner,1));border:calc(2px*var(--scnLine,1)) solid rgba(var(--scnInkRgb,255,255,255),.25);font-size:calc(20px*var(--scnText,1));font-weight:800;color:rgba(var(--scnInkRgb,255,255,255),.75)">${txt(d.reject)}</div>
        </div>
        <div class="scn-fc-approved" style="margin-top:18px;text-align:center;padding:12px 0;border-radius:calc(30px*var(--scnCorner,1));background:rgba(var(--scnOkRgb,123,224,160),.16);border:calc(2px*var(--scnLine,1)) solid var(--scnOk,#7BE0A0);font-size:calc(20px*var(--scnText,1));font-weight:800">${txt(d.approved)}</div>
      </div>
      <div class="scn-abs" style="left:20px;top:600px;display:flex;gap:8px">${tags.map(s => `<span class="scn-tagchip">${txt(s)}</span>`).join('')}</div>
      <div class="scn-tok scn-fc-t1" style="background:var(--scnLight,#fff);color:var(--scnLightInk,#111)">${txt(tok.pass)}</div>
      <div class="scn-tok scn-fc-t2"></div>
      <div class="scn-foot scn-abs" style="left:0;bottom:0">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'flowchart', html, o);
    const $q = s => el.querySelector(s);
    const noLine = $q('.scn-fc-no'), noLbl = $q('.scn-fc-nolbl'), ring = $q('.scn-fc-ring'), done = $q('.scn-fc-done');
    const badge = $q('.scn-fc-badge'), appr = $q('.scn-fc-appr'), btns = $q('.scn-fc-btns'), okBtn = $q('.scn-fc-ok');
    const approved = $q('.scn-fc-approved'), t1 = $q('.scn-fc-t1'), t2 = $q('.scn-fc-t2'), tagEls = [...el.querySelectorAll('.scn-tagchip')];

    // marks: in, dock, out, alpha + pass {at, down, right}, done, no, exception {at, down, no},
    // approver, approve, decision, tags [t...], badge. Missing marks keep that part hidden.
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const ps = m.pass || {};
      if (num(ps.at) && t >= ps.at) {
        const p1 = eIO(P(t, (num(ps.down) ? ps.down : ps.at) - .2, .3)), p2 = num(ps.right) ? eIO(P(t, ps.right - .15, .35)) : 0;
        const out = num(ps.right) ? P(t, ps.right + .7, .25) : 0;
        S(t1, clamp((t - ps.at) / .15) * (1 - out), lerp(150, 365, p2) - 34, lerp(lerp(160, 250, p1), 250, p2) - 16, lerp(.7, 1, eBack(P(t, ps.at, .25))));
      } else S(t1, 0);
      const doneAt = num(m.done) ? m.done : (num(ps.right) ? ps.right + .2 : null);
      S(done, doneAt !== null ? P(t, doneAt, .2) : 0);
      const nl = num(m.no) ? eIO(P(t, m.no, .4)) : 0;
      noLine.setAttribute('stroke-dashoffset', String(80 * (1 - nl))); S(noLbl, nl);
      const ex = m.exception || {};
      const okAt = num(m.approve) ? m.approve : null;
      if (num(ex.at) && t >= ex.at) {
        const p1 = eIO(P(t, (num(ex.down) ? ex.down : ex.at) - .15, .3)), p2 = num(ex.no) ? eIO(P(t, ex.no - .1, .4)) : 0;
        const p3 = okAt !== null ? eIO(P(t, okAt + .15, .45)) : 0, ok = okAt !== null && t >= okAt + .1;
        const x = lerp(150, 365, p3), y = lerp(lerp(lerp(160, 250, p1), 372, p2), 250, p3);
        t2.innerHTML = txt(ok ? tok.approved : tok.exception);
        t2.style.background = ok ? 'var(--scnLight,#fff)' : 'var(--problem)'; t2.style.color = ok ? 'var(--scnLightInk,#111)' : 'var(--scnProblemInk,#1B1200)';
        const out = okAt !== null ? P(t, okAt + .9, .25) : 0;
        S(t2, clamp((t - ex.at) / .15) * (1 - out), x - t2.offsetWidth / 2, y - 16, lerp(.7, 1, eBack(P(t, ex.at, .25))));
      } else S(t2, 0);
      if (num(m.approver)) { const a = P(t, m.approver, .3); S(appr, clamp(a * 3), 0, (1 - eOut(a)) * 30, lerp(.88, 1, eBack(a))); } else S(appr, 0);
      const isOk = okAt !== null && t >= okAt + .08;
      btns.style.display = isOk ? 'none' : 'flex'; approved.style.display = isOk ? 'block' : 'none';
      okBtn.style.transform = okAt !== null && t >= okAt - .04 && t < okAt + .08 ? 'scale(.92)' : 'scale(1)';
      if (num(m.decision) && t >= m.decision) {
        const rg = P(t, m.decision, .25);
        S(ring, clamp(rg * 2) * (.8 + .2 * Math.sin(t * 7)), 0, 0, lerp(1.15, 1, eOut(rg)), 'rotate(45deg)');
      } else S(ring, 0, 0, 0, 1, 'rotate(45deg)');
      const tg = m.tags || [];
      tagEls.forEach((e, i) => {
        const on = num(tg[i]) && t >= tg[i], b = on ? P(t, tg[i], .2) : 0;
        e.classList.toggle('on', on); e.style.transform = `scale(${on ? lerp(1.12, 1, eOut(b)) : 1})`;
      });
      if (badge) NS.pop(badge, t, m.badge, null);
    }
    return { el, render };
  };
})();
