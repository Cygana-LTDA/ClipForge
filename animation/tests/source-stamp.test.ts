// The record of what dist/ was built from (scripts/lib/source-stamp.ts). The API makes the same hash in C#: the case of
// this file, with the hash written down, is also in AnimationBuildStampTests.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { sourceStamp, writeSourceStamp } from '../scripts/lib/source-stamp.ts';

const EXPECTED = 'aca0cdb0b4f901bae48e3a64e2d9eff20ed45bd81471f0eb525099baedac349b';

test('the stamp is the names and the texts, whatever the line endings of the checkout', (t) => {
  const root = mkdtempSync(join(tmpdir(), 'clipforge-stamp-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const src = join(root, 'src');
  mkdirSync(join(src, 'a'), { recursive: true });
  writeFileSync(join(src, 'a', 'b.ts'), 'linha 1\r\nlinha 2\r\n');
  writeFileSync(join(src, 'Z.ts'), 'ação\n');
  assert.equal(sourceStamp(src), EXPECTED);
  writeFileSync(join(src, 'a', 'b.ts'), 'linha 1\nlinha 2\n');
  assert.equal(sourceStamp(src), EXPECTED);

  const read = () => JSON.parse(readFileSync(join(root, 'dist', 'animation.sources.json'), 'utf8'));
  writeSourceStamp(root, 'manifest');
  assert.deepEqual(read(), { manifest: EXPECTED });
  writeFileSync(join(src, 'Z.ts'), 'outra\n');
  writeSourceStamp(root, 'runtime');
  assert.equal(read().manifest, EXPECTED, 'the build that did not run keeps its record');
  assert.notEqual(read().runtime, EXPECTED);
});
