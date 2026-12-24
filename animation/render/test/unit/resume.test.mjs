// Chunks kept for a resumed render (lib/resume.mjs), with synthetic chunks: no browser, and FFmpeg only to prove that
// 36 000 frames and 20 minutes of sound end together.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { parseArgs } from '../../cli.mjs';
import { audioArgs, concatArgs, concatList, muxArgs, parseProbe, probeArgs, probeMismatches } from '../../lib/ffmpeg.mjs';
import { chunkFileName, expectedPlan, longLimitMs, receiptFileName } from '../../lib/plan.mjs';
import { checkResumeDir } from '../../lib/preflight.mjs';
import { chunkIdentity, chunkProblem, ChunkStore, readMachine, readReceipt } from '../../lib/resume.mjs';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'fixtures', 'render-input');
const sha = value => createHash('sha256').update(value).digest('hex');
let root;
let delivery;

before(async () => {
  root = await mkdtemp(path.join(os.tmpdir(), 'cf-resume-'));
  delivery = JSON.parse(await readFile(path.join(FIXTURES, 'delivery.json'), 'utf8'));
  delivery.assets = [{ assetId: 'e2000000-0000-4000-8000-000000000001', kind: 'image', path: 'C:\\a\\x.png', sha256: 'c'.repeat(64) }];
});
after(async () => { await rm(root, { recursive: true, force: true }); });

const folder = async name => {
  const dir = path.join(root, name);
  await mkdir(dir, { recursive: true });
  return dir;
};
const SAID = { machine: { ffmpeg: 'f', page: 'p', renderer: 'r', system: 's', drivers: ['1.2'] }, flags: ['--a', '--use-adapter-luid=0,85225'], gpuRenderer: 'RX', captureMethod: 'beginFrame', encoder: 'h264_amf' };
const identityOf = (change = () => {}, said = {}) => {
  const input = structuredClone(delivery);
  change(input);
  return chunkIdentity({ input, ...SAID, ...said });
};

test('identidade: muda com tudo o que muda o quadro ou os bytes do trecho', () => {
  const same = identityOf();
  const changes = {
    'outro documento': input => { input.composition.documentSha256 = 'd'.repeat(64); },
    'outro texto na mesma cena': input => { input.composition.scenes[0].name += '!'; },
    'outra revisão': input => { input.revisionId = 'f2000000-0000-4000-8000-0000000000ff'; },
    'outro manifesto': input => { input.composition.manifestSha256 = 'd'.repeat(64); },
    'outro tamanho': input => { [input.capture.outputWidth, input.capture.outputHeight] = [1920, 1080]; },
    'outro perfil': input => { input.profile = 'draft'; },
    'outra qualidade': input => { input.capture.quality = 80; },
    'outro runtime': input => { input.runtime.bundleSha256 = 'd'.repeat(64); },
    'outro navegador': input => { input.browser.sha256 = 'd'.repeat(64); },
    'GPU ou software': input => { input.browser.gpu.mode = 'software'; },
    'outra fonte': input => { input.fonts[0].sha256 = 'd'.repeat(64); },
    'outro asset': input => { input.assets[0].sha256 = 'd'.repeat(64); },
    'outro plano': input => { input.plan.workers = 2; },
    'campo que ainda não existe': input => { input.novo = 1; },
  };
  for (const [name, change] of Object.entries(changes)) assert.notEqual(identityOf(change), same, name);
  for (const said of [{ encoder: 'libx264' }, { captureMethod: 'captureScreenshot' }, { gpuRenderer: 'iGPU' }, { flags: ['--b'] }]) assert.notEqual(identityOf(undefined, said), same, JSON.stringify(said));
  for (const key of Object.keys(SAID.machine)) assert.notEqual(identityOf(undefined, { machine: { ...SAID.machine, [key]: 'x' } }), same, key);
});

test('identidade: não muda com o job, a pasta, o som nem o LUID, que troca a cada boot', () => {
  const same = identityOf();
  assert.equal(identityOf(input => {
    input.jobId = 'f3000000-0000-4000-8000-0000000000ff';
    input.workDir = 'D:\\outro';
    input.output = {};
    input.audio = null;
    input.browser.gpu.adapterLuid = '0,1';
    input.assets[0].path = 'D:\\x.png';
    input.assets[0].frames = { urlPattern: 'file:///D:/f-%06d.jpg', count: 1, fps: 30 };
  }, { flags: ['--a', '--use-adapter-luid=0,1'] }), same);
});

