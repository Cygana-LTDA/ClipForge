// The smallest complete ad (verticalad/scripts/material/sample_ad.py makes its media): an opening title, one
// library card tied to a word and the template's end card. Fictitious data; the design is only what is needed to test.
const CONTENT = {
  hook: [['Anúncio', 'de'], ['*exemplo']],
  endTitle: 'Fim do exemplo', endButton: 'Botão de exemplo', endSub: 'sem link',
};
const T_R1 = take('R1'), T_END = TIMING.endCard;
const USED = ['s1bg', 'hook', 'endbg', 'end', 'cap', 'glitch'];
const chip = Scenes.chip(null, { text: 'Simulação · dados fictícios', icon: 'check', tone: 'light' }, { x: 130, y: 320 });

function scene(t) {
  document.querySelectorAll('#stage > [id]').forEach(el => { if (!USED.includes(el.id) && !el.id.startsWith('scn')) S(el, 0); });
  S($('s1bg'), t < T_R1 ? 1 : 0);
  S($('hook'), t < T_R1 ? 1 : 0);
  chip.render(t, { in: word('R2', 'tudo'), out: take('B1') });
  const on = t >= T_END ? 1 : 0;
  S($('endbg'), on); S($('end'), on);
  S($('eRipple'), 0); S($('eChev'), 0);
}

setup(CONTENT, scene);
