// Scene: generic chat card (brand-coloured, not the WhatsApp phone of the template; generalises the
// IRISAC queue-panel conversation and the Pixel support ticket). Messages enter at their marks and
// push the history up; "in" messages can show typing dots first.
(function () {
  'use strict';
  const NS = window.Scenes, num = NS.num, txt = NS.txt;

  NS.chat = function (root, data, opts) {
    const o = NS.opts(opts, { x: 44, y: 290, width: 470, typing: .4 });
    const d = data || {}, msgs = d.messages || [], av = d.avatar || {};
    const avatar = d.logo ? NS.logo(d.logo, 44)
      : `<div class="scn-av" style="width:54px;height:54px;font-size:calc(21px*var(--scnText,1));background:${av.color || '#3A3F47'}">${txt(av.initials)}</div>`;
    const bubble = mm => mm.from === 'day' ? `<div class="scn-chat-day">${txt(mm.text)}</div>`
      : `<div class="scn-bub ${mm.from === 'out' ? 'scn-out' : 'scn-in'}">${mm.label ? `<div class="scn-bub-lbl">${txt(mm.label)}</div>` : ''}${txt(mm.text)}${mm.time ? `<div class="scn-bub-t">${txt(mm.time)}</div>` : ''}</div>`;
    const html = `<div class="scn-card">
      <div class="scn-head" style="gap:12px;padding:18px 20px 12px">${avatar}<div><div style="font-size:calc(24px*var(--scnText,1));font-weight:800">${txt(d.title)}</div><div class="scn-muted" style="font-size:calc(18px*var(--scnText,1));font-weight:600">${txt(d.sub)}</div></div>${d.status ? `<span class="scn-pill">${txt(d.status)}</span>` : ''}</div>
      <div class="scn-chat-list" style="height:${num(d.height) ? d.height : 300}px">
        ${msgs.map(mm => `<div class="scn-chat-w${mm.from === 'out' ? ' scn-r' : ''}">
          <div class="scn-bub ${mm.from === 'out' ? 'scn-out' : 'scn-in'} scn-chat-typing"><div class="scn-dots"><i></i><i></i><i></i></div></div>${bubble(mm)}</div>`).join('')}
      </div>
      <div class="scn-foot">${txt(d.footnote)}</div></div>`;
    const el = NS.mount(root, 'chat', html, o);
    const wraps = [...el.querySelectorAll('.scn-chat-w')];
    const parts = wraps.map(w => ({ typing: w.children[0], msg: w.children[1], dots: [...w.children[0].querySelectorAll('i')] }));

    // marks: in, dock, out, alpha + msgs [t per message]. A message without a time (or with a time
    // <= in) is history, visible from the start. Typing dots run `opts.typing` s before "in"
    // messages (message.typing=false disables them, a number overrides the duration).
    function render(t, marks) {
      const m = NS.marks(o, marks);
      if (!NS.place(t, el, o, m)) return;
      const times = m.msgs || [], beats = [];
      msgs.forEach((mm, i) => {
        const w = wraps[i], p = parts[i], ti = times[i];
        const history = !num(ti) || (num(m.in) && ti <= m.in);
        const ty = mm.typing === false || mm.from === 'day' ? 0 : num(mm.typing) ? mm.typing : (mm.from === 'out' ? 0 : o.typing);
        if (!history) beats.push(ty > 0 ? ti - ty : null, ti);
        const showMsg = history || t >= ti, showTyping = !showMsg && ty > 0 && t >= ti - ty;
        p.typing.style.display = showTyping ? 'block' : 'none';
        p.msg.style.display = showMsg ? 'block' : 'none';
        const target = showMsg ? p.msg.offsetHeight : showTyping ? p.typing.offsetHeight : 0;
        const g = history ? 1 : showMsg ? eOut(P(t, ti, .22)) : showTyping ? eOut(P(t, ti - ty, .18)) : 0;
        w.style.height = (target * g) + 'px';
        w.style.marginTop = (showMsg || showTyping) ? (12 * g) + 'px' : '0px';
        p.msg.style.opacity = history ? 1 : showMsg ? clamp(P(t, ti, .2) * 2) : 0;
        p.dots.forEach((dt, k) => { dt.style.opacity = .35 + .65 * Math.max(0, Math.sin(t * 7 - (k + 1) * .9)); });
      });
      NS.beat(el, t, beats);      // typing dots and each message count for the rhythm check
    }
    return { el, render };
  };
})();
