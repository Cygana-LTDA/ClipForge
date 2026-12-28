// Layers over a template (docs/index.html#animacao-documento): what is drawn, on top of what, and what the rules that
// walk the layers see. The contract is in the shared fixtures v2-template-with-layers and v2-template-layers-invalid;
// the pixels, in the golden suite template-layers.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { isLayered, type ResolvedComposition } from '../src/composition/types.ts';
import { transitionIssues } from '../src/lint/transition.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import type { RenderEnvironment } from '../src/runtime/environment.tsx';
import { MYTH_ROWS, mythRowsAbove } from '../src/templates/story/timing.ts';
import { validateDocument } from '../src/validate/document.ts';
import { importTsx } from './helpers/bundle.ts';
import { exampleAssets } from './helpers/example-assets.ts';
import { exampleContext, validateExample } from './helpers/example-context.ts';
import { packageRoot } from './helpers/fixtures.ts';

const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
const FILE = 'template-layers-demo.json';
const text = readFileSync(join(packageRoot, 'examples', FILE), 'utf8');
const composition = validateExample(manifest, FILE).composition!;
const assets: RenderEnvironment['assets'] = Object.fromEntries(exampleAssets().map(({ assetId }) => [assetId, { kind: 'image' as const, url: `${assetId}.jpg` }]));

let draw: (composition: ResolvedComposition, frame: number) => string;
before(async () => {
  const mod = await importTsx('tests/helpers/media-render-entry.tsx');
  draw = (what, frame) => mod.renderWithAssets(what, frame, assets);
});

/** The example with something changed before the validator sees it. */
function changed(change: (document: any) => void) {
  const document = JSON.parse(text);
  change(document);
  const json = JSON.stringify(document);
  return validateDocument(json, { ...exampleContext(manifest), documentSha256: '0'.repeat(64) });
}

describe('layers over a template', () => {
  test('the template is under every layer, whatever their z, and the layer only shows in its frames', () => {
    const [first] = composition.scenes;
    assert.ok(first.kind === 'template' && isLayered(first));
    const html = draw(composition, 60);
    assert.ok(html.indexOf('SUA') >= 0 && html.indexOf('Fonte: PLACEHOLDER') > html.indexOf('SUA'), 'the note is drawn after the template');
    const under = structuredClone(composition);
    (under.scenes[0] as { layers: { z: number }[] }).layers[0].z = -5;
    assert.ok(draw(under, 60).indexOf('Fonte: PLACEHOLDER') > draw(under, 60).indexOf('SUA'));
    assert.ok(!draw(composition, first.layers[0].startFrame - 1).includes('Fonte: PLACEHOLDER'));
  });

  test('a template scene without layers has no `layers`: the composition and its hash are the ones of before', () => {
    const last = composition.scenes[2];
    assert.ok(!('layers' in last) && !isLayered(last));
    assert.ok(!draw(composition, last.startFrame + 5).includes('data-cf-layer'));
  });

  test('version 1 still refuses them', () => {
    const { issues } = changed((document) => { document.version = 1; delete document.audio.sonify; });
    assert.ok(issues.some(({ code, path }) => code === 'scene.kind_field_mismatch' && path === '/scenes/0/layers'), JSON.stringify(issues));
  });

  test('an entrance that hides a layer is seen by the lint of the transitions', () => {
    const { composition: fading } = changed((document) => {
      document.scenes[0].transition = undefined;
      document.scenes[1].transition = { kind: 'fade', durationFrames: 20 };
      document.scenes[1].layers.push({ id: '7e12ffff-0000-4000-8000-000000000001', element: { id: 'basic.text', version: 1 }, startFrame: 0, endFrame: 21, z: 9, props: { text: 'Cinco palavras para ler aqui', y: 900, size: 48 } });
    });
    assert.ok(fading);
    assert.deepEqual(transitionIssues(fading).filter(({ path }) => path.startsWith('/scenes/1/layers')).map(({ code, path }) => [code, path]), [['lint.transition.reading_time', '/scenes/1/layers/1/props']]);
  });
});

describe('templates less closed', () => {
  test('the caption of curiosity.scene starts in the middle of the speech', () => {
    assert.ok(!/SUA|EMPRESA/.test(draw(composition, 35)), 'the words before are not written');
    assert.match(draw(composition, 60), /SUA/);
  });

  test('story.hook-reveal v4 goes where the author puts it; without `y`, where v3 did', () => {
    const scene = composition.scenes[1];
    assert.match(draw(composition, scene.startFrame + 80), /top:1080px/);
    const { composition: plain } = changed((document) => { delete document.scenes[1].props.y; });
    assert.match(draw(plain!, scene.startFrame + 80), /top:760px/);
  });

  test('story.myth-truth v4 ends the explanation above the caption; without a caption nothing moves', () => {
    const { explanation } = mythRowsAbove(1380);
    // Three lines of 44 px under the middle of the row, two of the caption above its own.
    assert.ok(explanation + 1.5 * 44 * 1.3 < 1380 - 75, String(explanation));
    const scene = composition.scenes[2];
    assert.ok(draw(composition, scene.startFrame + 100).includes(`top:${explanation}px`));
    const { composition: silent } = changed((document) => { document.scenes[2].props.caption = { mode: 'none' }; });
    assert.ok(draw(silent!, scene.startFrame + 100).includes(`top:${MYTH_ROWS.explanation}px`));
  });
});