test('a máquina: build do FFmpeg e driver de vídeo entram; sem o driver, não há retomada', async () => {
  const entry = path.join(await folder('machine'), 'index.html');
  await writeFile(entry, '<!doctype html>');
  const input = { browser: { gpu: { mode: 'gpu' } }, runtime: { entry }, ffmpeg: { executablePath: 'ffmpeg.exe' } };
  const run = drivers => async executable => ({ code: 0, stdout: executable === 'reg' ? drivers : 'ffmpeg version 9.0' });
  const machine = await readMachine(input, { run: run('    DriverVersion    REG_SZ    32.0.21043.1\r\n') });
  assert.deepEqual([machine.drivers, machine.ffmpeg, machine.page], [['32.0.21043.1'], sha('ffmpeg version 9.0'), sha('<!doctype html>')]);
  assert.match(machine.renderer, /^[0-9a-f]{64}$/);
  await assert.rejects(readMachine(input, { run: run('') }), /driver/);
  input.browser.gpu.mode = 'software';
  assert.equal((await readMachine(input, { run: run('') })).drivers, null);
});

const SIZE = { width: 1920, height: 1080 };
const probeOf = frames => JSON.stringify({ streams: [{ codec_type: 'video', codec_name: 'h264', ...SIZE, nb_frames: String(frames) }], format: {} });
// 5 chunks: 0-9, 10-19 … 40-44.
const PLAN = expectedPlan(45, { chunkFrames: 10, maxWorkers: 2 });
const framesOf = chunk => Array.from({ length: chunk.endFrame - chunk.startFrame }, (_, k) => sha('quadro ' + (chunk.startFrame + k)));

function storeAt(dir, identity = 'a'.repeat(64)) {
  const counted = { frames: null };
  const store = new ChunkStore(dir, { identity, ffprobe: 'ffprobe', ...SIZE, run: async () => ({ code: 0, stdout: probeOf(counted.frames) }) });
  return Object.assign(store, { counted });
}

async function keep(store, work, chunk, encoded = framesOf(chunk).length) {
  const source = path.join(work, chunkFileName(chunk.index));
  await writeFile(source, 'mp4 do trecho ' + chunk.index);
  store.counted.frames = encoded;
  await store.keep(chunk, source, framesOf(chunk));
}

test('trecho pronto volta com os hashes dos quadros; o que ficou pela metade sai da pasta', async () => {
  const [dir, work] = [await folder('store'), await folder('store-work')];
  const first = await storeAt(dir).load(PLAN);
  assert.equal(first.frames, 0);
  for (const index of [0, 1, 2, 4]) await keep(first, work, PLAN.chunks[index]);
  assert.deepEqual(await readdir(work), [], 'o trecho é movido, não copiado');

  // What a crash leaves: a chunk cut in the middle, one without its receipt, a receipt being written; and a file of someone else.
  await writeFile(path.join(dir, chunkFileName(1)), 'mp4 do tre');
  await rm(path.join(dir, receiptFileName(2)));
  await writeFile(path.join(dir, receiptFileName(3) + '.tmp'), '{');
  await writeFile(path.join(dir, 'concat.txt'), 'velho');
  await writeFile(path.join(dir, 'nota.txt'), 'de outra pessoa');

  const second = await storeAt(dir).load(PLAN);
  assert.deepEqual([...second.ready.keys()], [0, 4]);
  assert.deepEqual(second.ready.get(4), framesOf(PLAN.chunks[4]));
  assert.equal(second.frames, 15);
  const own = [0, 4].flatMap(index => [receiptFileName(index), chunkFileName(index)]);
  assert.deepEqual((await readdir(dir)).sort(), [...own, 'nota.txt'].sort());

  await second.discard();
  assert.deepEqual(await readdir(dir), ['nota.txt']);
  assert.equal(second.ready.size, 0);
});

test('trecho de outro render nunca é reaproveitado', async () => {
  const work = await folder('other-work');
  for (const [name, plan, identity] of [['identity', PLAN, 'b'.repeat(64)], ['range', expectedPlan(45, { chunkFrames: 9, maxWorkers: 2 }), 'a'.repeat(64)]]) {
    const dir = await folder('other-' + name);
    await keep(await storeAt(dir).load(PLAN), work, PLAN.chunks[0]);
    assert.equal((await storeAt(dir, identity).load(plan)).ready.size, 0, name);
    assert.deepEqual(await readdir(dir), [], name);
  }
});

test('recibo: qualquer campo a mais, a menos ou fora da forma vale como «não terminou»', () => {
  const chunk = PLAN.chunks[4];
  const good = { contract: 'clipforge.animation-chunk', version: 1, identity: 'i', index: 4, startFrame: 40, endFrame: 45, bytes: 10, sha256: 'a'.repeat(64), frames: framesOf(chunk) };
  assert.ok(readReceipt(JSON.stringify(good), chunk, 'i'));
  for (const change of [{ version: 2 }, { identity: 'j' }, { index: 3 }, { endFrame: 44 }, { bytes: 0 }, { bytes: '10' }, { sha256: 'A'.repeat(64) }, { frames: good.frames.slice(1) },
    { frames: good.frames.map(() => null) }, { frames: undefined }, { extra: 1 }]) assert.equal(readReceipt(JSON.stringify({ ...good, ...change }), chunk, 'i'), null, JSON.stringify(change).slice(0, 60));
  for (const text of ['', '{', 'null', '[]', '1']) assert.equal(readReceipt(text, chunk, 'i'), null, text);
});

