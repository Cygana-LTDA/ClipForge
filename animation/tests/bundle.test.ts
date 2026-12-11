// The renderer bundle must be reproducible: the API pins it by SHA-256.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bundleRuntime, HOST_PAGE } from '../scripts/build-runtime.ts';

test('runtime bundle is deterministic, classic script and self-contained', async () => {
  const first = await bundleRuntime();
  const second = await bundleRuntime();
  assert.equal(first.runtimeJs, second.runtimeJs);
  assert.equal(first.indexHtml, HOST_PAGE);
  // IIFE: module scripts are refused over file://.
  assert.doesNotMatch(first.runtimeJs, /^\s*import\s|\bexport\s*\{/m);
  assert.match(HOST_PAGE, /<script src="\.\/runtime\.js"><\/script>/);
  assert.doesNotMatch(HOST_PAGE, /type="module"|https?:\/\//);
  // No absolute paths of the build machine leak into the bytes.
  assert.doesNotMatch(first.runtimeJs, /[A-Za-z]:[\\/]Users|\/home\//);
  assert.ok(first.runtimeJs.includes('__clipforge'));
});
