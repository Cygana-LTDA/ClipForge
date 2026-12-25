// Lint profile of the renderer: input validation, the PNG decoder the lint
// reads captures with, the motion-pass input and the TypeScript analyzers it
// loads. The browser part runs in the opt-in E2E lint test.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { crc32, deflateSync } from 'node:zlib';
import { inOrder, lintPlan, LINT_WORKERS, motionInput, MOTION_DEVICE_SCALE } from '../../lib/lint.mjs';
import { decodePng, opaqueToRgba } from '../../lib/png.mjs';
import { validateRenderInput } from '../../lib/validate.mjs';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'fixtures', 'render-input');
const load = name => JSON.parse(readFileSync(path.join(FIXTURES, name + '.json'), 'utf8'));
const paths = input => validateRenderInput(input).issues.map(issue => issue.path);

test('fixture lint.json é válida', () => {
  assert.deepEqual(validateRenderInput(load('lint')).issues, []);
});

test('perfil lint: sem job, plano vazio, sem encoder nem áudio, PNG 1080x1920', () => {
  const input = load('lint');
  input.jobId = '0b000000-0000-4000-8000-000000000001';
  input.plan = load('draft').plan;
  input.encoder = { preference: ['libx264'] };
  input.audio = load('delivery').audio ?? { narration: { path: 'C:/x/n.wav', sha256: 'a'.repeat(64), durationSeconds: 1 } };
  input.capture.format = 'jpeg';
  const found = paths(input);
  for (const expected of ['$.jobId', '$.plan.workers', '$.encoder', '$.audio', '$.capture.format']) assert.ok(found.includes(expected), expected + ' em ' + found);
});

test('perfil lint: amostras crescentes, sem repetição, até durationFrames', () => {
  const input = load('lint');
  input.frames = [0, 10, 10];
  assert.ok(paths(input).includes('$.frames[2]'));
  input.frames = [0, 150];
  assert.ok(paths(input).includes('$.frames[1]'));
  input.frames = Array.from({ length: 150 }, (_, frame) => frame);
  assert.deepEqual(paths(input), []);
  input.frames = Array.from({ length: 151 }, (_, frame) => frame);
  assert.deepEqual(paths(input), ['$.frames']);
  input.frames = [];
  assert.deepEqual(paths(input), ['$.frames']);
});

test('perfil lint: saídas lintPath e frameHashesPath dentro de workDir', () => {
  const input = load('lint');
  input.output.framesDir = input.workDir + '/frames';
  assert.ok(paths(input).includes('$.output.framesDir'));
  const outside = load('lint');
  outside.output.lintPath = 'C:/elsewhere/lint.json';
  assert.ok(paths(outside).includes('$.output.lintPath'));
  const same = load('lint');
  same.output.frameHashesPath = same.output.lintPath;
  assert.ok(paths(same).includes('$.output.frameHashesPath'));
  const missing = load('lint');
  delete missing.output.lintPath;
  assert.ok(paths(missing).includes('$.output.lintPath'));
});

test('frames só existe nos perfis frame e lint', () => {
  const input = load('draft');
  input.frames = [0];
  assert.ok(paths(input).includes('$.frames'));
});

test('passada de movimento: mesma entrada em escala 0,25 (270x480)', () => {
  const input = load('lint');
  const small = motionInput(input);
  assert.equal(MOTION_DEVICE_SCALE, 0.25);
  assert.deepEqual([small.capture.deviceScaleFactor, small.capture.outputWidth, small.capture.outputHeight], [0.25, 270, 480]);
  assert.equal(small.composition, input.composition);
  assert.equal(input.capture.deviceScaleFactor, 1, 'a entrada original não muda');
  const { capture } = motionInput({ ...input, composition: { ...input.composition, version: 2, width: 1920, height: 1080 } });
  assert.deepEqual([capture.outputWidth, capture.outputHeight], [480, 270]);
});

test('plano do lint: cada quadro num trecho só, igual em qualquer máquina, com a memória limitada', () => {
  const limits = { min: 100, max: 600 };
  for (const count of [1, 99, 100, 101, 810, 2401, 18735]) {
    const { workers, chunks } = lintPlan(count, limits);
    assert.deepEqual(chunks.flatMap(({ startFrame, endFrame }) => Array.from({ length: endFrame - startFrame }, (_, k) => startFrame + k)), Array.from({ length: count }, (_, k) => k));
    assert.ok(chunks.every(({ index, worker, startFrame, endFrame }) => worker === index % LINT_WORKERS && worker < workers && endFrame - startFrame <= limits.max));
    assert.equal(new Set(chunks.map(({ worker }) => worker)).size, workers, 'nenhum navegador sem trabalho');
  }
  assert.equal(lintPlan(80, limits).workers, 1, 'um trecho pequeno não abre outro navegador');
});

test('o que chega fora de ordem é entregue em ordem, sem esperar o fim', () => {
  const taken = [];
  const arrive = inOrder(item => taken.push(item));
  arrive(2, 'c');
  arrive(1, 'b');
  assert.deepEqual(taken, []);
  arrive(0, 'a');
  assert.deepEqual(taken, ['a', 'b', 'c']);
  arrive(3, 'd');
  assert.deepEqual(taken, ['a', 'b', 'c', 'd']);
});

test('os analisadores em TypeScript carregam no Node do renderer', async () => {
  const analyze = await import('../../../src/lint/analyze.ts');
  const motion = await import('../../../src/lint/motion.ts');
  assert.equal(typeof analyze.LayoutLint, 'function');
  assert.equal(typeof motion.MotionLint, 'function');
  assert.equal(motion.MOTION_SCALE, MOTION_DEVICE_SCALE, 'a escala da passada de movimento é a mesma no renderer e nas regras');
});

