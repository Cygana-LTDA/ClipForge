import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { expectedPlan } from '../../lib/plan.mjs';
import { validateRenderInput } from '../../lib/validate.mjs';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'fixtures', 'render-input');
const load = name => JSON.parse(readFileSync(path.join(FIXTURES, name + '.json'), 'utf8'));
const clone = value => structuredClone(value);

function issuesOf(input) {
  return validateRenderInput(input).issues;
}

function assertIssue(input, expectedPath, messagePart) {
  const issues = issuesOf(input);
  const match = issues.find(issue => issue.path === expectedPath);
  assert.ok(match, 'esperava issue em ' + expectedPath + '; obtidas ' + JSON.stringify(issues));
  if (messagePart) assert.match(match.message, new RegExp(messagePart, 'i'));
  return issues;
}

for (const name of ['draft', 'delivery', 'frame', 'overlay', 'compat/delivery-v1']) {
  test('fixture ' + name + '.json é válida', () => {
    assert.deepEqual(issuesOf(load(name)), []);
  });
}

test('contrato ou versão diferente encerra com uma única issue', () => {
  const input = load('draft');
  input.version = 4;
  input.capture = null;
  assert.deepEqual(issuesOf(input), [{ path: '$.version', message: issuesOf(input)[0].message }]);
  const other = load('draft');
  other.contract = 'clipforge.animation-document';
  assert.equal(issuesOf(other).length, 1);
  assert.equal(issuesOf(other)[0].path, '$.contract');
});

test('raiz não objeto', () => {
  assert.equal(issuesOf(null)[0].path, '$');
  assert.equal(issuesOf([])[0].path, '$');
});

test('propriedade desconhecida em qualquer objeto fechado é erro', () => {
  const input = load('delivery');
  input.extra = 1;
  input.capture.optimizeForSpeed = true;
  input.browser.gpu.vendor = 'amd';
  input.fonts[0].url = 'x';
  input.plan.chunks[0].frames = 270;
  const paths = issuesOf(input).map(issue => issue.path);
  for (const expected of ['$.extra', '$.capture.optimizeForSpeed', '$.browser.gpu.vendor', '$.fonts[0].url', '$.plan.chunks[0].frames']) {
    assert.ok(paths.includes(expected), expected + ' em ' + paths);
  }
});

test('campo obrigatório ausente e null não equivalem', () => {
  const input = load('draft');
  delete input.audio;
  assertIssue(input, '$.audio', 'obrigatório');
  const nullJob = load('draft');
  nullJob.jobId = null;
  assertIssue(nullJob, '$.jobId', 'UUID');
});

test('jobId é null só no perfil frame', () => {
  const input = load('frame');
  input.jobId = 'f3000000-0000-4000-8000-000000000001';
  assertIssue(input, '$.jobId', 'null');
});

test('perfil desconhecido', () => {
  const input = load('draft');
  input.profile = 'prores';
  assertIssue(input, '$.profile', 'draft, delivery, frame, lint, overlay');
});

// Overlay (render-input v3, F5): a range of animation frames, RGBA PNG packed in a MOV, no encoder and no audio.
test('overlay exige a v3 e o trecho', () => {
  const v2 = load('overlay');
  v2.version = 2;
  assertIssue(v2, '$.version', 'v3');
  const missing = load('overlay');
  delete missing.overlay;
  assertIssue(missing, '$.overlay', 'objeto');
  const elsewhere = load('delivery');
  elsewhere.overlay = { startFrame: 0, endFrame: 10 };
  assertIssue(elsewhere, '$.overlay', 'só existe no perfil overlay');
});

