// Filesystem preflight and CLI entry, with temporary files instead of the real
// browser and FFmpeg (no process is launched).
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { EventEmitter } from 'node:events';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { main, parseArgs } from '../../cli.mjs';
import { checkEnvironment, checkInputFiles } from '../../lib/preflight.mjs';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'fixtures', 'render-input');
const sha = text => createHash('sha256').update(text).digest('hex');
let root;

before(async () => { root = await mkdtemp(path.join(os.tmpdir(), 'cf-render-unit-')); });
after(async () => { await rm(root, { recursive: true, force: true }); });

// A delivery input whose every file exists in a fresh temporary tree.
async function setup(name) {
  const base = path.join(root, name);
  const dirs = { runtime: path.join(base, 'runtime'), fonts: path.join(base, 'fonts'), audio: path.join(base, 'audio'), bin: path.join(base, 'bin'), work: path.join(base, 'work'), other: path.join(base, 'other') };
  for (const dir of Object.values(dirs)) await mkdir(dir, { recursive: true });
  const files = {
    entry: [path.join(dirs.runtime, 'index.html'), '<!doctype html>'],
    script: [path.join(dirs.runtime, 'runtime.js'), 'runtime-bytes'],
    font: [path.join(dirs.fonts, 'Exo2-VF.ttf'), 'font-bytes'],
    narration: [path.join(dirs.audio, 'n.wav'), 'wav-bytes'],
    browser: [path.join(dirs.bin, 'chrome-headless-shell.exe'), 'browser-bytes'],
    ffmpeg: [path.join(dirs.bin, 'ffmpeg.exe'), 'ffmpeg-bytes'],
  };
  for (const [file, content] of Object.values(files)) await writeFile(file, content);
  const input = JSON.parse(await readFile(path.join(FIXTURES, 'delivery.json'), 'utf8'));
  input.runtime.entry = files.entry[0];
  input.runtime.bundleSha256 = sha('runtime-bytes');
  input.browser.executablePath = files.browser[0];
  input.browser.sha256 = sha('browser-bytes');
  input.ffmpeg.executablePath = files.ffmpeg[0];
  for (const font of input.fonts) Object.assign(font, { path: files.font[0], sha256: sha('font-bytes') });
  input.audio.mix = { path: files.narration[0], sha256: sha('wav-bytes'), durationSeconds: 9 };
  input.allowedRoots = [dirs.runtime, dirs.fonts, dirs.audio];
  input.workDir = dirs.work;
  input.output = { partialPath: path.join(dirs.work, 'partial.mp4'), finalPath: path.join(base, 'animation.mp4'), frameHashesPath: path.join(dirs.work, 'frame-hashes.json') };
  const inputPath = path.join(base, 'render-input.json');
  await writeFile(inputPath, JSON.stringify(input));
  return { input, inputPath, dirs, files };
}

async function rejectsWith(promise, code) {
  await assert.rejects(promise, error => {
    assert.equal(error.code, code, error.message);
    return true;
  });
}

test('entrada completa passa no preflight', async () => {
  const { input } = await setup('ok');
  await checkInputFiles(input);
  await checkEnvironment(input);
});

test('workDir com arquivos é recusado', async () => {
  const { input, dirs } = await setup('busy');
  await writeFile(path.join(dirs.work, 'old.mp4'), 'x');
  await rejectsWith(checkInputFiles(input), 'render.workdir_not_empty');
});

test('workDir inexistente é entrada inválida', async () => {
  const { input } = await setup('noworkdir');
  input.workDir = path.join(root, 'noworkdir', 'missing');
  await rejectsWith(checkInputFiles(input), 'render.input_invalid');
});

