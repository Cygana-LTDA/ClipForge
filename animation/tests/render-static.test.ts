// Renders frames of real compositions with react-dom/server (no browser, no
// DOM). This checks the composition rules and that a frame is a pure function
// of (composition, frame). Pixel-level golden frames need the renderer
// (headless-shell) and are added at integration: they will seek the same
// frames through window.__clipforge and hash the captures.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import type { ComponentRegistry } from '../src/runtime/composition.tsx';
import { validateDocument } from '../src/validate/document.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';
import { validateExample } from './helpers/example-context.ts';
import { fixturesRoot, loadContext } from './helpers/fixtures.ts';

interface RenderModule {
  components: ComponentRegistry;
  renderFrame(composition: ResolvedComposition, frame: number): string;
  assertSupported(composition: ResolvedComposition, components: ComponentRegistry, colors: Record<string, string> | undefined): void;
}

let mod: RenderModule;
before(async () => {
  mod = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

function resolveFixture(name: string): ResolvedComposition {
  const context = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
  const result = validateDocument(readFileSync(join(fixturesRoot, 'documents', 'valid', `${name}.json`), 'utf8'), context);
  assert.ok(result.composition, name);
  return result.composition;
}

const sceneOf = (html: string) => /data-cf-scene="([^"]+)"/.exec(html)?.[1];
const layersOf = (html: string) => [...html.matchAll(/data-cf-layer="([^"]+)" data-cf-local-frame="(\d+)"/g)].map((m) => [m[1], Number(m[2])]);

describe('component registry', () => {
  test('has exactly the entries of the manifest', () => {
    assert.deepEqual(Object.keys(mod.components.templates).sort(), templateEntries.map((e) => `${e.id}@${e.version}`).sort());
    assert.deepEqual(Object.keys(mod.components.elements).sort(), elementEntries.map((e) => `${e.id}@${e.version}`).sort());
  });

  // A layerRef the component does not declare in `hosts` would draw the layer twice; a hosted id in any other prop
  // type would skip the validation and only fail in the render.
  test('an element hosts exactly the layers its layerRef props name', () => {
    for (const entry of elementEntries) {
      const props: Record<string, unknown> = {};
      const refs: string[] = [];
      for (const [name, prop] of Object.entries(entry.props)) {
        const inside = prop.type === 'list' && prop.of.type === 'object' ? Object.entries(prop.of.fields).filter(([, field]) => field.type === 'layerRef').map(([field]) => field) : [];
        if (prop.type === 'layerRef') refs.push((props[name] = name));
        if (inside.length > 0) props[name] = [Object.fromEntries(inside.map((field) => [field, `${name}/${field}`]))];
        refs.push(...inside.map((field) => `${name}/${field}`));
      }
      const component = mod.components.elements[`${entry.id}@${entry.version}`] as { hosts?: (props: never) => readonly unknown[] };
      assert.deepEqual([...(component.hosts?.(props as never) ?? [])].sort(), refs.sort(), entry.id);
    }
  });
});