test('overlay: trecho dentro da composição e plano do trecho', () => {
  const reversed = load('overlay');
  reversed.overlay = { startFrame: 120, endFrame: 30 };
  assertIssue(reversed, '$.overlay.endFrame', 'maior que startFrame');
  const past = load('overlay');
  past.overlay.endFrame = past.composition.durationFrames + 1;
  assertIssue(past, '$.overlay.endFrame', 'durationFrames');
  const plan = load('overlay');
  plan.plan.chunks[0].startFrame = 0;
  assertIssue(plan, '$.plan.chunks[0].startFrame', 'esperado 30');
});

test('overlay: sem encoder, sem áudio e saída .mov', () => {
  const input = load('overlay');
  input.encoder = { preference: ['libx264'] };
  input.audio = { mix: { path: 'C:/x/mix.wav', sha256: '0'.repeat(64), durationSeconds: 5 } };
  input.output.partialPath = input.workDir + '/partial.mp4';
  assertIssue(input, '$.encoder', 'null no perfil overlay');
  assertIssue(input, '$.audio', 'null no perfil overlay');
  assertIssue(input, '$.output.partialPath', '\\.mov');
});

test('overlay: captura PNG 1080x1920 na escala 1', () => {
  const input = load('overlay');
  input.capture.format = 'jpeg';
  input.capture.quality = 92;
  assertIssue(input, '$.capture.format', 'png');
  assertIssue(input, '$.capture.quality', 'null');
});

test('composição precisa bater com a revisão e com 1080x1920 a 30 fps', () => {
  const input = load('draft');
  input.composition.revisionId = 'f2000000-0000-4000-8000-000000000009';
  input.composition.width = 720;
  input.composition.fps = 60;
  input.composition.documentSha256 = 'ABC';
  assertIssue(input, '$.composition.revisionId', 'igual a \\$.revisionId');
  assertIssue(input, '$.composition.width', '1080');
  assertIssue(input, '$.composition.fps', '30');
  assertIssue(input, '$.composition.documentSha256', 'SHA-256');
});

test('revisionId compara UUID sem diferenciar maiúsculas', () => {
  const input = load('draft');
  input.composition.revisionId = input.revisionId.toUpperCase();
  assert.deepEqual(issuesOf(input), []);
});

test('durationFrames inválido', () => {
  const input = load('draft');
  input.composition.durationFrames = 0;
  assertIssue(input, '$.composition.durationFrames', 'inteiro');
});

test('capture fixa os valores por perfil', () => {
  const draft = load('draft');
  draft.capture.deviceScaleFactor = 0.6667;
  draft.capture.quality = 80;
  assertIssue(draft, '$.capture.deviceScaleFactor', '0.6666667');
  assertIssue(draft, '$.capture.quality', '92');
  const frame = load('frame');
  frame.capture.format = 'jpeg';
  assertIssue(frame, '$.capture.format', 'png');
  const method = load('delivery');
  method.capture.method = 'captureScreenshot';
  assertIssue(method, '$.capture.method', 'beginFrame');
  const fallback = load('delivery');
  fallback.capture.fallback = 'screencast';
  assertIssue(fallback, '$.capture.fallback', 'captureScreenshot');
  const noFallback = load('delivery');
  noFallback.capture.fallback = null;
  assert.deepEqual(issuesOf(noFallback), []);
});

test('LUID em hexadecimal é recusado com explicação', () => {
  const input = load('draft');
  input.browser.gpu.adapterLuid = '0x0,0x14ce9';
  assertIssue(input, '$.browser.gpu.adapterLuid', 'DECIMAL');
  const nullLuid = load('draft');
  nullLuid.browser.gpu.adapterLuid = null;
  assert.deepEqual(issuesOf(nullLuid), []);
});

test('modo software exige LUID e adaptador nulos', () => {
  const input = load('draft');
  input.browser.gpu.mode = 'software';
  assertIssue(input, '$.browser.gpu.adapterLuid', 'software');
  assertIssue(input, '$.browser.gpu.expectedAdapter', 'software');
  input.browser.gpu.adapterLuid = null;
  input.browser.gpu.expectedAdapter = null;
  assert.deepEqual(issuesOf(input), []);
});