test('fonte fora das raízes, ausente ou com outro hash', async () => {
  const outside = await setup('font-outside');
  const stray = path.join(outside.dirs.other, 'x.ttf');
  await writeFile(stray, 'font-bytes');
  outside.input.fonts[0].path = stray;
  await rejectsWith(checkInputFiles(outside.input), 'render.path_outside_roots');
  const changed = await setup('font-hash');
  changed.input.fonts[1].sha256 = sha('other');
  await rejectsWith(checkInputFiles(changed.input), 'render.font_missing');
  const missing = await setup('font-missing');
  missing.input.fonts[0].path = path.join(missing.dirs.fonts, 'none.ttf');
  await rejectsWith(checkInputFiles(missing.input), 'render.font_missing');
});

test('mix de áudio, narração (v1) ou asset ausente', async () => {
  const { input, dirs } = await setup('asset');
  input.audio.mix.path = path.join(dirs.audio, 'none.wav');
  await rejectsWith(checkInputFiles(input), 'render.asset_missing');
  const changed = await setup('mix-hash');
  changed.input.audio.mix.sha256 = sha('other');
  await rejectsWith(checkInputFiles(changed.input), 'render.asset_missing');
  const outside = await setup('mix-outside');
  outside.input.allowedRoots = [outside.dirs.runtime, outside.dirs.fonts];
  await rejectsWith(checkInputFiles(outside.input), 'render.path_outside_roots');
  const v1 = await setup('narration-v1');
  v1.input.version = 1;
  v1.input.audio = { narration: { path: path.join(v1.dirs.audio, 'none.wav'), sha256: sha('wav-bytes'), durationSeconds: 9 } };
  await rejectsWith(checkInputFiles(v1.input), 'render.asset_missing');
  const image = await setup('asset-image');
  image.input.assets = [{ assetId: 'e1000000-0000-4000-8000-000000000001', kind: 'image', path: path.join(image.dirs.fonts, 'img.png'), sha256: sha('png') }];
  await rejectsWith(checkInputFiles(image.input), 'render.asset_missing');
});

test('runtime fora das raízes ou não construído', async () => {
  const { input, dirs } = await setup('runtime');
  input.allowedRoots = [dirs.fonts, dirs.audio];
  await rejectsWith(checkInputFiles(input), 'render.path_outside_roots');
  const missing = await setup('runtime-missing');
  missing.input.runtime.entry = path.join(missing.dirs.runtime, 'nope.html');
  await rejectsWith(checkInputFiles(missing.input), 'render.input_invalid');
});

test('navegador ausente, de outra versão ou com outro hash; FFmpeg ausente', async () => {
  const { input, dirs } = await setup('env');
  await rejectsWith(checkEnvironment({ ...input, browser: { ...input.browser, executablePath: path.join(dirs.bin, 'none.exe') } }), 'render.browser_missing');
  await rejectsWith(checkEnvironment({ ...input, browser: { ...input.browser, version: '158.0.0.1' } }), 'render.browser_mismatch');
  await rejectsWith(checkEnvironment({ ...input, browser: { ...input.browser, sha256: sha('x') } }), 'render.browser_mismatch');
  await rejectsWith(checkEnvironment({ ...input, ffmpeg: { executablePath: path.join(dirs.bin, 'none.exe') } }), 'render.ffmpeg_missing');
  // The frame profile never runs FFmpeg.
  await checkEnvironment({ ...input, profile: 'frame', ffmpeg: { executablePath: path.join(dirs.bin, 'none.exe') } });
});

test('bundle do runtime ausente ou diferente de bundleSha256 (antes do navegador)', async () => {
  const { input, files, dirs } = await setup('bundle');
  // Even with a missing browser, the bundle is reported first: nothing is launched.
  const noBrowser = { ...input, browser: { ...input.browser, executablePath: path.join(dirs.bin, 'none.exe') } };
  await rejectsWith(checkEnvironment({ ...noBrowser, runtime: { ...input.runtime, bundleSha256: sha('other') } }), 'render.bundle_mismatch');
  await writeFile(files.script[0], 'runtime-bytes-rebuilt');
  await rejectsWith(checkEnvironment(input), 'render.bundle_mismatch');
  await rm(files.script[0]);
  await rejectsWith(checkEnvironment(input), 'render.bundle_mismatch');
});

