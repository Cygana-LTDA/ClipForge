// Stub of the runtime bundle for the renderer integration test. It implements
// the window.__clipforge v1 contract (docs/index.html#animacao-runtime) with
// plain DOM: every pixel is a function of (composition, frame) only.
//
// Test hooks read from composition.scenes[0].props (the real runtime ignores
// them, this stub is never shipped):
//   stubNetworkProbe: URL fetched during ready (tests render.request_blocked)
//   stubSeekThrowsAt: frame whose seek rejects (tests render.runtime_error)
//   stubOpaqueFrom, stubOpaqueTo: frames painted from edge to edge in the overlay profile
// boot.background === 'transparent' (overlay profile) leaves html and body
// unpainted, like the real runtime: only the boxes and the texts draw pixels.
(() => {
  'use strict';
  const boot = window.__clipforgeBoot;
  const props = boot?.composition?.scenes?.[0]?.props ?? {};
  const transparent = boot?.background === 'transparent';
  if (transparent) document.documentElement.style.background = 'transparent';
  let busy = false;
  let boxes = [];
  let label = null;
  let sub = null;

  const ready = (async () => {
    if (!boot) throw new Error('runtime.boot_missing: window.__clipforgeBoot ausente');
    for (const font of boot.fonts) {
      const face = new FontFace('cf-' + font.token.replace(/\./g, '-'), 'url("' + font.url + '")', { weight: font.weight, style: font.style });
      try {
        await face.load();
      } catch (error) {
        throw new Error('runtime.font_load_failed: ' + font.token + ' (' + error.message + ')');
      }
      document.fonts.add(face);
    }
    if (props.stubNetworkProbe) {
      try { await fetch(props.stubNetworkProbe); } catch { /* the renderer reports the block */ }
    }
    const stage = document.getElementById('stage');
    for (let index = 0; index < 12; index++) {
      const box = document.createElement('div');
      box.className = 'box';
      stage.appendChild(box);
      boxes.push(box);
    }
    label = document.createElement('div');
    label.id = 'label';
    label.style.fontFamily = boot.fonts.length ? '"cf-display", sans-serif' : 'sans-serif';
    label.style.fontWeight = '800';
    stage.appendChild(label);
    sub = document.createElement('div');
    sub.id = 'sub';
    sub.style.fontFamily = boot.fonts.length ? '"cf-body", sans-serif' : 'sans-serif';
    stage.appendChild(sub);
  })();

  function draw(frame) {
    const hue = (frame * 4) % 360;
    const painted = !transparent || (frame >= props.stubOpaqueFrom && frame < props.stubOpaqueTo);
    document.body.style.background = painted ? 'hsl(' + hue + ', 45%, 18%)' : 'transparent';
    boxes.forEach((box, index) => {
      const x = (frame * 11 + index * 83) % 920;
      const y = 120 + index * 140 + Math.round(40 * Math.sin((frame + index * 7) / 9));
      box.style.transform = 'translate(' + x + 'px, ' + y + 'px) rotate(' + ((frame * 3 + index * 30) % 360) + 'deg)';
      box.style.background = 'hsl(' + ((hue + index * 30) % 360) + ', 80%, 60%)';
    });
    label.textContent = 'Quadro ' + frame;
    sub.textContent = 'ClipForge · ' + (frame / 30).toFixed(2) + ' s';
    sub.style.color = 'hsl(' + ((hue + 180) % 360) + ', 90%, 70%)';
  }

  window.__clipforge = {
    contractVersion: 1,
    durationFrames: boot ? boot.composition.durationFrames : 0,
    ready,
    async seek(frame) {
      if (busy) throw new Error('runtime.seek_concurrent: seek anterior ainda pendente');
      if (!Number.isInteger(frame) || frame < 0 || frame >= this.durationFrames) throw new Error('runtime.seek_out_of_range: ' + frame);
      busy = true;
      try {
        await ready;
        if (props.stubSeekThrowsAt === frame) throw new Error('stub: falha simulada no quadro ' + frame);
        draw(frame);
      } finally {
        busy = false;
      }
    },
  };
})();
