// The data family on the horizontal: what the arrangement decides without pixels. The pixels are in the suite `horizontal-data`.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { wideRows } from '../src/elements/data/bar-reveal/logic.ts';
import { listRows } from '../src/elements/data/progress-ring/logic.ts';
import { LANE_SLOTS, laneOutside, laneStart } from '../src/elements/data/timeline-scroll/logic.ts';
import { frameFormat } from '../src/frame-formats.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

const { textArea, captionArea } = frameFormat('horizontal');

describe('medidas da tela deitada', () => {
  test('todas as barras e itens cabem acima da legenda, e o anel mantém 40 px', () => {
    const room = captionArea!.top - textArea!.top;
    for (let count = 2; count <= 6; count++) assert.ok(wideRows(count).row * count <= room && wideRows(count).bar >= 40, `${count} barras`);
    for (let count = 2; count <= 8; count++) assert.ok(listRows(count).row * count <= room && listRows(count).size >= 40, `${count} itens`);
  });

  test('a linha do tempo mostra sempre três cards, e o atual é um deles', () => {
    assert.deepEqual([0, 1, 1.5, 2, 3, 4].map((position) => laneStart(position, 5)), [0, 0, 0.5, 1, 2, 2]);
    for (const count of [2, 3, 5, 8]) {
      for (let current = 0; current < count; current++) {
        const start = laneStart(current, count);
        const shown = Array.from({ length: count }, (_, i) => i).filter((i) => laneOutside(i, start, count) === 0);
        assert.equal(shown.length, Math.min(LANE_SLOTS, count));
        assert.ok(shown.includes(current));
      }
    }
  });
});

describe('exemplo horizontal-data', () => {
  let manifest: AnimationManifest;
  let render: { renderFrame(composition: ResolvedComposition, frame: number): string };
  before(async () => {
    manifest = JSON.parse(generateManifestText());
    render = await importTsx('tests/helpers/render-entry.tsx');
  });

  test('vale sem aviso, e o mesmo dado tem a mesma proporção nas duas telas', () => {
    const { composition, issues } = validateExample(manifest, 'horizontal-data-demo.json');
    assert.deepEqual(issues, []);
    const shares = (size: { width: number; height: number }) => {
      const html = render.renderFrame({ ...composition!, ...size }, 109);
      // Track and bar of each row, in this order; the ground is as wide as the screen.
      const widths = [...html.matchAll(/width:([\d.]+)px;height:\d+px;background/g)].map((match) => Number(match[1])).filter((width) => width !== size.width);
      return widths.flatMap((width, i) => (i % 2 === 1 ? [Number((width / widths[i - 1]).toFixed(3))] : []));
    };
    assert.deepEqual(shares({ width: 1920, height: 1080 }), [1, 27 / 32, 21 / 32, 0.5, 9 / 32, 0.125].map((share) => Number(share.toFixed(3))));
    assert.deepEqual(shares({ width: 1080, height: 1920 }), shares({ width: 1920, height: 1080 }));
  });

  test('o texto do marco anda com o card, e a unidade das barras tem 40 px', () => {
    const { composition } = validateExample(manifest, 'horizontal-data-demo.json');
    const cards = (frame: number) => [...render.renderFrame(composition!, frame).matchAll(/data-cf-text="\/items\/\d\/title"[^>]*data-cf-moves="\/scroll"/g)].length;
    // Stopped, in the middle of the scroll, stopped again.
    assert.deepEqual([349, 353, 360].map(cards), [3, 4, 3]);
    assert.match(render.renderFrame(composition!, 109), /font-size:40px">[^<]/);
  });

  test('versão antiga do DataSound e do gráfico recusa a tela deitada', () => {
    const old = [...manifest.templates, ...manifest.elements].filter(({ id, version }) => (id.startsWith('data-sound.') && version < 3) || (id === 'data.line-chart' && version === 1));
    assert.equal(old.length, 5);
    for (const entry of old) assert.ok(entry.constraints.sizes.every(({ width }) => width === 1080), `${entry.id}@${entry.version}`);
  });
});