test('CLI: bundle diferente sai com 3 e nada é iniciado', async () => {
  const { input, inputPath, dirs } = await setup('cli-bundle');
  input.runtime.bundleSha256 = sha('other');
  await writeFile(inputPath, JSON.stringify(input));
  const { code, lines, last } = await runMain(['--input', inputPath]);
  assert.equal(code, 3);
  assert.equal(lines.length, 1);
  assert.equal(last.code, 'render.bundle_mismatch');
  assert.equal(last.detail.reason, 'sha256');
  assert.deepEqual(await import('node:fs/promises').then(fs => fs.readdir(dirs.work)), []);
});

test('argumentos da CLI', () => {
  assert.deepEqual(parseArgs(['--input', 'a.json', '--dry-run']), { input: 'a.json', dryRun: true, watchStdin: false, promote: false, forceFallback: false });
  assert.equal(parseArgs(['b.json']).input, 'b.json');
  assert.equal(parseArgs(['--input=c.json', '--watch-stdin']).watchStdin, true);
  assert.throws(() => parseArgs([]), /--input/);
  assert.throws(() => parseArgs(['--input', 'a.json', '--fast']), /desconhecido/);
});

function fakeProc() {
  const proc = new EventEmitter();
  proc.stdin = new EventEmitter();
  return proc;
}

async function runMain(argv) {
  let text = '';
  const code = await main(argv, { stdout: { write: chunk => { text += chunk; } }, proc: fakeProc() });
  const lines = text.trim().split('\n').map(line => JSON.parse(line));
  return { code, lines, last: lines.at(-1) };
}

test('CLI: JSON quebrado sai com 2 e um único error', async () => {
  const file = path.join(root, 'broken.json');
  await writeFile(file, '{"contract": ');
  const { code, lines, last } = await runMain(['--input', file]);
  assert.equal(code, 2);
  assert.equal(lines.length, 1);
  assert.equal(last.event, 'error');
  assert.equal(last.code, 'render.input_invalid');
});

test('CLI: issues trazem caminho do campo no detail', async () => {
  const { input, inputPath } = await setup('cli-invalid');
  input.capture.quality = 80;
  input.plan.workers = 0;
  await writeFile(inputPath, JSON.stringify(input));
  const { code, last } = await runMain(['--input', inputPath]);
  assert.equal(code, 2);
  assert.deepEqual(last.detail.issues.map(issue => issue.path).sort(), ['$.capture.quality', '$.plan.workers']);
  assert.match(last.message, /\$\.capture\.quality/);
});

test('CLI: ambiente ausente sai com 3', async () => {
  const { input, inputPath, dirs } = await setup('cli-env');
  input.browser.executablePath = path.join(dirs.bin, 'none.exe');
  await writeFile(inputPath, JSON.stringify(input));
  const { code, last } = await runMain([inputPath]);
  assert.equal(code, 3);
  assert.equal(last.code, 'render.browser_missing');
});

test('CLI: --dry-run imprime o plano e não grava nada', async () => {
  const { inputPath, dirs } = await setup('cli-dry');
  const { code, lines, last } = await runMain(['--input', inputPath, '--dry-run']);
  assert.equal(code, 0);
  assert.equal(lines.length, 1);
  assert.equal(last.event, 'result');
  assert.equal(last.status, 'dry-run');
  assert.equal(last.frames, 270);
  assert.deepEqual(last.workers, [{ worker: 0, chunks: [{ index: 0, startFrame: 0, endFrame: 270, worker: 0 }] }]);
  assert.ok(last.flags.includes('--use-adapter-luid=0,85225'));
  assert.deepEqual(await import('node:fs/promises').then(fs => fs.readdir(dirs.work)), []);
});