test('caminhos precisam ser absolutos com unidade', { skip: process.platform !== 'win32' && 'regras de caminho do Windows' }, () => {
  const input = load('draft');
  input.runtime.entry = 'animation/dist/runtime/index.html';
  input.ffmpeg.executablePath = '\\ffmpeg\\ffmpeg.exe';
  input.allowedRoots.push('C:/');
  assertIssue(input, '$.runtime.entry', 'absoluto');
  assertIssue(input, '$.ffmpeg.executablePath', 'absoluto');
  assertIssue(input, '$.allowedRoots[3]', 'raiz');
});

test('runtime.entry precisa ser .html', () => {
  const input = load('draft');
  input.runtime.entry = input.runtime.entry.replace('index.html', 'runtime.js');
  assertIssue(input, '$.runtime.entry', '.html');
});

test('fontes: token, peso, estilo e repetição', () => {
  const input = load('draft');
  input.fonts[1].token = 'display';
  input.fonts[0].weight = { min: 900, max: 100 };
  input.fonts[0].style = 'oblique';
  assertIssue(input, '$.fonts[1].token', 'repetido');
  assertIssue(input, '$.fonts[0].weight', 'min maior');
  assertIssue(input, '$.fonts[0].style', 'italic');
});

test('assets: tipo e repetição', () => {
  const input = load('frame');
  input.assets.push({ ...input.assets[0], assetId: input.assets[0].assetId.toUpperCase(), kind: 'font' });
  assertIssue(input, '$.assets[1].assetId', 'repetido');
  assertIssue(input, '$.assets[1].kind', 'image');
});

test('plano precisa seguir a geometria estática', () => {
  const input = load('draft');
  input.plan.chunks[3].worker = 0;
  input.plan.chunks[4].endFrame = 1499;
  assertIssue(input, '$.plan.chunks[3].worker', 'k mod workers');
  assertIssue(input, '$.plan.chunks[4].endFrame', '1500');
});

test('plano com chunks a menos ou workers demais', () => {
  const missing = load('draft');
  missing.plan.chunks.pop();
  assertIssue(missing, '$.plan.chunks', 'esperados 10');
  const workers = load('delivery');
  workers.plan.workers = 2;
  assertIssue(workers, '$.plan.workers', 'número de chunks');
});

test('plano cortado por cena em perspectiva: só em início de cena e só nos perfis de vídeo', () => {
  const input = load('draft');
  input.plan = expectedPlan(3000, { cuts: [1500] });
  assert.deepEqual(issuesOf(input), []);
  input.plan = expectedPlan(3000, { cuts: [1400] });
  assertIssue(input, '$.plan.cuts[0]', 'inicial de uma cena');
  const overlay = load('overlay');
  overlay.plan = expectedPlan(120, { startFrame: 30, cuts: [60] });
  assertIssue(overlay, '$.plan.cuts[0]', 'inicial de uma cena');
  const frame = load('frame');
  frame.plan.cuts = [];
  assertIssue(frame, '$.plan.cuts', 'não existe no perfil');
});

test('plano válido com outro tamanho de chunk', () => {
  const input = load('delivery');
  input.plan = { workers: 3, chunkFrames: 100, chunks: [0, 1, 2].map(index => ({ index, startFrame: index * 100, endFrame: Math.min(270, (index + 1) * 100), worker: index })) };
  assert.deepEqual(issuesOf(input), []);
});

test('perfil frame: plano vazio e quadros crescentes de 1 a 32', () => {
  const input = load('frame');
  input.frames = [0, 75, 75, 150];
  assertIssue(input, '$.frames[2]', 'crescentes');
  assertIssue(input, '$.frames[3]', '149');
  const many = load('frame');
  many.frames = Array.from({ length: 33 }, (_, index) => index);
  assertIssue(many, '$.frames', '32');
  const plan = load('frame');
  plan.plan.chunkFrames = 300;
  assertIssue(plan, '$.plan.chunkFrames', 'null');
  const stray = load('draft');
  stray.frames = [0];
  assertIssue(stray, '$.frames', 'perfil frame');
});

