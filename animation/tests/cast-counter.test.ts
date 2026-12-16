// cast.counter: catalog registration, the camera/projection, continuity across cuts, clock, queue, facing turns,
// the frame model (marks, safe area, no label overlap), the example and the purity of the static render.
// Pixels belong to the golden suite `cast-counter` (npm run test:golden -- --suite cast-counter).
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { templateEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { pixel } from '../src/brand/pixel.ts';
import { counterEntry, type CounterProps } from '../src/templates/cast/counter/manifest.ts';
import { cameraAt, clockMinutes, counterFrame, facingAt, formatClock, project, queueArrivals, SHOTS } from '../src/templates/cast/counter/logic.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

const color = (token: string) => (token.startsWith('#') ? token.toUpperCase() : pixel.colors[token].toUpperCase());

function props(extra: Partial<CounterProps> = {}): CounterProps {
  return {
    overline: 'Caixa parou',
    owner: {},
    device: { status: 'Parou' },
    parties: [
      { label: 'Internet', look: 'isp' },
      { label: 'Sistema', look: 'dev' },
      { label: 'Técnico', look: 'tech' },
    ],
    blame: [{ from: 'party1', to: 'party2', say: 'É o sistema.', gesture: 'point' }],
    queue: { from: 1, to: 3 },
    clock: { from: '17:40', to: '17:52' },
    camera: { from: 'wide', to: 'party1' },
    tag: 'Situação ilustrativa',
    caption: { mode: 'none' } as CounterProps['caption'],
    background: 'bg',
    ...extra,
  };
}

describe('cast.counter', () => {
  test('is in the catalog once, vertical 1080 x 1920', () => {
    assert.equal(templateEntries.filter((entry) => entry.id === 'cast.counter' && entry.version === 1).length, 1);
    assert.deepEqual(counterEntry.constraints.sizes, [{ width: 1080, height: 1920 }]);
    assert.ok(manifest.templates.some((entry) => entry.id === 'cast.counter'));
  });

  test('projection: the optical axis lands on (540, cy); farther is smaller', () => {
    const cam = { ...SHOTS.wide, pitch: 0 };
    const p = project(cam, [cam.x, cam.y, cam.z + 300]);
    assert.ok(Math.abs(p.x - 540) < 1e-9 && Math.abs(p.y - cam.cy) < 1e-9);
    assert.ok(project(cam, [0, 0, 600]).s < project(cam, [0, 0, 300]).s);
  });

  test('camera continuity: the last frame of a move matches the first frame of the next scene', () => {
    const a = cameraAt({ camera: { from: 'wide', to: 'party1' } }, 36, 37, 120);
    const b = cameraAt({ camera: { from: 'party1', to: 'party2' } }, 0, 43, 121);
    for (const key of ['x', 'y', 'z', 'pitch', 'f', 'cy'] as const) assert.ok(Math.abs(a[key] - b[key]) < 0.5, key);
  });

  test('clock: minute by minute from `from` to `to`', () => {
    assert.equal(formatClock(clockMinutes({ clock: { from: '17:40', to: '17:52' } }, 0, 60)!), '17:40');
    assert.equal(formatClock(clockMinutes({ clock: { from: '17:40', to: '17:52' } }, 59, 60)!), '17:52');
    assert.equal(formatClock(clockMinutes({ clock: { from: '23:58', to: '00:02' } }, 59, 60)!), '00:02');
  });

  test('queue: every newcomer arrives inside the scene, in order', () => {
    const arrivals = queueArrivals({ from: 3, to: 7 }, 98);
    assert.equal(arrivals.length, 4);
    for (let i = 1; i < arrivals.length; i++) assert.ok(arrivals[i] > arrivals[i - 1]);
    assert.ok(arrivals.every((a) => a >= -28 && a + 28 < 98));
  });

  test('a turn swings the facing through zero (no instant flip)', () => {
    const changes = [{ at: 10, facing: -1 as const }];
    assert.equal(facingAt(changes, 9, 1), 1);
    assert.ok(Math.abs(facingAt(changes, 12, 1)) < 1);
    assert.equal(facingAt(changes, 30, 1), -1);
  });

  test('frame model: marked texts inside the safe area, labels never overlap, overline from frame 0', () => {
    for (const frame of [0, 10, 20, 36]) {
      const model = counterFrame({ props: props(), frame, duration: 37, absoluteFrame: 84 + frame, words: [], color, prefix: 't' });
      assert.ok(model.texts.some((t) => t.mark.prop === '/overline'));
      const boxes = model.texts.filter((t) => t.box && t.size === 32).map((t) => ({ x0: t.x - (t.text.length * 32 * 0.72 + 36) / 2, x1: t.x + (t.text.length * 32 * 0.72 + 36) / 2, y: t.y }));
      for (let i = 0; i < boxes.length; i++) {
        for (let j = i + 1; j < boxes.length; j++) {
          const overlap = boxes[i].x0 < boxes[j].x1 && boxes[i].x1 > boxes[j].x0 && Math.abs(boxes[i].y - boxes[j].y) < 50;
          assert.ok(!overlap, `quadro ${frame}: rótulos sobrepostos`);
        }
      }
      for (const t of model.texts) {
        assert.ok(t.mark.prop.startsWith('/'));
        assert.ok(t.y >= 200 && t.y <= 1460, `${t.text} y ${t.y}`);
        assert.ok(t.size >= 28);
      }
    }
  });

  test('the speaker gets a bubble after its beat starts; without narration the beat falls back to 15% of the scene', () => {
    const before = counterFrame({ props: props(), frame: 2, duration: 100, absoluteFrame: 2, words: [], color, prefix: 't' });
    const after = counterFrame({ props: props(), frame: 40, duration: 100, absoluteFrame: 40, words: [], color, prefix: 't' });
    assert.ok(!before.texts.some((t) => t.mark.prop === '/blame/0/say'));
    assert.ok(after.texts.some((t) => t.mark.prop === '/blame/0/say'));
  });

  test('the example validates against the real manifest', () => {
    const result = validateExample(manifest, 'cast-counter-demo.json');
    assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), []);
    assert.ok(result.composition);
  });

  test('draws the overline on frame 0 with the lint mark, and any seek order gives the same markup', () => {
    const composition = validateExample(manifest, 'cast-counter-demo.json').composition!;
    const first = render.renderFrame(composition, 0);
    assert.ok(first.includes('data-cf-text="/overline"'), 'o texto precisa de textMark');
    const frames = [0, 30, 85, 100, 160, 249, 300, 330];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    const backward = [...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse();
    assert.deepEqual(forward, backward);
  });
});
