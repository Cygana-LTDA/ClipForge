// The horizontal frame through the renderer: size of the page, of the capture, of the extracted video and of the overlay.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { FRAME_FORMATS } from '../../../src/frame-formats.ts';
import { overlayProbeMismatches } from '../../lib/ffmpeg.mjs';
import { chromiumArgs } from '../../lib/flags.mjs';
import { captureSize, FORMATS, formatOf, HORIZONTAL } from '../../lib/format.mjs';
import { validateRenderInput } from '../../lib/validate.mjs';
import { videoFrameArgs } from '../../lib/video-frames.mjs';

test('a tabela é a de src/frame-formats.ts, e o documento v1 só tem a vertical', () => {
  assert.deepEqual(FORMATS.map(({ name, width, height }) => [name, width, height]), FRAME_FORMATS.map(({ name, width, height }) => [name, width, height]));
  assert.equal(formatOf({ version: 2, width: 1920, height: 1080 }), HORIZONTAL);
  assert.equal(formatOf({ version: 1, width: 1920, height: 1080 }), null);
  assert.equal(formatOf({ version: 2, width: 1080, height: 1080 }), null);
});

test('na horizontal a janela, o rascunho e o vídeo extraído têm a tela deitada', () => {
  assert.ok(chromiumArgs({ gpuMode: 'software', beginFrame: false, layout: HORIZONTAL }).includes('--window-size=1920,1080'));
  assert.deepEqual(captureSize(HORIZONTAL, 0.6666667), { outputWidth: 1280, outputHeight: 720 });
  assert.match(videoFrameArgs({ input: 'a.mp4', outputDir: 'b', length: 1, frame: HORIZONTAL }).join(' '), /min\(1920\\,iw\):h=min\(1080\\,ih\)/);
  const probe = { videoStreams: 1, audioStreams: 0, durationSeconds: 3, video: { codec: 'png', width: 1920, height: 1080, pixFmt: 'rgba', rFrameRate: 30, avgFrameRate: 30, frames: 90 } };
  assert.deepEqual(overlayProbeMismatches(probe, { width: 1920, height: 1080, frames: 90 }), []);
  assert.equal(overlayProbeMismatches(probe, { frames: 90 }).length, 2);
});

test('a entrada horizontal vale com a captura do seu tamanho, e a troca de medidas é recusada', () => {
  const input = JSON.parse(readFileSync(new URL('../../../fixtures/render-input/draft.json', import.meta.url), 'utf8'));
  const paths = () => {
    const { issues } = validateRenderInput(input);
    return issues.map(issue => issue.path).sort();
  };
  Object.assign(input.composition, { version: 2, music: null, sonify: null, width: 1920, height: 1080 });
  assert.deepEqual(paths(), ['$.capture.outputHeight', '$.capture.outputWidth']);
  Object.assign(input.capture, { outputWidth: 1280, outputHeight: 720 });
  assert.deepEqual(paths(), []);
  input.composition.height = 1200;
  assert.deepEqual(paths(), ['$.composition.height']);
});
