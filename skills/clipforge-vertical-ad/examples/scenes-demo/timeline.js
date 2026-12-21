// Scene-library demo: the Cygana 001 takes ("Antes de automatizar, desenhe a exceção") rebuilt with
// Scenes.* instead of hand-written DOM. Compare with artifacts/vertical-ad/cygana/timeline.js: the
// lane, the approval flowchart, the pending card and the chips are library scenes fed by CONTENT;
// this file only keeps the anchors (word(...)) and the template's shared beats (backgrounds, hook,
// logo flash, cursor, end card). All interface data is fictitious ("Simulação · dados fictícios").
// The problem colour comes from the Cygana kit (Rosa Destaque); scene.html provides the #demoScenes root.

const CONTENT = {
  brandName: 'Cygana',
  hook: [['Antes', 'de', 'automatizar,'], ['desenhe', 'a', '*exceção']],
  fictitiousNote: 'Simulação · dados fictícios',
  lane: {
    title: 'Fluxo de pedidos', tag: 'Atacado Boa Safra', startLabel: 'novo pedido', endLabel: 'Faturado', count: 12,
    items: [
      { label: '#2481', sub: 'R$ 3.200' }, { label: '#2482', sub: 'R$ 1.150' }, { label: '#2484', sub: 'R$ 2.740' },
      { label: '#2485', sub: 'R$ 960' }, { label: '#2483', sub: 'desconto 18%', exception: true },
    ],
  },
  chipOk: { text: 'No padrão', icon: 'check', tone: 'light' },
  chipRule: { icon: '<span style="color:var(--problem);font-weight:900">!</span>', text: 'Fora da regra · padrão até 10%', tone: 'problem' },
  flowchart: {
    title: 'Fluxo de aprovação', start: 'Novo pedido', question: 'Desconto<br>até 10%?', yes: 'Sim', no: 'Não',
    target: 'Faturamento', targetDone: '✓ faturado',
    approver: { initials: 'RL', color: '#7A4FD0', name: 'Renata Lima', role: 'Gerente comercial · aprova exceções' },
    approve: 'Aprovar', reject: 'Recusar', approved: '✓ Aprovado por Renata',
    tags: ['Fluxo comum', 'Exceção', 'Responsável'], badge: '1º · mapear aqui',
    tokens: { pass: '#2481', exception: '#2483 · 18%', approved: '#2483 · ✓ aprovado' },
  },
  pending: {
    title: 'Aguardando aprovação', label: 'parado há {n} h', rate: 6,
    items: [
      { title: '#2483 · desconto 18%', sub: 'com Renata Lima', hours: 52 },
      { title: '#2490 · prazo especial', sub: 'sem responsável definido', hours: 74 },
      { title: '#2496 · frete grátis', sub: 'sem responsável definido', hours: 121 },
    ],
  },
  service: {
    title: 'Conte onde <span class="hl-accent">trava</span>', sub: 'A gente mapeia a exceção com você',
    steps: ['Fluxo comum', 'Exceção', 'Responsável'], button: 'Conversar no WhatsApp',
  },
  endTitle: 'Chega de<br><span class="hl-accent">adivinhações</span>',
  // longer than the 500px default button: exercises the auto-width end button
  endButton: 'Conte onde a exceção trava', endSub: '<span class="muted">link na bio ·</span> lotussquad.com/cygana',
};
['lane', 'flowchart', 'pending', 'service'].forEach(k => { CONTENT[k].footnote = CONTENT.fictitiousNote; });

const T_R1 = take('R1'), T_R2 = take('R2'), T_R3 = take('R3'), T_R7 = take('R7'), T_D = take('D'), T_END = TIMING.endCard;
const INTRO_OUT = T_R1 - 0.30;
const G_BRAND = word('D', 'cygana') - 0.07;     // glitch + logo; music drop lands on the word
const UNUSED = ['phone', 'chipProblem', 'chipBrand', 'chipNext', 'tcBack', 'timecard', 'panel', 'badgeOk', 'cta'];

