import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { lottieTextIssues, lottieTextLayers } from '../src/lint/lottie-text.ts';

const example = (name: string) => JSON.parse(readFileSync(new URL(`../examples/assets/${name}.json`, import.meta.url), 'utf8'));

test('counts the text layers a Lottie really draws', () => {
  assert.equal(lottieTextLayers(example('placeholder-check')), 0);
  assert.equal(lottieTextLayers(example('placeholder-parts')), 1);
  const nested = {
    layers: [{ ty: 0, refId: 'a' }, { ty: 0, refId: 'a' }, { ty: 5, hd: true }],
    assets: [{ id: 'a', layers: [{ ty: 5 }, { ty: 4 }] }, { id: 'unused', layers: [{ ty: 5 }] }],
  };
  assert.equal(lottieTextLayers(nested), 1);
});

test('warns on every layer that shows a Lottie with text, at the frame it enters', () => {
  const layer = (asset: string, startFrame: number) => ({ id: asset, element: { id: 'media.lottie', version: 1 }, startFrame, endFrame: 60, z: 0, props: { asset } });
  const composition = {
    scenes: [{ kind: 'layers', startFrame: 30, layers: [layer('aaaa', 0), layer('BBBB', 10)] }],
  } as unknown as ResolvedComposition;
  const issues = lottieTextIssues(composition, [{ assetId: 'aaaa', data: example('placeholder-check') }, { assetId: 'bbbb', data: example('placeholder-parts') }]);
  assert.deepEqual(issues.map((issue) => [issue.severity, issue.code, issue.path, issue.frame]), [['warning', 'lint.lottie.text_unmeasured', '/scenes/0/layers/1/props/asset', 40]]);
});