// PNG writer for the tests: every row uses `filters[y % filters.length]`.
function encodePng(width, height, channels, pixels, filters) {
  const stride = width * channels;
  const raw = Buffer.alloc(height * (stride + 1));
  const at = (x, y) => (y < 0 || x < 0 ? 0 : pixels[y * stride + x]);
  const paeth = (a, b, c) => {
    const p = a + b - c;
    const pa = Math.abs(p - a); const pb = Math.abs(p - b); const pc = Math.abs(p - c);
    return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
  };
  for (let y = 0; y < height; y++) {
    const filter = filters[y % filters.length];
    raw[y * (stride + 1)] = filter;
    for (let x = 0; x < stride; x++) {
      const value = pixels[y * stride + x];
      const left = at(x - channels, y);
      const up = at(x, y - 1);
      const upLeft = at(x - channels, y - 1);
      const predicted = [0, left, up, (left + up) >> 1, paeth(left, up, upLeft)][filter];
      raw[y * (stride + 1) + 1 + x] = (value - predicted) & 0xff;
    }
  }
  const chunk = (type, data) => {
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    return Buffer.concat([length, Buffer.from(type, 'latin1'), data, Buffer.alloc(4)]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header[8] = 8;
  header[9] = channels === 4 ? 6 : 2;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', header), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}

test('PNG: decodifica RGB e RGBA com os cinco filtros', () => {
  for (const channels of [3, 4]) {
    const width = 7;
    const height = 10;
    const pixels = Uint8Array.from({ length: width * height * channels }, (_, index) => (index * 37 + (index >> 3) * 11) & 0xff);
    // Each filter also in the first row, which has nothing above it.
    for (const filters of [[0, 1, 2, 3, 4], [1, 4, 3, 2, 0], [2, 1], [3, 3, 4], [4]]) {
      const decoded = decodePng(encodePng(width, height, channels, pixels, filters));
      assert.deepEqual([decoded.width, decoded.height, decoded.channels], [width, height, channels]);
      assert.deepEqual(Array.from(decoded.data), Array.from(pixels), 'filtros ' + filters);
    }
  }
});

test('PNG: quadro opaco sem canal alpha vira RGBA com os mesmos pixels', () => {
  const [width, height] = [7, 10];
  const pixels = Uint8Array.from({ length: width * height * 3 }, (_, index) => (index * 37 + (index >> 3) * 11) & 0xff);
  const rgb = encodePng(width, height, 3, pixels, [0, 1, 2, 3, 4]);
  // Chromium writes the colour space before the pixels: it has to survive.
  const srgb = Buffer.from([0, 0, 0, 1, 0x73, 0x52, 0x47, 0x42, 0, 0xae, 0xce, 0x1c, 0xe9]);
  const converted = opaqueToRgba(Buffer.concat([rgb.subarray(0, 33), srgb, rgb.subarray(33)]));
  const decoded = decodePng(converted);
  assert.deepEqual([decoded.width, decoded.height, decoded.channels], [width, height, 4]);
  assert.deepEqual(Array.from(decoded.data), Array.from({ length: width * height * 4 }, (_, i) => (i % 4 === 3 ? 255 : pixels[Math.floor(i / 4) * 3 + (i % 4)])));
  const types = [];
  for (let offset = 8; offset < converted.length;) {
    const length = converted.readUInt32BE(offset);
    types.push(converted.toString('latin1', offset + 4, offset + 8));
    assert.equal(converted.readUInt32BE(offset + 8 + length), crc32(converted.subarray(offset + 4, offset + 8 + length)), 'CRC de ' + types.at(-1));
    offset += 12 + length;
  }
  assert.deepEqual(types, ['IHDR', 'sRGB', 'IDAT', 'IEND']);
});

test('PNG: o que já tem alpha, ou uma cor transparente, não é convertido', () => {
  assert.throws(() => opaqueToRgba(encodePng(2, 2, 4, new Uint8Array(16), [0])), /já tem canal alpha/);
  const rgb = encodePng(2, 2, 3, new Uint8Array(12), [0]);
  const trns = Buffer.from([0, 0, 0, 6, 0x74, 0x52, 0x4e, 0x53, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  assert.throws(() => opaqueToRgba(Buffer.concat([rgb.subarray(0, 33), trns, rgb.subarray(33)])), /tRNS/);
});

test('PNG: assinatura, profundidade e filtro inválidos são recusados', () => {
  assert.throws(() => decodePng(Buffer.from('not a png at all, definitely not')), /assinatura/);
  const png = encodePng(2, 2, 3, new Uint8Array(12), [0]);
  const sixteen = Buffer.from(png);
  sixteen[8 + 8 + 8] = 16; // IHDR bit depth
  assert.throws(() => decodePng(sixteen), /não suportado/);
  const badFilter = encodePng(2, 2, 3, new Uint8Array(12), [0]);
  // Re-encode with filter byte 9 on the first row.
  const raw = Buffer.from([9, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  const header = badFilter.subarray(0, 33);
  const idat = deflateSync(raw);
  const length = Buffer.alloc(4);
  length.writeUInt32BE(idat.length);
  const broken = Buffer.concat([header, length, Buffer.from('IDAT'), idat, Buffer.alloc(4), Buffer.from([0, 0, 0, 0]), Buffer.from('IEND'), Buffer.alloc(4)]);
  assert.throws(() => decodePng(broken), /filtro desconhecido 9/);
});
