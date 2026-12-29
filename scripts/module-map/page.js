// The address says which module is open (#modulo-audio): a click only follows a link, so Back, a sent link and a new tab work by themselves.
(() => {
  const CLOSED = '#modulos';                            // no element has this id: closing does not scroll the page
  const map = document.querySelector('.mapa');
  const wide = matchMedia('(min-width: 1280px)');
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const modules = [...map.querySelectorAll('.modulo')];
  const balloon = module => module.querySelector('.balao');
  const panel = module => module.querySelector('.detalhe');
  const asked = () => modules.find(module => '#' + panel(module).id === decodeURIComponent(location.hash));
  let open = null;
  let moving = null;

  for (const module of modules) {
    balloon(module).setAttribute('aria-expanded', 'false');
    balloon(module).setAttribute('aria-controls', panel(module).id);
    panel(module).setAttribute('role', 'dialog');
    panel(module).setAttribute('aria-modal', 'true');
  }

  function place() {
    if (!open) return;
    const box = panel(open);
    map.style.minHeight = box.style.left = box.style.top = '';
    if (!wide.matches) return;
    const from = balloon(open);
    const left = from.offsetLeft + from.offsetWidth / 2 - box.offsetWidth / 2;
    const top = Math.max(0, Math.min(from.offsetTop, map.offsetHeight - box.offsetHeight));
    box.style.left = Math.max(0, Math.min(left, map.clientWidth - box.offsetWidth)) + 'px';
    box.style.top = top + 'px';
    map.style.minHeight = top + box.offsetHeight + 'px';
  }

  // The place of the balloon, as a cut of the panel: growing the cut shows the panel without stretching its letters.
  function closedShape(module, rect) {
    const box = panel(module).getBoundingClientRect();
    const cut = [rect.top - box.top, box.right - rect.right, box.bottom - rect.bottom, rect.left - box.left].map(n => Math.max(0, n) + 'px');
    return `inset(${cut.join(' ')} round 14px)`;
  }

  function move(module, rect, growing) {
    if (calm.matches || !panel(module).animate) return null;
    const shapes = [closedShape(module, rect), 'inset(0px round 20px)'];
    return panel(module).animate({ clipPath: growing ? shapes : shapes.reverse(), opacity: growing ? [.4, 1] : [1, .2] },
      { duration: growing ? 240 : 150, easing: 'cubic-bezier(.2, .8, .2, 1)' });
  }

  function hide(module) {
    module.classList.remove('aberto');
    balloon(module).setAttribute('aria-expanded', 'false');
    map.style.minHeight = '';
  }

  function show(module) {
    moving?.finish();
    const before = open;
    if (before === module) return;
    const rect = module && balloon(module).getBoundingClientRect();
    if (before && module) hide(before);
    open = module;
    document.body.classList.toggle('com-aberto', !!module);
    for (const outside of document.querySelectorAll('.topo, .balao')) outside.inert = !!module;
    look(null);
    if (module) {
      module.classList.add('aberto');
      balloon(module).setAttribute('aria-expanded', 'true');
      place();
      const now = balloon(module).getBoundingClientRect();
      move(module, wide.matches ? now : { ...plain(panel(module)), bottom: panel(module).getBoundingClientRect().top + rect.height }, true);
      panel(module).querySelector('h3').focus({ preventScroll: true });
      bring(panel(module));
      return;
    }
    const end = () => {
      moving = null;
      hide(before);
      balloon(before).focus({ preventScroll: true });
      bring(balloon(before));
    };
    moving = wide.matches ? move(before, balloon(before).getBoundingClientRect(), false) : null;
    if (moving) moving.onfinish = end; else end();
  }

  const plain = element => {
    const { top, right, bottom, left } = element.getBoundingClientRect();
    return { top, right, bottom, left };
  };

  function bring(element) {
    const { top, bottom, height } = element.getBoundingClientRect();
    if (top >= 0 && bottom <= innerHeight) return;
    const by = top < 0 || height > innerHeight ? top - 12 : bottom - innerHeight + 12;
    scrollBy({ top: by, behavior: calm.matches ? 'auto' : 'smooth' });
  }

  // On the closed map, only the lines of the balloon under the mouse or with the focus.
  function look(module) {
    const name = module?.dataset.modulo;
    map.classList.toggle('olhando', !!name);
    const uses = new Set(), by = new Set();
    for (const line of map.querySelectorAll('.fio')) {
      const { de, para } = line.dataset;
      line.classList.toggle('usa', de === name);
      line.classList.toggle('usado', para === name);
      if (de === name) uses.add(para);
      if (para === name) by.add(de);
    }
    for (const other of modules) {
      other.classList.toggle('olhado', other === module);
      other.classList.toggle('usa', uses.has(other.dataset.modulo));
      other.classList.toggle('usado', by.has(other.dataset.modulo));
    }
  }

  const close = () => { location.hash = CLOSED; };
  for (const module of modules) {
    const link = balloon(module);
    link.addEventListener('pointerenter', event => { if (event.pointerType === 'mouse' && !open) look(module); });
    link.addEventListener('pointerleave', () => { if (!open) look(null); });
    link.addEventListener('focus', () => { if (!open && link.matches(':focus-visible')) look(module); });
    link.addEventListener('blur', () => { if (!open) look(null); });
  }
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && open) close(); });
  document.addEventListener('click', event => { if (open && !panel(open).contains(event.target)) close(); });
  addEventListener('hashchange', () => show(asked() ?? null));
  addEventListener('resize', place);
  show(asked() ?? null);
})();
