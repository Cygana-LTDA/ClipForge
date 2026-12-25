// Menu, filtro e botão de copiar da referência de arquitetura (docs/index.html).
const body = document.body;
const menuButton = document.querySelector('.menu-button');
const sidebar = document.querySelector('.sidebar');
const links = [...sidebar.querySelectorAll('nav a')];
const sections = [...document.querySelectorAll('.doc-section')];
const search = document.querySelector('#doc-search');
const empty = document.querySelector('.sem-resultado');

function setMenu(open) {
  body.classList.toggle('nav-open', open);
  menuButton.setAttribute('aria-expanded', String(open));
}
menuButton.addEventListener('click', () => setMenu(!body.classList.contains('nav-open')));
sidebar.addEventListener('click', event => { if (event.target.closest('a')) setMenu(false); });
addEventListener('keydown', event => {
  if (event.key !== 'Escape' || !body.classList.contains('nav-open')) return;
  setMenu(false);
  menuButton.focus();
});

// O sumário aponta também para títulos dentro das seções (motor, cenário, estúdio), então
// a posição sai do último alvo que já passou do topo, e não da seção visível.
const targets = links
  .map(link => ({ link, target: document.getElementById(link.hash.slice(1)) }))
  .filter(item => item.target)
  .sort((a, b) => (a.target.compareDocumentPosition(b.target) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
let queued = false;
let current = null;
function markCurrent() {
  queued = false;
  const limit = innerHeight * .3;
  let next = null;
  for (const item of targets) {
    if (!item.target.getClientRects().length) continue;
    if (item.target.getBoundingClientRect().top > limit) break;
    next = item.link;
  }
  if (next === current) return;
  current?.classList.remove('active');
  current?.removeAttribute('aria-current');
  current = next;
  if (!current) return;
  current.classList.add('active');
  current.setAttribute('aria-current', 'true');
  // Rola só o sumário: scrollIntoView moveria também a página que a pessoa está lendo.
  const box = sidebar.getBoundingClientRect();
  const item = current.getBoundingClientRect();
  if (item.top < box.top || item.bottom > box.bottom) sidebar.scrollTop += item.top - box.top - box.height / 3;
}
function queueMark() {
  if (queued) return;
  queued = true;
  requestAnimationFrame(markCurrent);
}
addEventListener('scroll', queueMark, { passive: true });
addEventListener('resize', queueMark);
markCurrent();

function applyFilter() {
  const query = search.value.trim().toLocaleLowerCase('pt-BR');
  let shown = 0;
  sections.forEach(section => {
    const haystack = `${section.dataset.title || ''} ${section.textContent}`.toLocaleLowerCase('pt-BR');
    const match = !query || haystack.includes(query);
    section.classList.toggle('search-hidden', !match);
    if (match) shown += 1;
  });
  body.classList.toggle('buscando', Boolean(query));
  empty.hidden = shown > 0;
  if (query) scrollTo({ top: 0, behavior: 'instant' });
  queueMark();
}
search.addEventListener('input', applyFilter);
// Com o filtro ligado, o alvo de um link pode estar escondido: limpar antes deixa a âncora funcionar.
document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || !search.value) return;
  search.value = '';
  applyFilter();
});

document.querySelectorAll('.copy').forEach(button => {
  button.addEventListener('click', async () => {
    const code = button.parentElement.querySelector('code').innerText;
    await navigator.clipboard.writeText(code);
    const original = button.textContent;
    button.textContent = 'Copiado';
    setTimeout(() => { button.textContent = original; }, 1200);
  });
});