// ---------- library scenes (DOM is created here, once, before setup)
const ROOT = 'demoScenes';
const lane = Scenes.lane(ROOT, CONTENT.lane, { x: 40, y: 280, scale: .72, intro: { x: 92, y: 560, scale: 1.4 } });
const chipOk = Scenes.chip(ROOT, CONTENT.chipOk, { x: 44, y: 600 });
const chipRule = Scenes.chip(ROOT, CONTENT.chipRule, { x: 44, y: 600 });
const chart = Scenes.flowchart(ROOT, CONTENT.flowchart, { x: 40, y: 280 });
const pend = Scenes.pending(ROOT, CONTENT.pending, { x: 40, y: 300 });
const svc = Scenes.service(ROOT, CONTENT.service, { x: 44, y: 300, width: 470, exit: 'fade' });

// dims a card under the logo flash so the logo reads (same curve as the CTA of the template videos)
function underFlash(t) {
  if (t <= G_BRAND || t >= G_BRAND + 0.95) return 1;
  return t < G_BRAND + 0.72 ? lerp(1, .18, clamp((t - G_BRAND) / .08)) : lerp(.18, 1, P(t, G_BRAND + 0.72, .2));
}

function scene(t) {
  UNUSED.forEach(id => S($(id), 0));

  // ---------- backgrounds and phase colour (template beats)
  S($('s1bg'), t < INTRO_OUT - 0.25 ? 1 : 1 - eIO(P(t, INTRO_OUT - 0.25, .4)));
  S($('vignette'), t >= INTRO_OUT - 0.2 && t < T_END ? 1 : 0);
  S($('glowProblem'), t >= INTRO_OUT - 0.1 && t < T_R3 + 0.3 ? (t < T_R3 ? clamp((t - INTRO_OUT + 0.1) / .3) : 1 - P(t, T_R3, .3)) : 0);
  S($('glowBrand'), t >= T_R3 && t < T_END ? clamp((t - T_R3) / .35) * (t > G_BRAND ? 1 : .7) : 0);
  const lk = t0 => { const x = P(t, t0, .55); return (x > 0 && x < 1) ? { o: Math.sin(x * Math.PI) * .9, x: lerp(-900, 900, eIO(x)) } : null; };
  const L = lk(T_R3 - 0.15) || lk(G_BRAND + 0.05) || lk(T_END - 0.25);
  if (L) S($('leak'), L.o, L.x, 0, 1); else S($('leak'), 0);
  document.querySelectorAll('#hook .w').forEach(el => {
    const out = P(t, INTRO_OUT - 0.4, .3), bump = el.classList.contains('pill') ? Math.sin(P(t, .25, .35) * Math.PI) * .12 : 0;
    S(el, 1 - out, 0, -out * 40, 1 + bump);
  });

  // ---------- intro + R1-R2: order lane (big under the title on the cover, docks into the column)
  const T_X2 = word('R2', 'quando'), T_STOP = word('R2', 'fora');
  lane.render(t, {
    dock: INTRO_OUT, out: T_R3 - 0.15,
    pass: [[0, -0.6, 0.6], [1, 0.0, 1.2], [2, word('R1', 'fluxo'), word('R1', 'funciona')], [3, word('R1', 'pedidos'), word('R1', 'bem') + 0.1]],
    stuck: [[4, 0.7, 1.4, INTRO_OUT], [4, T_X2, T_STOP]],
  });
  chipOk.render(t, { in: word('R1', 'bem'), out: T_STOP - 0.05 });
  chipRule.render(t, { in: word('R2', 'regra'), out: T_R3 - 0.2 });

  // ---------- R3-R6: approval flowchart (stays across the R3/R4/R5/R6 cuts)
  chart.render(t, {
    in: word('R3', 'neste') - 0.05, out: T_R7 - 0.05,
    pass: { at: word('R3', 'comum'), down: word('R3', 'segue'), right: word('R3', 'direto') },
    no: word('R4', 'tem'),
    exception: { at: word('R4', 'desconto'), down: word('R4', 'fora'), no: word('R4', 'padrão') },
    approver: word('R5', 'pessoa'), approve: word('R5', 'aprovar'),
    decision: word('R6', 'decisão'), tags: [word('R6', 'essa'), word('R6', 'que'), word('R6', 'mapeia')],
    badge: word('R6', 'primeiro'),
  });

  // ---------- R7: orders waiting for a decision; the lock snaps on "trava"
  pend.render(t, {
    in: word('R7', 'tem') - 0.05, out: T_D - 0.05,
    items: [word('R7', 'tem'), word('R7', 'decisão'), word('R7', 'que')], lock: word('R7', 'trava'),
  });

  // ---------- D: service card (replaces the template CTA), dimmed under the logo flash
  svc.render(t, { in: T_D + 0.1, out: T_END - 0.12, steps: [word('D', 'conta'), G_BRAND + 0.8, word('D', 'da')], button: word('D', 'bio'), alpha: underFlash(t) });
  if (t >= G_BRAND && t < G_BRAND + 0.98) {
    const a = P(t, G_BRAND, .3), out = P(t, G_BRAND + 0.72, .25);
    const j = t < G_BRAND + 0.26 ? (rnd(Math.floor(t * 30)) - .5) * 28 : 0;
    S($('logoFlash'), clamp(a * 4) * (1 - out), j + lerp(0, -150, eIO(out)), lerp(0, -170, eIO(out)), lerp(.6, 1, eBack(a)) * lerp(1, .25, eIO(out)));
  } else S($('logoFlash'), 0);

  // ---------- cursor: clicks "Aprovar" (R5), then the end-card button
  const T_OKC = word('R5', 'aprovar'), T_ECLICK = T_END + 1.69, cur = $('cursor');
  if (t >= T_OKC - 0.5 && t < T_OKC + 0.35) {
    const m = eIO(P(t, T_OKC - 0.5, .45)), press = (t >= T_OKC - 0.04 && t < T_OKC + 0.08) ? .85 : 1;
    S(cur, clamp((t - T_OKC + 0.5) * 6) * (1 - P(t, T_OKC + 0.15, .2)), lerp(560, 165, m), lerp(1080, 790, m), press);
  } else if (t >= T_ECLICK - 0.62 && t < T_ECLICK + 0.8) {
    const m = eIO(P(t, T_ECLICK - 0.62, .55)), press = (t >= T_ECLICK && t < T_ECLICK + 0.14) ? .85 : 1;
    S(cur, clamp((t - T_ECLICK + 0.62) * 6) * (1 - P(t, T_ECLICK + 0.53, .25)), lerp(860, 600, m), lerp(1500, END_BTN_Y - 2, m), press);   // END_BTN_Y: engine.js (1112, or 978 with the safe layout)
  } else S(cur, 0);

  // ---------- end card (template)
  S($('endbg'), t >= T_END - 0.12 ? eIO(P(t, T_END - 0.12, .3)) : 0);
  if (t >= T_END - 0.12) {
    S($('end'), 1);
    let a = P(t, T_END + 0.05, .45); S($('eLogo'), clamp(a * 3), 0, (1 - eOut(a)) * 60, lerp(.7, 1, eBack(a)));
    a = P(t, T_END + 0.52, .35); S($('eT1'), clamp(a * 3), 0, (1 - eOut(a)) * 40, 1);
    a = P(t, T_END + 0.82, .35); const press = (t >= T_ECLICK && t < T_ECLICK + 0.18) ? .94 : 1;
    S($('eBtn'), clamp(a * 3), 0, (1 - eOut(a)) * 40, lerp(.7, 1, eBack(a)) * press);
    $('eRing').style.opacity = clamp((t - T_END - 1.07) * 3) * (0.75 + 0.25 * Math.sin(t * 5));
    const rp = P(t, T_ECLICK + 0.04, .5), rs = eOut(rp) * 560, rip = $('eRipple');
    rip.style.width = rip.style.height = rs + 'px'; rip.style.left = (540 - rs / 2) + 'px'; rip.style.top = (END_BTN_Y - rs / 2) + 'px';
    rip.style.opacity = rp > 0 && rp < 1 ? (1 - rp) * .8 : 0;
    a = P(t, T_ECLICK + 0.23, .35); S($('eSub'), clamp(a * 3), 0, (1 - eOut(a)) * 30, 1);
    a = P(t, T_ECLICK + 0.43, .3); S($('eChev'), clamp(a * 3), 0, Math.sin(Math.max(0, t - T_ECLICK - 0.43) * 6) * 10, 1);
  } else S($('end'), 0);
}

setup(CONTENT, scene);