describe('<Composition>', () => {
  test('mounts only the active scene, with the frame relative to it', () => {
    const composition = resolveFixture('template-and-layers');
    const last = mod.renderFrame(composition, 59);
    const first = mod.renderFrame(composition, 60);
    assert.equal(sceneOf(last), 'a0000000-0000-4000-8000-000000000001');
    assert.match(last, /data-cf-local-frame="59"/);
    assert.match(last, /Se o oceano tivesse som/);
    assert.equal(sceneOf(first), 'a0000000-0000-4000-8000-000000000002');
    assert.doesNotMatch(first, /Se o oceano tivesse som/);
  });

  test('layers appear only inside their frame window, in ascending z', () => {
    const composition = resolveFixture('template-and-layers');
    // Scene 2 starts at 60; the text layer covers scene frames 15..119.
    assert.deepEqual(layersOf(mod.renderFrame(composition, 74)), [['b0000000-0000-4000-8000-000000000001', 14]]);
    assert.deepEqual(layersOf(mod.renderFrame(composition, 75)), [
      ['b0000000-0000-4000-8000-000000000001', 15],
      ['b0000000-0000-4000-8000-000000000002', 0],
    ]);
  });

  test('z ties keep array order; lower z paints first', () => {
    const composition = resolveFixture('template-and-layers');
    const scene = composition.scenes[1];
    assert.equal(scene.kind, 'layers');
    if (scene.kind !== 'layers') return;
    const swapped: ResolvedComposition = {
      ...composition,
      scenes: [composition.scenes[0], { ...scene, layers: [{ ...scene.layers[1], z: -5 }, scene.layers[0]] }],
    };
    assert.deepEqual(
      layersOf(mod.renderFrame(swapped, 100)).map(([id]) => id),
      ['b0000000-0000-4000-8000-000000000002', 'b0000000-0000-4000-8000-000000000001'],
    );
  });

  test('a frame is a pure function of (composition, frame): order does not matter', () => {
    const composition = resolveFixture('template-and-layers');
    const frames = [0, 1, 7, 30, 59, 60, 75, 179];
    const forward = frames.map((f) => mod.renderFrame(composition, f));
    const backward = [...frames].reverse().map((f) => mod.renderFrame(composition, f)).reverse();
    assert.deepEqual(forward, backward);
    assert.equal(new Set(forward.slice(0, 4)).size, 4, 'the title animates during the first frames');
  });

  test('the title is on screen from frame 0 (hook rule) and settles', () => {
    const composition = resolveFixture('title-card-minimal');
    const html0 = mod.renderFrame(composition, 0);
    assert.match(html0, />Se o oceano tivesse som</);
    assert.doesNotMatch(html0, /opacity:\s*0[;"]/);
    // Only the frame bookkeeping attributes differ once the entrance is over.
    const visual = (html: string) => html.replace(/data-cf-(?:local-)?frame="\d+"/g, '');
    assert.equal(visual(mod.renderFrame(composition, 80)), visual(mod.renderFrame(composition, 89)), 'static after the entrance');
  });

  test('brand colors and fonts are resolved, with no fallback family', () => {
    const composition = resolveFixture('template-and-layers');
    const html = mod.renderFrame(composition, 0);
    assert.match(html, /background:#101820/);
    assert.match(html, /font-family:&quot;Exo 2&quot;/);
    assert.doesNotMatch(html, /sans-serif|Arial/);
    // data.cyan is a brand token: resolved to its hex in the frame.
    assert.match(mod.renderFrame(composition, 100), /color:#00E5FF/);
  });

  test('compositions the bundle cannot draw are rejected before mounting', () => {
    const context = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
    const result = validateDocument(readFileSync(join(fixturesRoot, 'documents', 'valid', 'fixed-and-from-words.json'), 'utf8'), context);
    assert.ok(result.composition);
    assert.throws(
      () => mod.assertSupported(result.composition!, mod.components, { bg: '#000000' }),
      /^Error: runtime\.composition_unsupported: template test\.from-words@1/,
    );
    assert.throws(() => mod.assertSupported(resolveFixture('title-card-minimal'), mod.components, undefined), /runtime\.composition_unsupported: marca/);
  });
});

describe('object marks outside the scenes in perspective', () => {
  const marksOf = (example: string, frame: number) => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const { composition } = validateExample(manifest, example);
    assert.ok(composition, example);
    return new Set([...mod.renderFrame(composition, frame).matchAll(/data-cf-object="([^"]+)"/g)].map(([, name]) => name));
  };

  test('the lint knows the mascot, the device, the logo and the blocks', () => {
    const seen = new Set([0, 30, 80, 130, 180, 230].flatMap((frame) => [...marksOf('caption-modes-demo.json', frame)]));
    for (const name of ['mascote', 'aparelho']) assert.ok(seen.has(name), name);
    assert.ok(marksOf('sign-off-demo.json', 60).has('logotipo'));
    assert.ok(marksOf('gesture-demo.json', 30).has('bloco'));
  });
});
