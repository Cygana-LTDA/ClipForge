// Injected into the overlay page by frames.js (never part of the overlay folder, so it also works
// on overlays assembled before it existed). After window.render(t) it reads the laid-out DOM and
// returns, for that frame:
//   units: [[name, role, x0, y0, x1, y1, text]] - the visible "ink" box of every UI unit, for the
//          safe-zone check (zones.py) and the rhythm check (qc.py);
//   sig:   a serialization of everything that can reach the pixels, for frame reuse between
//          renders (hook versions): two frames with the same sig paint the same PNG.
// It is read-only (getComputedStyle, getBoundingClientRect, Range), so screenshots are unchanged.
//
// Units: the children of #stage; a transparent full-screen layer (#end, the Scenes layer) is
// opened and its children are the units. Roles: "caption" (#cap), "cta" (#cta card, #eBtn,
// #ctaBtn), "endcard" (other children of #end), "backdrop" (opaque full-screen plates, not checked
// against zones) and "ui". data-safe="ignore" removes an element (and its subtree) from the
// units; data-safe="<role>" forces a role ("decor": counts for the rhythm, never for the safe zones).
// Ink: an element with an opaque background colour, a visible border, or an img/svg/canvas/video is
// one box; otherwise its text runs and children are measured. Gradient-only backgrounds (glows,
// vignettes) and shadows are not ink. Boxes are clipped by overflow:hidden ancestors and the frame.
(function () {
  'use strict';
  const W = 1080, H = 1920, MIN_OPACITY = 0.5;
  const SKIP = new Set(['glitch']);
  const CTA = new Set(['cta', 'eBtn', 'ctaBtn']);
  const MEDIA = new Set(['IMG', 'SVG', 'svg', 'CANVAS', 'VIDEO']);

  function clear(c) { return !c || c === 'transparent' || /^rgba\(.*,\s*0\)$/.test(c); }
  function isBox(el, cs) {
    if (MEDIA.has(el.tagName)) return true;
    if (!clear(cs.backgroundColor)) return true;
    for (const s of ['Top', 'Right', 'Bottom', 'Left'])
      if (parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none' && !clear(cs['border' + s + 'Color'])) return true;
    return false;
  }
  function inter(a, b) {
    const r = [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
    return (r[2] - r[0] > 0.5 && r[3] - r[1] > 0.5) ? r : null;
  }
  function ancestorOpacity(el) {
    let o = 1;
    for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) o *= parseFloat(getComputedStyle(p).opacity);
    return o;
  }
  function ink(el, op, clip, out) {
    if (el.dataset && el.dataset.safe === 'ignore') return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none') return;
    const o = op * parseFloat(cs.opacity);
    if (o < MIN_OPACITY) return;
    const b = el.getBoundingClientRect(), r = [b.left, b.top, b.right, b.bottom];
    const shown = cs.visibility !== 'hidden';
    if (shown && isBox(el, cs)) { const c = inter(r, clip); if (c) out.push(c); return; }
    let cl = clip;
    if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') { cl = inter(r, clip); if (!cl) return; }
    for (const n of el.childNodes) {
      if (n.nodeType === 1) ink(n, o, cl, out);
      else if (n.nodeType === 3 && shown && n.textContent.trim()) {
        const rg = document.createRange(); rg.selectNodeContents(n);
        for (const q of rg.getClientRects()) { const c = inter([q.left, q.top, q.right, q.bottom], cl); if (c) out.push(c); }
      }
    }
  }
  function units() {
    const stage = document.getElementById('stage') || document.body, out = [];
    (function visit(container, depth) {
      for (const el of container.children) {
        if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || SKIP.has(el.id) || (el.dataset && el.dataset.safe === 'ignore')) continue;
        const cs = getComputedStyle(el);
        if (cs.display === 'none') continue;
        const b = el.getBoundingClientRect();
        const full = b.width >= W * 0.95 && b.height >= H * 0.95;
        if (full && depth < 3 && el.children.length && clear(cs.backgroundColor) && el.id !== 'cap') { visit(el, depth + 1); continue; }
        out.push({ el, full, inEnd: !!el.closest('#end') });
      }
    })(stage, 0);
    return out;
  }
  function nameOf(el, used) {
    let n = el.id || (el.className && typeof el.className === 'string' ? el.className.trim().split(/\s+/).filter(c => c !== 'abs' && c !== 'scn').slice(0, 1)[0] : '') || el.tagName.toLowerCase();
    if (!el.id) { const k = (used[n] = (used[n] || 0) + 1); if (k > 1) n += '#' + k; }
    return n;
  }
  function roleOf(u) {
    const forced = u.el.dataset && u.el.dataset.safe;
    if (forced) return forced;
    if (u.el.id === 'cap') return 'caption';
    if (CTA.has(u.el.id)) return 'cta';
    if (u.inEnd) return 'endcard';
    if (u.full) return 'backdrop';
    return 'ui';
  }
  // Visible text of a unit: text nodes joined by spaces (caption words are separate spans with no
  // whitespace between them, and <br> separates title lines).
  function textOf(el) {
    const parts = [], it = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = it.nextNode(); n; n = it.nextNode()) {
      const p = n.parentElement;
      if (p && p.closest('[data-safe="ignore"]')) continue;
      if (p && parseFloat(getComputedStyle(p).opacity) === 0) continue;
      const s = n.textContent.replace(/\s+/g, ' ').trim();
      if (s) parts.push(s);
    }
    return parts.join(' ');
  }
  // Beats of a unit: the data-beat of the unit and of its descendants (Scenes.beat: messages, typing
  // dots, checked items, steps reached). Empty for units without them, so their hash is unchanged.
  function beatsOf(el) {
    const own = el.dataset && el.dataset.beat !== undefined ? [el.dataset.beat] : [];
    return own.concat([...el.querySelectorAll('[data-beat]')].map(e => e.dataset.beat)).join(',');
  }
  // FNV-1a of the whole visible text (plus the beats): the rhythm check sees a text change that the
  // 40-char sample hides, and a change inside a card that adds no text (typing dots, a tick).
  function fnv(s) {
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return h.toString(16).padStart(8, '0');
  }
  function collect() {
    const used = {}, res = [];
    for (const u of units()) {
      const name = nameOf(u.el, used), boxes = [];
      ink(u.el, ancestorOpacity(u.el), [0, 0, W, H], boxes);
      if (!boxes.length) continue;
      const r = boxes.reduce((a, b) => [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[2], b[2]), Math.max(a[3], b[3])]);
      const full = textOf(u.el);
      const beats = beatsOf(u.el);
      res.push([name, roleOf(u), Math.round(r[0]), Math.round(r[1]), Math.round(r[2]), Math.round(r[3]), full.slice(0, 40),
                fnv(beats ? full + '\u0001' + beats : full)]);
    }
    return res;
  }
  // Signature: the markup of every rendered subtree (tags, attributes incl. the inline styles that
  // render(t) writes, text). A subtree that paints nothing (opacity 0, display:none, or only
  // invisible descendants and no background, border, shadow, outline, image or visible text) is
  // reduced to its layout box, all it can contribute (through layout) to visible siblings; an
  // absolutely positioned one contributes nothing at all (out of flow). So a hook title whose word
  // spans are hidden does not make the rest of the frame differ from the main version.
  function ownPaint(el, cs) {
    if (MEDIA.has(el.tagName) || el.tagName === 'IMG') return true;
    if (!clear(cs.backgroundColor) || cs.backgroundImage !== 'none' || cs.boxShadow !== 'none') return true;
    if (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) return true;
    for (const s of ['Top', 'Right', 'Bottom', 'Left'])
      if (parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none') return true;
    return false;
  }
  function paints(el) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || parseFloat(cs.opacity) === 0) return false;
    if (cs.visibility !== 'hidden' && ownPaint(el, cs)) return true;
    for (const n of el.childNodes) {
      if (n.nodeType === 3 && n.textContent.trim() && cs.visibility !== 'hidden') return true;
      if (n.nodeType === 1 && paints(n)) return true;
    }
    return false;
  }
  function sig(el) {
    if (el.nodeType === 3) return el.textContent;
    if (el.nodeType !== 1 || el.tagName === 'SCRIPT') return '';
    const cs = getComputedStyle(el);
    if (cs.display === 'none') return `<${el.tagName}#${el.id}/none>`;
    if (el.tagName !== 'HTML' && el.tagName !== 'HEAD' && el.tagName !== 'BODY' && !el.closest('head') && !paints(el)) {
      if (cs.position === 'absolute' || cs.position === 'fixed') return `<${el.tagName}#${el.id}/blank>`;
      const b = el.getBoundingClientRect();
      return `<${el.tagName}#${el.id}/blank ${b.left.toFixed(2)},${b.top.toFixed(2)},${b.width.toFixed(2)},${b.height.toFixed(2)}>`;
    }
    let s = '<' + el.tagName;
    for (const a of el.attributes) s += ` ${a.name}="${a.value}"`;
    s += '>';
    for (const n of el.childNodes) s += sig(n);
    return s + '</>';
  }
  window.__cfProbe = function (withSig) {
    return { units: collect(), sig: withSig ? sig(document.documentElement) : null };
  };
})();