test('trecho com quadro a menos ou no tamanho errado para o render na hora, e não no fim', async () => {
  const [dir, work] = [await folder('short'), await folder('short-work')];
  const store = await storeAt(dir).load(PLAN);
  await assert.rejects(keep(store, work, PLAN.chunks[0], 9), { code: 'render.encoder_failed', chunk: 0, message: /tem 9 quadros, esperados 10/ });
  assert.deepEqual(await readdir(dir), []);
  assert.match(chunkProblem(parseProbe(probeOf(10)), { width: 1080, height: 1920, frames: 10 }), /1920×1080/);
  assert.match(chunkProblem(parseProbe('{}'), { ...SIZE, frames: 10 }), /H\.264/);
});

test('--resume-dir: pasta que existe, fora de workDir e do que a página lê, só em vídeo', async () => {
  assert.equal(parseArgs(['--input', 'a.json', '--resume-dir', 'C:\\r']).resumeDir, 'C:\\r');
  assert.equal('resumeDir' in parseArgs(['a.json']), false);
  const [work, runtime, dir] = [await folder('cli/work'), await folder('cli/runtime'), await folder('cli/chunks')];
  const input = { profile: 'delivery', workDir: work, allowedRoots: [runtime] };
  await checkResumeDir(input, dir);
  for (const [bad, reason, change] of [['', /absoluto/], ['chunks', /absoluto/], [path.join(root, 'nada'), /inexistente/], [work, /workDir/], [runtime, /allowedRoots/], [path.join(root, 'cli'), /conter/],
    [dir, /draft e delivery/, { profile: 'overlay' }]]) {
    await assert.rejects(checkResumeDir({ ...input, ...change }, bad), error => error.code === 'render.input_invalid' && error.exitCode === 2 && reason.test(error.message), bad);
  }
});

test('limite de tempo de uma etapa: o de sempre até 5.400 quadros, proporcional acima disso', () => {
  assert.deepEqual([1, 5400, 36_000].map(frames => longLimitMs(300_000, frames)), [300_000, 300_000, 2_000_000]);
});

const ffmpegPresent = spawnSync('ffmpeg', ['-version'], { stdio: 'ignore' }).status === 0;

test('FFmpeg real: 120 trechos somam 36.000 quadros, com o último em 1.199,967 s, e o som acaba com eles', { skip: !ffmpegPresent && 'FFmpeg ausente' }, async () => {
  const dir = await folder('long');
  const at = name => path.join(dir, name);
  const ffmpeg = (...args) => {
    const run = spawnSync('ffmpeg', args, { encoding: 'utf8' });
    assert.equal(run.status, 0, run.stderr);
  };
  const probe = (...args) => {
    const run = spawnSync('ffprobe', args, { encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 });
    assert.equal(run.status, 0, run.stderr);
    return run.stdout;
  };
  // One chunk with B-frames, the harder case for a splice, repeated; the sound is 8 kHz so that 20 min cost nothing.
  ffmpeg('-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=64x36:r=30', '-frames:v', '300', '-c:v', 'libx264', '-preset', 'ultrafast', '-bf', '2', '-g', '30', '-pix_fmt', 'yuv420p', at('chunk-0000.mp4'));
  await writeFile(at('concat.txt'), concatList(Array(120).fill('chunk-0000.mp4')));
  ffmpeg(...concatArgs({ list: at('concat.txt'), output: at('video.mp4'), faststart: false }));
  ffmpeg('-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=8000:cl=mono', '-t', '1200', at('mix.wav'));
  const cheap = args => args.flatMap(arg => (arg === '48000' ? ['8000'] : arg === '320k' ? ['16k'] : [arg]));
  const mux = muxArgs({ video: at('video.mp4'), audio: at('mix.wav'), durationSeconds: 36_000 / 30, profile: 'delivery', output: at('partial.mp4') });
  assert.ok(audioArgs('delivery').includes('48000'));
  ffmpeg(...cheap(mux));

  const result = parseProbe(probe(...probeArgs(at('partial.mp4'))));
  assert.deepEqual([result.video.frames, result.video.rFrameRate, result.video.avgFrameRate], [36_000, 30, 30]);
  const problems = probeMismatches(result, { width: 64, height: 36, frames: 36_000, hasAudio: true, mixed: true });
  assert.deepEqual(problems.filter(problem => /quadros|fps|dura/.test(problem)), []);
  const times = probe('-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0', at('partial.mp4')).match(/[\d.]+/g).map(Number).sort((a, b) => a - b);
  assert.equal(times.length, 36_000);
  const late = times.findIndex((time, frame) => Math.abs(time - frame / 30) > 0.0005);
  assert.equal(late, -1, 'quadro ' + late + ' em ' + times[late]);

  // A track that stops one second early is the drift this check exists for.
  const short = structuredClone(result);
  short.audio.durationSeconds -= 1;
  assert.match(probeMismatches(short, { width: 64, height: 36, frames: 36_000, hasAudio: true, mixed: true }).join(), /duração do som/);
});