test('encoder: só as duas preferências do contrato', () => {
  const input = load('draft');
  input.encoder.preference = ['libx264', 'h264_amf'];
  assertIssue(input, '$.encoder.preference', 'libx264');
  const only = load('draft');
  only.encoder.preference = ['libx264'];
  assert.deepEqual(issuesOf(only), []);
  const frame = load('frame');
  frame.encoder = { preference: ['libx264'] };
  assertIssue(frame, '$.encoder', 'null');
});

test('áudio: duração finita e positiva, nulo no perfil frame', () => {
  const input = load('delivery');
  input.audio.mix.durationSeconds = 0;
  assertIssue(input, '$.audio.mix.durationSeconds', 'maior que zero');
  const frame = load('frame');
  frame.audio = load('delivery').audio;
  assertIssue(frame, '$.audio', 'null');
  const v1 = load('compat/delivery-v1');
  v1.audio.narration.durationSeconds = -1;
  assertIssue(v1, '$.audio.narration.durationSeconds', 'maior que zero');
});

test('áudio v2 é o mix da API (WAV com a duração exata do documento); v1 é a narração', () => {
  const wrongLength = load('delivery');
  wrongLength.audio.mix.durationSeconds = 9.5;
  assertIssue(wrongLength, '$.audio.mix.durationSeconds', 'durationFrames / 30');
  const notWav = load('delivery');
  notWav.audio.mix.path = notWav.audio.mix.path.replace(/\.wav$/, '.m4a');
  assertIssue(notWav, '$.audio.mix.path', '.wav');
  // Each version has its own key: the narration of v1 is not accepted in v2 and the mix of v2 not in v1.
  const narrationInV2 = load('delivery');
  narrationInV2.audio = load('compat/delivery-v1').audio;
  assertIssue(narrationInV2, '$.audio.narration', 'desconhecida');
  assertIssue(narrationInV2, '$.audio.mix', 'obrigatório');
  const mixInV1 = load('compat/delivery-v1');
  mixInV1.audio = load('delivery').audio;
  assertIssue(mixInV1, '$.audio.mix', 'desconhecida');
  // A v2 document composition renders like a v1 one; other versions are refused.
  const v2Composition = load('draft');
  v2Composition.composition.version = 2;
  assert.deepEqual(issuesOf(v2Composition), []);
  v2Composition.composition.version = 3;
  assertIssue(v2Composition, '$.composition.version', '1 ou 2');
});

test('saídas ficam dentro de workDir e fora das pastas reservadas', () => {
  const input = load('delivery');
  input.output.partialPath = 'C:/ClipForge/data/animation/renders/x/partial.mp4';
  input.output.frameHashesPath = input.workDir + '/chunks/frame-hashes.json';
  assertIssue(input, '$.output.partialPath', 'dentro de workDir');
  assertIssue(input, '$.output.frameHashesPath', 'reservados');
  const same = load('delivery');
  same.output.finalPath = same.output.partialPath;
  assertIssue(same, '$.output.finalPath', 'diferente');
  const frame = load('frame');
  frame.output.frameHashesPath = frame.output.framesDir + '/frame-hashes.json';
  assertIssue(frame, '$.output.frameHashesPath', 'framesDir');
  const wrongKeys = load('frame');
  wrongKeys.output.partialPath = wrongKeys.output.framesDir + '.mp4';
  assertIssue(wrongKeys, '$.output.partialPath', 'desconhecida');
});

test('workDir não pode cruzar allowedRoots', () => {
  const input = load('draft');
  input.allowedRoots.push('C:/ClipForge/data/animation/renders');
  assertIssue(input, '$.workDir', 'allowedRoots');
});
