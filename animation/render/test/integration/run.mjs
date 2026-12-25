// Integration test of the renderer with the real chrome-headless-shell and
// FFmpeg, driving the stub host page in ./stub-host (window.__clipforge v1).
//
//   npm run test:integration          (from animation/render)
//
// Needs: scripts/setup-animation.ps1 done, FFmpeg + ffprobe on PATH, Windows.
// Holds the shared GPU measurement lock for the whole run. Outputs go to
// artifacts/animation-f1/<timestamp>/ of this tree, a worktree included
// (git-ignored; override with CLIPFORGE_F1_RENDER_OUT); MP4s are deleted at the end unless
// CLIPFORGE_F1_KEEP=1. The summary (fps, probes, hashes) is written to
// summary.json there.
import assert from 'node:assert/strict';
import { execFileSync, spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { mkdir, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { selectAdapter } from '../../tools/gpu-adapter.mjs';
import { acquire, release } from './lock.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const RENDER_DIR = path.resolve(HERE, '..', '..');
const REPO = path.resolve(RENDER_DIR, '..', '..');
const CLI = path.join(RENDER_DIR, 'cli.mjs');
const STUB_DIR = path.join(HERE, 'stub-host');
const FONT = path.join(REPO, 'skills', 'clipforge-vertical-ad', 'brands', 'pixel', 'fonts', 'Exo2-VF.ttf');
const LOCK_OWNER = 'renderer-f1';

const sha256Bytes = bytes => createHash('sha256').update(bytes).digest('hex');
const sha256File = file => sha256Bytes(readFileSync(file));
const log = message => process.stderr.write('[integration] ' + message + '\n');

function which(name) {
  const output = execFileSync('where', [name], { encoding: 'utf8' });
  return output.split(/\r?\n/).find(line => line.trim()).trim();
}

const env = {};
const summary = { startedAt: new Date().toISOString(), cases: {} };

before(async () => {
  if (process.platform !== 'win32') throw new Error('O teste de integração usa o chrome-headless-shell win64.');
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  env.outRoot = process.env.CLIPFORGE_F1_RENDER_OUT ?? path.join(REPO, 'artifacts', 'animation-f1', stamp);
  env.assetsDir = path.join(env.outRoot, 'assets');
  await mkdir(env.assetsDir, { recursive: true });
  const browserRecord = JSON.parse(await readFile(path.join(os.homedir(), '.cache', 'clipforge', 'chrome-headless-shell', 'browser.json'), 'utf8'));
  env.browser = { executablePath: browserRecord.executable.path, version: browserRecord.buildId, sha256: browserRecord.executable.sha256 };
  env.ffmpeg = which('ffmpeg');
  env.ffprobe = which('ffprobe');
  env.adapter = selectAdapter('RX 9060');
  env.fontSha = sha256File(FONT);
  // 3 s of narration (two tones) made by FFmpeg, inside an allowed root.
  env.narration = path.join(env.assetsDir, 'narration.wav');
  execFileSync(env.ffmpeg, ['-hide_banner', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2.5:sample_rate=44100',
    '-f', 'lavfi', '-i', 'sine=frequency=660:duration=2.5:sample_rate=44100', '-filter_complex', '[0:a][1:a]amerge=inputs=2[a]', '-map', '[a]', env.narration]);
  env.narrationSha = sha256File(env.narration);
  log('saída em ' + env.outRoot + '; adaptador ' + env.adapter.description + ' LUID ' + env.adapter.adapterLuid);
  await acquire(LOCK_OWNER, { log });
  log('lock adquirido');
});

after(async () => {
  const released = await release(LOCK_OWNER).catch(() => false);
  log('lock liberado: ' + released);
  if (!env.outRoot) return;
  summary.finishedAt = new Date().toISOString();
  await writeFile(path.join(env.outRoot, 'summary.json'), JSON.stringify(summary, null, 2) + '\n');
  if (process.env.CLIPFORGE_F1_KEEP !== '1') {
    // Keep summaries, frame hashes and PNGs; drop the MP4s.
    for (const entry of await readdir(env.outRoot, { recursive: true })) {
      if (entry.endsWith('.mp4')) await rm(path.join(env.outRoot, entry), { force: true });
    }
  }
  log('resumo em ' + path.join(env.outRoot, 'summary.json'));
});

function composition(durationFrames, props = {}) {
  const revisionId = 'f2000000-0000-4000-8000-0000000000aa';
  return {
    contract: 'clipforge.animation-document',
    version: 1,
    revisionId,
    documentSha256: sha256Bytes(Buffer.from('stub-document-' + durationFrames + JSON.stringify(props))),
    manifestSha256: sha256Bytes(Buffer.from('stub-manifest')),
    width: 1080,
    height: 1920,
    fps: 30,
    durationFrames,
    brand: 'pixel',
    narration: null,
    words: null,
    data: [],
    scenes: [{
      id: 'a0000000-0000-4000-8000-000000000001', name: 'Stub', kind: 'template', startFrame: 0, endFrame: durationFrames,
      durationFrames, timing: { durationFrames }, transition: { kind: 'cut' }, template: { id: 'stub.boxes', version: 1 }, props,
    }],
  };
}

function videoPlan(durationFrames, chunkFrames, workers) {
  const chunks = [];
  for (let index = 0; index * chunkFrames < durationFrames; index++) {
    chunks.push({ index, startFrame: index * chunkFrames, endFrame: Math.min((index + 1) * chunkFrames, durationFrames), worker: index % workers });
  }
  return { workers, chunkFrames, chunks };
}

const CAPTURE = {
  draft: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'jpeg', quality: 92, deviceScaleFactor: 0.6666667, outputWidth: 720, outputHeight: 1280 },
  delivery: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'jpeg', quality: 92, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
  frame: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
  overlay: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
};

// Writes render-input.json next to (not inside) an empty work directory.
async function makeInput(name, { profile, durationFrames, chunkFrames = 300, workers, props, encoder = ['h264_amf', 'libx264'], narration = false, gpu = 'gpu', frames }) {
  const caseDir = path.join(env.outRoot, name);
  const workDir = path.join(caseDir, 'work');
  await mkdir(workDir, { recursive: true });
  const isFrame = profile === 'frame';
  const input = {
    contract: 'clipforge.animation-render-input',
    version: 1,
    jobId: isFrame ? null : 'f3000000-0000-4000-8000-0000000000aa',
    projectId: 'f1000000-0000-4000-8000-0000000000aa',
    revisionId: 'f2000000-0000-4000-8000-0000000000aa',
    profile,
    composition: composition(durationFrames, props),
    runtime: { contractVersion: 1, entry: path.join(STUB_DIR, 'index.html'), bundleSha256: sha256File(path.join(STUB_DIR, 'runtime.js')) },
    browser: {
      ...env.browser,
      gpu: gpu === 'gpu'
        ? { mode: 'gpu', adapterLuid: env.adapter.adapterLuid, expectedAdapter: env.adapter.expectedAdapter }
        : { mode: 'software', adapterLuid: null, expectedAdapter: null },
    },
    ffmpeg: { executablePath: env.ffmpeg },
    fonts: [
      { token: 'display', family: 'Exo 2', path: FONT, sha256: env.fontSha, weight: { min: 100, max: 900 }, style: 'normal' },
      { token: 'body', family: 'Exo 2', path: FONT, sha256: env.fontSha, weight: { min: 100, max: 900 }, style: 'normal' },
    ],
    assets: [],
    allowedRoots: [STUB_DIR, path.dirname(FONT), env.assetsDir],
    workDir,
    capture: { ...CAPTURE[profile] },
    plan: isFrame ? { workers: 1, chunkFrames: null, chunks: [] } : videoPlan(durationFrames, chunkFrames, workers ?? Math.min(5, Math.ceil(durationFrames / chunkFrames))),
    encoder: isFrame ? null : { preference: encoder },
    audio: narration ? { narration: { path: env.narration, sha256: env.narrationSha, durationSeconds: 2.5 } } : null,
    output: isFrame
      ? { framesDir: path.join(workDir, 'frames'), frameHashesPath: path.join(workDir, 'frame-hashes.json') }
      : { partialPath: path.join(workDir, 'partial.mp4'), finalPath: path.join(caseDir, 'animation.mp4'), frameHashesPath: path.join(workDir, 'frame-hashes.json') },
  };
  if (isFrame) input.frames = frames;
  const inputPath = path.join(caseDir, 'render-input.json');
  await writeFile(inputPath, JSON.stringify(input, null, 2));
  return { input, inputPath, workDir, caseDir };
}

// Runs the CLI and parses its stdout protocol. `onProgress(count, child)` is
// called for every digit line.
function runCli(inputPath, extra = [], { onProgress, stdin = 'ignore' } = {}) {
  return new Promise((resolve, reject) => {
    const started = Date.now();
    const child = spawn(process.execPath, [CLI, '--input', inputPath, ...extra], { stdio: [stdin, 'pipe', 'pipe'], windowsHide: true });
    const lines = [];
    let buffer = '';
    let stderr = '';
    child.stdout.on('data', chunk => {
      buffer += chunk;
      let index;
      while ((index = buffer.indexOf('\n')) !== -1) {
        const line = buffer.slice(0, index).replace(/\r$/, '');
        buffer = buffer.slice(index + 1);
        lines.push(line);
        if (/^\d+$/.test(line)) onProgress?.(Number(line), child);
      }
    });
    child.stderr.on('data', chunk => { stderr += chunk; });
    child.on('error', reject);
    child.on('close', code => {
      const progress = lines.filter(line => /^\d+$/.test(line)).map(Number);
      const events = lines.filter(line => !/^\d+$/.test(line)).map(line => JSON.parse(line));
      resolve({ code, lines, progress, events, last: events.at(-1), stderr, wallMs: Date.now() - started, pid: child.pid });
    });
  });
}

function probe(file) {
  const output = execFileSync(env.ffprobe, ['-v', 'error', '-count_frames', '-print_format', 'json', '-show_streams', '-show_format', file], { encoding: 'utf8' });
  const data = JSON.parse(output);
  const video = data.streams.find(stream => stream.codec_type === 'video');
  const audio = data.streams.find(stream => stream.codec_type === 'audio');
  return {
    codec: video.codec_name, width: video.width, height: video.height, rFrameRate: video.r_frame_rate, avgFrameRate: video.avg_frame_rate,
    frames: Number(video.nb_read_frames), colorSpace: video.color_space, colorPrimaries: video.color_primaries, colorTransfer: video.color_transfer,
    colorRange: video.color_range, duration: Number(data.format.duration), bitRate: Number(data.format.bit_rate),
    audio: audio ? { codec: audio.codec_name, profile: audio.profile, sampleRate: Number(audio.sample_rate), channels: audio.channels, bitRate: Number(audio.bit_rate) } : null,
  };
}

function assertProtocol(run, total) {
  // Digits-only lines are cumulative and never decrease; the last JSON line is the only result/error.
  for (let index = 1; index < run.progress.length; index++) assert.ok(run.progress[index] > run.progress[index - 1], 'progresso não crescente');
  if (total !== undefined) assert.equal(run.progress.at(-1), total);
  const terminal = run.events.filter(event => event.event === 'result' || event.event === 'error');
  assert.equal(terminal.length, 1, 'um único result/error');
  assert.equal(run.last, terminal[0], 'result/error é a última linha JSON');
}

function assertVideo(file, { width, height, frames, audio }) {
  const info = probe(file);
  assert.equal(info.codec, 'h264');
  assert.equal(info.width, width);
  assert.equal(info.height, height);
  assert.equal(info.rFrameRate, '30/1');
  assert.equal(info.avgFrameRate, '30/1');
  assert.equal(info.frames, frames);
  assert.ok(Math.abs(info.duration - frames / 30) <= 0.05, 'duração ' + info.duration);
  assert.deepEqual([info.colorSpace, info.colorPrimaries, info.colorTransfer, info.colorRange], ['bt709', 'bt709', 'bt709', 'tv']);
  if (audio) {
    assert.deepEqual([info.audio?.codec, info.audio?.profile, info.audio?.sampleRate, info.audio?.channels], ['aac', 'LC', 48000, 2]);
  } else {
    assert.equal(info.audio, null);
  }
  return info;
}

// Processes whose command line mentions `marker` (the case directory name).
function processesMentioning(marker) {
  const script = "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + marker + "*' -and $_.ProcessId -ne $PID } | Select-Object ProcessId, Name | ConvertTo-Json -Compress";
  const output = spawnSync('powershell', ['-NoProfile', '-Command', script], { encoding: 'utf8' }).stdout.trim();
  if (!output) return [];
  const parsed = JSON.parse(output);
  return (Array.isArray(parsed) ? parsed : [parsed]).filter(item => item.Name !== 'powershell.exe');
}

async function waitForNoProcesses(marker, ms) {
  const deadline = Date.now() + ms;
  let alive = processesMentioning(marker);
  while (alive.length > 0 && Date.now() < deadline) {
    await new Promise(resolve => setTimeout(resolve, 500));
    alive = processesMentioning(marker);
  }
  return alive;
}

function captureFps(run) {
  const result = run.last;
  return Number((result.frames / (result.elapsedMs / 1000)).toFixed(1));
}

function record(name, run, extra = {}) {
  summary.cases[name] = {
    exitCode: run.code,
    last: run.last?.event === 'result'
      ? { status: run.last.status, encoder: run.last.encoder, captureMethod: run.last.captureMethod, elapsedMs: run.last.elapsedMs, frames: run.last.frames, gpuRenderer: run.last.environment?.gpuRenderer }
      : run.last,
    wallMs: run.wallMs,
    ...extra,
  };
}

const workDirEntries = async workDir => (await readdir(workDir)).sort();

test('dry-run valida a entrada e mostra o plano sem abrir o navegador', async () => {
  const { inputPath } = await makeInput('dry-run', { profile: 'draft', durationFrames: 900 });
  const run = await runCli(inputPath, ['--dry-run']);
  assert.equal(run.code, 0, run.stderr);
  assert.equal(run.last.status, 'dry-run');
  assert.equal(run.last.workers.length, 3);
  record('dry-run', run);
});

test('entrada inválida sai com 2 e caminho do campo', async () => {
  const { input, inputPath } = await makeInput('invalid', { profile: 'draft', durationFrames: 90, chunkFrames: 30, workers: 2 });
  input.capture.quality = 80;
  await writeFile(inputPath, JSON.stringify(input));
  const run = await runCli(inputPath);
  assert.equal(run.code, 2);
  assert.equal(run.last.code, 'render.input_invalid');
  assert.ok(run.last.detail.issues.some(issue => issue.path === '$.capture.quality'));
  record('invalid', run);
});

test('rascunho de 3 s com 2 workers e 3 chunks', async () => {
  const { inputPath, workDir } = await makeInput('draft-a', { profile: 'draft', durationFrames: 90, chunkFrames: 30, workers: 2 });
  const run = await runCli(inputPath);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assertProtocol(run, 90);
  assert.equal(run.events[0].event, 'started');
  assert.deepEqual(run.events.filter(event => event.event === 'phase').map(event => event.phase), ['capture', 'concat']);
  assert.equal(run.last.captureMethod, 'beginFrame');
  assert.ok(run.last.environment.gpuRenderer.includes('Radeon RX 9060 XT'), run.last.environment.gpuRenderer);
  const info = assertVideo(run.last.partialPath, { width: 720, height: 1280, frames: 90, audio: false });
  assert.deepEqual(await workDirEntries(workDir), ['frame-hashes.json', 'partial.mp4']);
  record('draft-a', run, { probe: info, fps: captureFps(run) });
});

test('render duplo do rascunho gera frame-hashes.json idêntico', async () => {
  const { inputPath } = await makeInput('draft-b', { profile: 'draft', durationFrames: 90, chunkFrames: 30, workers: 2 });
  const run = await runCli(inputPath);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  const a = await readFile(path.join(env.outRoot, 'draft-a', 'work', 'frame-hashes.json'), 'utf8');
  const b = await readFile(run.last.frameHashesPath, 'utf8');
  const parsed = JSON.parse(b);
  assert.equal(parsed.frames.length, 90);
  assert.equal(new Set(parsed.frames.map(frame => frame.sha256)).size, 90, 'cada quadro do stub é diferente');
  assert.equal(b, a, 'frame-hashes.json difere entre os dois renders');
  const probeA = probe(path.join(env.outRoot, 'draft-a', 'work', 'partial.mp4'));
  const probeB = probe(run.last.partialPath);
  delete probeA.bitRate; delete probeB.bitRate;
  assert.deepEqual(probeB, probeA);
  record('draft-b', run, { identicalHashes: true, fps: captureFps(run) });
});

test('entrega de 3 s com narração (AMF) e render duplo idêntico', async () => {
  const runs = [];
  for (const name of ['delivery-a', 'delivery-b']) {
    const { inputPath } = await makeInput(name, { profile: 'delivery', durationFrames: 90, chunkFrames: 30, workers: 3, narration: true });
    const run = await runCli(inputPath);
    assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
    assertProtocol(run, 90);
    assert.deepEqual(run.events.filter(event => event.event === 'phase').map(event => event.phase), ['capture', 'concat', 'mux']);
    assert.equal(run.last.encoder, 'h264_amf');
    const info = assertVideo(run.last.partialPath, { width: 1080, height: 1920, frames: 90, audio: true });
    record(name, run, { probe: info, fps: captureFps(run) });
    runs.push(run);
  }
  assert.equal(await readFile(runs[1].last.frameHashesPath, 'utf8'), await readFile(runs[0].last.frameHashesPath, 'utf8'));
  summary.cases['delivery-b'].identicalHashes = true;
});

test('entrega só com libx264 (B-frames) concatena 3 chunks sem perder quadros', async () => {
  const { inputPath } = await makeInput('delivery-x264', { profile: 'delivery', durationFrames: 90, chunkFrames: 30, workers: 3, encoder: ['libx264'] });
  const run = await runCli(inputPath, ['--promote']);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assert.equal(run.last.encoder, 'libx264');
  assert.ok(run.last.finalPath && existsSync(run.last.finalPath), 'promovido para finalPath');
  const info = assertVideo(run.last.finalPath, { width: 1080, height: 1920, frames: 90, audio: false });
  record('delivery-x264', run, { probe: info, fps: captureFps(run) });
});

test('perfil frame grava os PNGs pedidos', async () => {
  const { inputPath, workDir } = await makeInput('frame', { profile: 'frame', durationFrames: 90, frames: [0, 45, 89] });
  const run = await runCli(inputPath);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assertProtocol(run, 3);
  assert.equal(run.last.files.length, 3);
  for (const file of run.last.files) {
    const bytes = readFileSync(file.path);
    assert.equal(sha256Bytes(bytes), file.sha256);
    assert.equal(bytes.readUInt32BE(16), 1080);
    assert.equal(bytes.readUInt32BE(20), 1920);
  }
  assert.deepEqual(await workDirEntries(workDir), ['frame-hashes.json', 'frames']);
  record('frame', run, { files: run.last.files.map(file => ({ frame: file.frame, sha256: file.sha256 })) });
});

// Overlay (render-input v3, F5): a range across chunk borders, captured with alpha and packed as a PNG MOV.
test('perfil overlay captura o trecho com alpha e monta o MOV de PNG RGBA', async () => {
  const [startFrame, endFrame, chunkFrames, workers] = [20, 95, 30, 2];
  const { input, inputPath, workDir, caseDir } = await makeInput('overlay', { profile: 'delivery', durationFrames: 120, props: { stubOpaqueFrom: 60, stubOpaqueTo: 63 } });
  const chunks = [];
  for (let index = 0; startFrame + index * chunkFrames < endFrame; index++) {
    chunks.push({ index, startFrame: startFrame + index * chunkFrames, endFrame: Math.min(startFrame + (index + 1) * chunkFrames, endFrame), worker: index % workers });
  }
  Object.assign(input, {
    version: 3, profile: 'overlay', capture: { ...CAPTURE.overlay }, plan: { workers, chunkFrames, chunks }, overlay: { startFrame, endFrame },
    encoder: null, audio: null,
    output: { partialPath: path.join(workDir, 'partial.mov'), finalPath: path.join(caseDir, 'overlay.mov'), frameHashesPath: path.join(workDir, 'frame-hashes.json') },
  });
  await writeFile(inputPath, JSON.stringify(input, null, 2));
  const run = await runCli(inputPath);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assertProtocol(run, endFrame - startFrame);
  assert.ok(run.events.some(event => event.event === 'phase' && event.phase === 'pack'));
  assert.deepEqual(run.last.overlay, { startFrame, endFrame });
  const streams = JSON.parse(execFileSync(env.ffprobe, ['-v', 'error', '-count_packets', '-print_format', 'json', '-show_streams', run.last.partialPath],
    { encoding: 'utf8' })).streams;
  assert.deepEqual(streams.map(stream => [stream.codec_type, stream.codec_name, stream.pix_fmt, stream.width, stream.height, stream.r_frame_rate, stream.nb_read_packets]),
    [['video', 'png', 'rgba', 1080, 1920, '30/1', String(endFrame - startFrame)]]);
  // Frame hashes keyed by animation frame; the MOV holds those PNG bytes unchanged (stream copy).
  const hashes = JSON.parse(await readFile(path.join(workDir, 'frame-hashes.json'), 'utf8')).frames;
  assert.deepEqual(hashes.map(entry => entry.frame), Array.from({ length: endFrame - startFrame }, (_, index) => startFrame + index));
  const sampled = path.join(caseDir, 'overlay-frame-40.png');
  // Every packet is a key frame: an input seek to the middle of frame 40 copies exactly that packet.
  execFileSync(env.ffmpeg, ['-v', 'error', '-y', '-ss', String((40 - startFrame + 0.5) / 30), '-i', run.last.partialPath, '-frames:v', '1', '-c:v', 'copy',
    '-f', 'image2', sampled]);
  assert.equal(sha256File(sampled), hashes[40 - startFrame].sha256, 'o MOV guarda os PNGs capturados sem reencode');
  // Alpha: the unpainted page is transparent, the boxes and texts are opaque.
  const rgba = execFileSync(env.ffmpeg, ['-v', 'error', '-i', sampled, '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'], { maxBuffer: 16 * 1024 * 1024 });
  let transparent = 0;
  let opaque = 0;
  for (let offset = 3; offset < rgba.length; offset += 4) {
    if (rgba[offset] === 0) transparent++;
    else if (rgba[offset] === 255) opaque++;
  }
  assert.equal(rgba[3], 0, 'canto superior esquerdo transparente');
  assert.ok(transparent > 1_500_000 && opaque > 50_000, 'transparentes ' + transparent + ', opacos ' + opaque);
  // Frames with every pixel opaque: Chromium drops their alpha channel, and the MOV still decodes them as RGBA.
  // Decoding drops what comes before the seek, so it goes half a frame before frame 60.
  const full = execFileSync(env.ffmpeg, ['-v', 'error', '-ss', String((60 - startFrame - 0.5) / 30), '-i', run.last.partialPath, '-frames:v', '3', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-'],
    { maxBuffer: 64 * 1024 * 1024 });
  assert.equal(full.length, 3 * 1080 * 1920 * 4);
  for (let offset = 3; offset < full.length; offset += 4) if (full[offset] !== 255) assert.fail('quadro opaco com alpha ' + full[offset]);
  // The background of frame 60 (hsl 240, 45%, 18%) survived the conversion.
  assert.deepEqual([...full.subarray(0, 3)].map((value, c) => Math.abs(value - [25, 25, 67][c]) <= 1), [true, true, true], 'cor ' + [...full.subarray(0, 3)]);
  record('overlay', run, { transparent, opaque, frames: hashes.length });
});

test('modo software funciona sem flags de GPU', async () => {
  const { inputPath } = await makeInput('software', { profile: 'draft', durationFrames: 30, chunkFrames: 30, workers: 1, gpu: 'software' });
  const run = await runCli(inputPath);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assert.ok(!run.last.environment.flags.some(flag => flag.startsWith('--use-angle')));
  assert.ok(run.last.environment.flags.includes('--disable-gpu'));
  assertVideo(run.last.partialPath, { width: 720, height: 1280, frames: 30, audio: false });
  record('software', run, { fps: captureFps(run) });
});

test('fallback captureScreenshot forçado', async () => {
  const { inputPath } = await makeInput('fallback', { profile: 'draft', durationFrames: 30, chunkFrames: 30, workers: 1 });
  const run = await runCli(inputPath, ['--force-fallback']);
  assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
  assert.equal(run.last.captureMethod, 'captureScreenshot');
  assert.ok(!run.last.environment.flags.includes('--enable-begin-frame-control'));
  assertVideo(run.last.partialPath, { width: 720, height: 1280, frames: 30, audio: false });
  record('fallback', run, { fps: captureFps(run) });
});

test('requisição de rede bloqueada falha o render e limpa os parciais', async () => {
  const { inputPath, workDir } = await makeInput('blocked', { profile: 'draft', durationFrames: 60, chunkFrames: 30, workers: 2, props: { stubNetworkProbe: 'https://clipforge-blocked.invalid/x.png' } });
  const run = await runCli(inputPath);
  assert.equal(run.code, 1);
  assert.equal(run.last.code, 'render.request_blocked');
  assert.deepEqual(await workDirEntries(workDir), []);
  record('blocked', run);
});

test('seek que rejeita vira render.runtime_error com o quadro', async () => {
  const { inputPath, workDir } = await makeInput('seek-error', { profile: 'draft', durationFrames: 60, chunkFrames: 30, workers: 2, props: { stubSeekThrowsAt: 40 } });
  const run = await runCli(inputPath);
  assert.equal(run.code, 1);
  assert.equal(run.last.code, 'render.runtime_error');
  assert.equal(run.last.frame, 40);
  assert.equal(run.last.chunk, 1);
  assert.deepEqual(await workDirEntries(workDir), []);
  record('seek-error', run);
});

test('cancelar no meio (stdin fechado) mata navegadores e FFmpeg e limpa os parciais', async () => {
  const { inputPath, workDir, caseDir } = await makeInput('cancel', { profile: 'draft', durationFrames: 1800 });
  let closedAt = null;
  const run = await runCli(inputPath, ['--watch-stdin'], {
    stdin: 'pipe',
    onProgress: (count, child) => {
      if (closedAt === null && count >= 300) { closedAt = count; child.stdin.end(); }
    },
  });
  assert.equal(run.code, 1, run.stderr);
  assert.equal(run.last.code, 'render.cancelled');
  assert.ok(closedAt !== null && run.progress.at(-1) < 1800);
  assert.deepEqual(await workDirEntries(workDir), [], 'workDir vazio depois do cancelamento');
  const alive = await waitForNoProcesses(path.basename(env.outRoot) + '\\' + path.basename(caseDir), 10_000);
  assert.deepEqual(alive, [], 'processos órfãos');
  record('cancel', run, { cancelledAt: closedAt, lastProgress: run.progress.at(-1) });
});

test('processo morto à força (como o ProcessTreeKiller sem árvore) não deixa navegador nem FFmpeg vivos', async () => {
  const { inputPath, workDir, caseDir } = await makeInput('hard-kill', { profile: 'draft', durationFrames: 1800 });
  let killedAt = null;
  const run = await runCli(inputPath, [], {
    onProgress: (count, child) => {
      if (killedAt === null && count >= 300) { killedAt = count; child.kill('SIGKILL'); }
    },
  });
  assert.ok(killedAt !== null, 'o render precisava estar em andamento quando o processo foi morto');
  assert.notEqual(run.code, 0);
  const alive = await waitForNoProcesses(path.basename(env.outRoot) + '\\' + path.basename(caseDir), 15_000);
  assert.deepEqual(alive, [], 'chrome-headless-shell/FFmpeg sobreviveram ao renderer');
  const leftovers = await workDirEntries(workDir);
  // The API deletes workDir after a kill; here the test does it.
  await rm(workDir, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  record('hard-kill', run, { killedAt, leftoversBeforeApiCleanup: leftovers });
});

test('render morto no meio e retomado dá o mesmo MP4 de um render sem parada', async () => {
  // libx264: with B-frames the splice is the harder one, and opening the AMF encoder may take seconds per chunk.
  const shape = { profile: 'draft', durationFrames: 72, chunkFrames: 24, workers: 1, encoder: ['libx264'] };
  // A name of its own each time: run_tests.py may run this file again over the same folder to time a slow test.
  const name = 'resume-' + Date.now();
  const whole = await makeInput(name + '-whole', shape);
  const uninterrupted = await runCli(whole.inputPath);
  assert.equal(uninterrupted.code, 0, JSON.stringify(uninterrupted.last) + uninterrupted.stderr);

  const chunks = path.join(env.outRoot, name + '-chunks');
  await mkdir(chunks);
  const killed = await makeInput(name + '-killed', shape);
  // The process dies as soon as the second chunk is signed: its only worker is then on the third.
  let watch;
  const stopped = await runCli(killed.inputPath, ['--resume-dir', chunks], {
    onProgress: (_, child) => {
      watch ??= setInterval(() => { if (existsSync(path.join(chunks, 'chunk-0001.json'))) child.kill('SIGKILL'); }, 20);
    },
  });
  clearInterval(watch);
  assert.notEqual(stopped.code, 0);
  assert.deepEqual(await waitForNoProcesses(name + '-killed', 10_000), []);
  assert.deepEqual((await readdir(chunks)).filter(file => file.endsWith('.json')).sort(), ['chunk-0000.json', 'chunk-0001.json']);
  // One of them half written, as a power cut would leave it.
  const half = path.join(chunks, 'chunk-0000.mp4');
  await writeFile(half, (await readFile(half)).subarray(0, 5000));

  const again = await makeInput(name + '-again', shape);
  const resumed = await runCli(again.inputPath, ['--resume-dir', chunks]);
  assert.equal(resumed.code, 0, JSON.stringify(resumed.last) + resumed.stderr);
  assertProtocol(resumed, 72);
  assert.deepEqual(resumed.last.resumed, { chunks: 1, frames: 24 });
  assert.equal(resumed.progress[0], 24);
  assert.equal(await readFile(resumed.last.frameHashesPath, 'utf8'), await readFile(uninterrupted.last.frameHashesPath, 'utf8'));
  assert.equal(sha256File(resumed.last.partialPath), sha256File(uninterrupted.last.partialPath), 'o MP4 retomado difere');
  record('resume', resumed, { resumed: resumed.last.resumed });
});

for (const [profile, encoder] of [['draft', ['h264_amf', 'libx264']], ['delivery', ['h264_amf', 'libx264']], ['delivery', ['libx264']]]) {
  const name = 'perf-' + profile + '-' + encoder[0];
  test('desempenho: ' + profile + ' de 60 s com o plano padrão (300 quadros, 5 workers), ' + encoder[0], async () => {
    const { inputPath } = await makeInput(name, { profile, durationFrames: 1800, encoder });
    const run = await runCli(inputPath);
    assert.equal(run.code, 0, JSON.stringify(run.last) + run.stderr);
    assert.equal(run.last.encoder, encoder[0]);
    const info = assertVideo(run.last.partialPath, { width: CAPTURE[profile].outputWidth, height: CAPTURE[profile].outputHeight, frames: 1800, audio: false });
    record(name, run, { probe: info, fps: captureFps(run) });
    log(name + ': ' + captureFps(run) + ' fps (' + run.last.elapsedMs + ' ms)');
  });
}
