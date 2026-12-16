// flow.handoff: catalog registration, the pure model (schedule, clock, words, layout), the continuity across
// phase cuts, example validation and the purity of the static render. Pixels belong to the golden suite
// `flow-handoff` (npm run test:golden -- --suite flow-handoff), recorded on the GPU machine.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { lotus } from '../src/brand/index.ts';
import { templateEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { FLOW_ICON_NAMES, iconAt } from '../src/templates/flow/handoff/icons.ts';
import {
  bubbleAnchor,
  clockText,
  handoffModel,
  hopSchedule,
  LIMBO,
  mixHex,
  partySlot,
  PREROLL,
  textWidth,
  wordClock,
  type DisplayList,
} from '../src/templates/flow/handoff/logic.ts';
import { handoffEntry, type HandoffProps } from '../src/templates/flow/handoff/manifest.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

const color = (token: string) => (token.startsWith('#') ? token.toUpperCase() : lotus.colors[token].toUpperCase());
const noWords = () => undefined;

/** Scene props of the example with the manifest defaults applied (what the component receives). */
function exampleScenes(): { name: string; duration: number; props: HandoffProps }[] {
  const composition = validateExample(manifest, 'flow-handoff-demo.json').composition!;
  return composition.scenes.map((scene) => ({ name: scene.name, duration: scene.durationFrames, props: (scene as { props: Record<string, unknown> }).props as unknown as HandoffProps }));
}

function model(props: HandoffProps, frame: number, duration: number, absoluteFrame: number, sceneStart = 1000): DisplayList {
  return handoffModel({ props, frame, duration, absoluteFrame, wordAt: noWords, color, sceneStart });
}

/** Drops the per-scene overline and tag (the author may change them at a cut). */
function comparable(list: DisplayList): DisplayList {
  return { ...list, texts: list.texts.filter((t) => t.mark.prop !== '/overline' && t.mark.prop !== '/tag') };
}

/** Same structure and strings; numbers within half a pixel (the pop springs settle asymptotically). */
function assertClose(actual: unknown, expected: unknown, path: string): void {
  if (typeof expected === 'number') {
    assert.equal(typeof actual, 'number', path);
    assert.ok(Math.abs((actual as number) - expected) <= 0.5, `${path}: ${actual} != ${expected}`);
    return;
  }
  if (Array.isArray(expected)) {
    assert.ok(Array.isArray(actual) && actual.length === expected.length, `${path}: tamanho ${JSON.stringify(actual)?.slice(0, 200)} != ${JSON.stringify(expected).slice(0, 200)}`);
    expected.forEach((item, i) => assertClose((actual as unknown[])[i], item, `${path}/${i}`));
    return;
  }
  if (expected && typeof expected === 'object') {
    assert.ok(actual && typeof actual === 'object', path);
    const keys = new Set([...Object.keys(expected), ...Object.keys(actual as object)]);
    for (const key of keys) assertClose((actual as Record<string, unknown>)[key], (expected as Record<string, unknown>)[key], `${path}/${key}`);
    return;
  }
  assert.equal(actual, expected, path);
}

describe('flow.handoff', () => {
  test('is in the catalog once, vertical 1080 x 1920, with the three new device icons', () => {
    assert.equal(templateEntries.filter((entry) => entry.id === 'flow.handoff' && entry.version === 1).length, 1);
    assert.deepEqual(handoffEntry.constraints.sizes, [{ width: 1080, height: 1920 }]);
    assert.ok(manifest.templates.some((entry) => entry.id === 'flow.handoff'));
    for (const name of ['register', 'router', 'printer']) {
      assert.ok(FLOW_ICON_NAMES.includes(name), name);
      const strokes = iconAt(name, 100, 100, 100);
      assert.ok(strokes.length > 0);
      for (const p of strokes.flat()) assert.ok(p.x >= 50 && p.x <= 150 && p.y >= 50 && p.y <= 150, `${name} fora da caixa`);
    }
    assert.deepEqual(iconAt('nope', 0, 0, 10), []);
  });

  test('hops follow the words, accelerate without them, and only the opening scene pre-rolls', () => {
    const props = exampleScenes()[1].props;
    const opening = hopSchedule(props, noWords, 0);
    assert.equal(opening[0].depart, -PREROLL);
    const later = hopSchedule(props, noWords, 500);
    assert.ok(later[0].depart > 0);
    for (let i = 1; i < later.length; i++) {
      assert.ok(later[i].depart >= later[i - 1].arrive, 'um salto começa depois do anterior chegar');
      assert.ok(later[i].travel <= later[i - 1].travel, 'cada salto é mais rápido');
    }
    const timed = hopSchedule({ ...props, hops: [{ ...props.hops[0], atWord: 7 }] }, (index) => (index === 7 ? 40 : undefined), 500);
    assert.equal(timed[0].depart, 40);
    // A hop to a party that does not exist is skipped, never drawn to a guessed place.
    assert.equal(hopSchedule({ ...props, parties: props.parties.slice(0, 2), hops: [{ to: 'party3' }] }, noWords, 500).length, 0);
  });

  test('the word clock only answers inside the scene', () => {
    const clock = wordClock([{ index: 3, startFrame: 130 }, { index: 9, startFrame: 400 }], 100, 90);
    assert.equal(clock(3), 30);
    assert.equal(clock(9), undefined);
    assert.equal(clock(undefined), undefined);
    assert.equal(clock(5), undefined);
  });

  test('the clock advances minute by minute and an invalid pair stays put', () => {
    assert.equal(clockText({ from: '17:40', to: '18:05' }, 0, 61), '17:40');
    assert.equal(clockText({ from: '17:40', to: '18:05' }, 60, 61), '18:05');
    assert.equal(clockText({ from: '23:58', to: '23:59' }, 30, 31), '23:59');
    assert.equal(clockText({ from: '18:00', to: '17:00' }, 30, 31), '18:00');
    assert.equal(clockText({ from: 'xx:yy', to: '18:00' }, 30, 31), 'xx:yy');
  });

  test('bubbles stay inside the conservative side margins and colors mix opaquely', () => {
    for (let i = 0; i < 3; i++) {
      const width = textWidth('Formata que resolve.', 32, 'body') + 44;
      const at = bubbleAnchor(partySlot(3, i), width);
      assert.ok(at.x - width / 2 >= 70 && at.x + width / 2 <= 880, `party${i + 1}`);
    }
    assert.equal(mixHex('#000000', '#FFFFFF', 0.5), '#808080');
    assert.equal(mixHex('#0A0A0A', '#BE1622', 0), '#0A0A0A');
  });

  test('the last frame of each phase equals the first frame of the next (a cut does not jump)', () => {
    const scenes = exampleScenes();
    let absolute = 0;
    for (let i = 0; i + 1 < scenes.length; i++) {
      const a = scenes[i];
      const b = scenes[i + 1];
      const boundary = absolute + a.duration;
      const end = model(a.props, a.duration - 1, a.duration, boundary, absolute);
      const start = model(b.props, 0, b.duration, boundary, boundary);
      assertClose(comparable(start), comparable(end), `${a.name} -> ${b.name}`);
      absolute = boundary;
    }
  });

  test('the bounce settles the ticket in the middle and every text carries a lint mark', () => {
    const scenes = exampleScenes();
    const settle = scenes.find((s) => s.props.settle)!;
    const list = model(settle.props, settle.duration - 1, settle.duration, 500);
    const ticket = list.texts.find((t) => t.mark.prop === '/ticket/text')!;
    assert.equal(Math.round(ticket.x), LIMBO.x);
    assert.equal(Math.round(ticket.y), LIMBO.y);
    for (const scene of scenes) {
      for (const frame of [0, Math.floor(scene.duration / 2), scene.duration - 1]) {
        for (const text of model(scene.props, frame, scene.duration, 500).texts) {
          assert.ok(text.mark.prop.startsWith('/'), `${scene.name}: ${text.text}`);
          assert.ok(text.size >= 24 || text.scale < 1, `${scene.name}: ${text.text} ${text.size}px`);
        }
      }
    }
  });

  test('the example validates against the real manifest, with the lotus kit', () => {
    const result = validateExample(manifest, 'flow-handoff-demo.json');
    assert.deepEqual(result.issues.filter((issue) => issue.severity === 'error'), []);
    assert.ok(result.composition);
    const doc = JSON.parse(readFileSync(join(packageRoot, 'examples', 'flow-handoff-demo.json'), 'utf8'));
    assert.equal(doc.brand, 'lotus');
  });

  test('draws the overline on frame 0 with the lint mark, and any seek order gives the same markup', () => {
    const composition = validateExample(manifest, 'flow-handoff-demo.json').composition!;
    const first = render.renderFrame(composition, 0);
    assert.ok(first.includes('data-cf-text="/overline"'), 'o sobretítulo precisa de textMark');
    assert.ok(first.includes('data-cf-text="/patient/label"'));
    const frames = [0, 6, 80, 200, 300, 400, 500, 600, 700];
    const forward = frames.map((frame) => render.renderFrame(composition, frame));
    const backward = [...frames].reverse().map((frame) => render.renderFrame(composition, frame)).reverse();
    assert.deepEqual(forward, backward);
  });
});
