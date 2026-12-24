// The shared video formats (docs/index.html#contratos, `clipforge.frame-format`): the table in code against
// formats/formats.json. C# and the frontend have the same test.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { DOCUMENT_FPS, DOCUMENT_HEIGHT, DOCUMENT_WIDTH } from '../src/composition/types.ts';
import { DEFAULT_FRAME_FORMAT, FRAME_FORMAT_CONTRACT, FRAME_FORMAT_VERSION, FRAME_FORMATS, frameFormat, frameFormatForSize } from '../src/frame-formats.ts';
import { repoRoot } from './helpers/fixtures.ts';

test('the table is the one of the shared file', () => {
  const file: unknown = JSON.parse(readFileSync(join(repoRoot, 'formats', 'formats.json'), 'utf8'));
  assert.deepEqual({ contract: FRAME_FORMAT_CONTRACT, version: FRAME_FORMAT_VERSION, default: DEFAULT_FRAME_FORMAT, formats: FRAME_FORMATS }, file);
});

test('nothing said is vertical, the size of today, and an unknown name is refused', () => {
  const vertical = frameFormat();
  assert.equal(vertical, frameFormat('vertical'));
  assert.equal(vertical, frameFormat(null));
  assert.deepEqual([vertical.width, vertical.height, vertical.fps], [DOCUMENT_WIDTH, DOCUMENT_HEIGHT, DOCUMENT_FPS]);
  for (const name of ['quadrado', '', 'Horizontal'])
    assert.throws(() => frameFormat(name), { message: `Formato de vídeo desconhecido: «${name}». Use vertical ou horizontal.` });
  assert.equal(frameFormatForSize(1920, 1080), frameFormat('horizontal'));
  assert.equal(frameFormatForSize(1080, 1080), null);
  assert.throws(() => Object.assign(frameFormat('horizontal').captionArea!, { bottom: 1 }), TypeError);
});
