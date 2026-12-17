// Minimal overlay of the Cenário 3D pilot (F2): the room and the person carry the piece, so the
// overlay only has the template's hook words and a plain end card. Fictitious data: the line of R1
// is provisional (not approved) and the button text is a placeholder.

const CONTENT = {
  brandName: 'Pixel',
  hook: [['Segunda-feira,'], ['nove', 'da', 'manhã']],
  endTitle: 'Rede <span class="hl-accent">organizada</span>',
  endButton: 'Fale com a Pixel',
  endSub: '<span class="muted">texto provisório</span>',
};

const T_END = TIMING.endCard, T_R1 = take('R1');
// Template elements this piece never shows (the overlay starts with all of them visible).
const UNUSED = ['vignette', 'glowProblem', 'glowBrand', 'leak', 'phone', 'chipProblem', 'chipBrand', 'logoFlash',
  'chipNext', 'tcBack', 'timecard', 'panel', 'badgeOk', 'cta', 'cursor', 'glitch'];

function scene(t) {
  UNUSED.forEach(id => S($(id), 0));
  // the intro background and hook words leave as the room comes in
  S($('s1bg'), t < T_R1 - 0.25 ? 1 : 1 - eIO(P(t, T_R1 - 0.25, .3)));
  document.querySelectorAll('#hook .w').forEach(el => { const out = P(t, T_R1 - 0.3, .3); S(el, 1 - out, 0, -out * 40, 1); });
  S($('endbg'), t >= T_END - 0.12 ? eIO(P(t, T_END - 0.12, .3)) : 0);
  if (t >= T_END - 0.12) {
    S($('end'), 1);
    let a = P(t, T_END + 0.05, .45); S($('eLogo'), clamp(a * 3), 0, (1 - eOut(a)) * 60, lerp(.7, 1, eBack(a)));
    a = P(t, T_END + 0.52, .35); S($('eT1'), clamp(a * 3), 0, (1 - eOut(a)) * 40, 1);
    a = P(t, T_END + 0.82, .35); S($('eBtn'), clamp(a * 3), 0, (1 - eOut(a)) * 40, lerp(.7, 1, eBack(a)));
    a = P(t, T_END + 1.1, .35); S($('eSub'), clamp(a * 3), 0, (1 - eOut(a)) * 30, 1);
  } else S($('end'), 0);
}

setup(CONTENT, scene);
