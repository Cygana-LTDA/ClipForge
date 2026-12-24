import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { RenderError, exitCodeFor } from '../../lib/errors.mjs';
import { buildBoot } from '../../lib/browser.mjs';
import { HORIZONTAL, VERTICAL } from '../../lib/format.mjs';
import {
  countFramesFrom, extractionOrigin, frameUrlPattern, MAX_EXTRACTED_FRAMES, maxExtractedFrames, plannedFrames, primaryRanges, profileWindows,
  resolveVideoFrames, VideoFramesError, videoFrameArgs, videoUsages, withVideoFrames,
} from '../../lib/video-frames.mjs';

const valueAfter = (args, flag) => args[args.indexOf(flag) + 1];
const ID_IMAGE = 'e1000000-0000-4000-8000-000000000001';
const ID_VIDEO = 'e1000000-0000-4000-8000-000000000002';
const here = path.dirname(fileURLToPath(import.meta.url));
const FIXTURES = JSON.parse(readFileSync(path.join(here, '..', '..', '..', 'fixtures', 'video-frames', 'cases.json'), 'utf8'));

/** A composition with one media.video layer of `frames` frames on the video asset. */
function videoComposition({ frames = 4, startSeconds = 0, loop = true } = {}) {
  return {
    scenes: [{
      kind: 'layers', startFrame: 0, durationFrames: frames,
      layers: [{ element: { id: 'media.video', version: 1 }, startFrame: 0, endFrame: frames, props: { asset: ID_VIDEO, startSeconds, loop } }],
    }],
  };
}

function input(extra = {}) {
  return {
    profile: 'draft',
    ffmpeg: { executablePath: 'ffmpeg' },
    composition: videoComposition(),
    allowedRoots: ['C:\\roots\\a'],
    assets: [
      { assetId: ID_IMAGE, kind: 'image', path: 'C:\\roots\\a\\img.jpg', sha256: 'a'.repeat(64) },
      { assetId: ID_VIDEO, kind: 'video', path: 'C:\\roots\\a\\clip.mp4', sha256: 'b'.repeat(64) },
    ],
    ...extra,
  };
}

const usageKey = usage => [usage.assetId, String(usage.start).padStart(8, '0'), String(usage.length).padStart(8, '0'), usage.loop].join('|');
const sortUsages = list => [...list].sort((a, b) => usageKey(a).localeCompare(usageKey(b)));

// The shared fixtures (animation/fixtures/video-frames/cases.json) are run by the C# Core too (AnimationVideoFramesTests).
for (const fixture of FIXTURES.cases) {
  test('regra compartilhada: ' + fixture.name, async () => {
    const kinds = new Map(fixture.assets.map(asset => [asset.assetId.toLowerCase(), asset.kind]));
    const expected = fixture.expected;
    // A `request` case runs the profile-window rule too (the mount frame [0, 1) is added; P1 frame-0 regression).
    const windows = fixture.request ? profileWindows(fixture.request) : fixture.windows ?? null;
    if (fixture.request) assert.deepEqual(windows, expected.windows);
    const usages = videoUsages(fixture.composition, kinds, windows);
    assert.deepEqual(sortUsages(usages), sortUsages(expected.usages));
    const ranges = primaryRanges(usages);
    assert.deepEqual(Object.fromEntries(ranges), expected.primaryRanges);
    assert.equal(plannedFrames(ranges), expected.plannedFrames);
    const calls = {};
    const extract = async (assetId, start, length) => {
      (calls[assetId] ??= []).push([start, length]);
      return Math.max(0, Math.min(fixture.videoFrames[assetId] - start, length));
    };
    const known = new Map(Object.entries(fixture.known ?? {}));
    const run = resolveVideoFrames({ usages, extract, known, limit: FIXTURES.limit });
    if (expected.error) {
      await assert.rejects(run, error => {
        assert.ok(error instanceof VideoFramesError);
        assert.equal(error.code, expected.error.code);
        assert.equal(error.assetId, expected.error.assetId);
        return true;
      });
      return;
    }
    const resolved = await run;
    assert.deepEqual(Object.fromEntries([...resolved].map(([id, value]) => [id, value.count])), expected.count);
    for (const id of Object.keys(expected.extractions)) assert.deepEqual(calls[id] ?? [], expected.extractions[id], 'extrações de ' + id);
    assert.deepEqual(Object.keys(calls).filter(id => !(id in expected.extractions)), [], 'nenhuma extração fora do esperado');
  });
}

test('o limite é 2 × o máximo de quadros de um documento', () => {
  assert.equal(MAX_EXTRACTED_FRAMES, 10_800);
  assert.equal(FIXTURES.limit, MAX_EXTRACTED_FRAMES);
  assert.deepEqual([VERTICAL, HORIZONTAL].map(maxExtractedFrames), [FIXTURES.limit, FIXTURES.limitHorizontal]);
  assert.equal(FIXTURES.limitHorizontal, 72_000);
});

test('argumentos: origem em segundo inteiro, -frames e -start_number absolutos, sem áudio, JPEG BT.601 de faixa cheia', () => {
  const args = videoFrameArgs({ input: 'C:\\v\\clip.mp4', outputDir: 'C:\\w\\video-0', start: 905, length: 120 });
  // 905 → origem no segundo 29 (quadro 870), 35 quadros descartados pelo trim.
  assert.deepEqual(extractionOrigin(905), { seconds: 29, skip: 35 });
  assert.equal(valueAfter(args, '-ss'), '29');
  assert.ok(args.indexOf('-ss') < args.indexOf('-i'), '-ss antes de -i (busca na entrada)');
  assert.ok(args.includes('-noaccurate_seek') && args.includes('-copyts'));
  assert.equal(valueAfter(args, '-i'), 'C:\\v\\clip.mp4');
  assert.equal(valueAfter(args, '-frames:v'), '120');
  assert.equal(valueAfter(args, '-start_number'), '905');
  assert.equal(valueAfter(args, '-fps_mode'), 'passthrough');
  assert.ok(args.includes('-an'));
  const filter = valueAfter(args, '-vf');
  assert.match(filter, /^fps=30:start_time=29,trim=start_frame=35,setpts=PTS-STARTPTS,scale=w=min\(1080\\,iw\):h=min\(1920\\,ih\):force_original_aspect_ratio=decrease/);
  assert.match(filter, /out_color_matrix=bt601:out_range=pc/);
  assert.match(filter, /format=yuvj420p$/);
  assert.ok(args.at(-1).endsWith('f-%06d.jpg'));
  assert.ok(args.includes('-nostdin'));
  // Abaixo de 2 s a origem é 0 e o trim pula o próprio início.
  assert.deepEqual(extractionOrigin(0), { seconds: 0, skip: 0 });
  assert.deepEqual(extractionOrigin(59), { seconds: 0, skip: 59 });
  assert.deepEqual(extractionOrigin(60), { seconds: 1, skip: 30 });
  assert.throws(() => videoFrameArgs({ input: 'a', outputDir: 'b', start: 0, length: 0 }));
});

test('o padrão de URL mantém %06d sem codificar e vem de uma URL file://', () => {
  const pattern = frameUrlPattern(path.join(tmpdir(), 'cf frames', 'video-0'));
  assert.match(pattern, /^file:\/\/\/.+\/video-0\/f-%06d\.jpg$/);
  assert.ok(pattern.includes('cf%20frames'), 'o resto do caminho é codificado');
  assert.ok(!pattern.includes('%25'));
});

test('countFramesFrom conta só a sequência contígua a partir do início pedido e ignora outros nomes', () => {
  assert.equal(countFramesFrom([], 0, 10), 0);
  assert.equal(countFramesFrom(['f-000000.jpg', 'f-000001.jpg', 'f-000002.jpg', 'leia-me.txt'], 0, 10), 3);
  assert.equal(countFramesFrom(['f-000001.jpg'], 0, 10), 0, 'sem o quadro inicial nada foi produzido');
  assert.equal(countFramesFrom(['f-000040.jpg', 'f-000041.jpg', 'f-000043.jpg'], 40, 10), 2);
  assert.equal(countFramesFrom(['f-000040.jpg', 'f-000041.jpg', 'f-000042.jpg'], 40, 2), 2, 'nunca passa do comprimento pedido');
});

test('janelas por perfil: overlay usa o trecho, frame os quadros pedidos (os dois com o quadro 0 do ready), os outros a composição inteira', () => {
  assert.deepEqual(profileWindows({ profile: 'overlay', overlay: { startFrame: 30, endFrame: 120 } }), [[0, 1], [30, 120]]);
  assert.deepEqual(profileWindows({ profile: 'overlay', overlay: { startFrame: 0, endFrame: 120 } }), [[0, 120]]);
  assert.deepEqual(profileWindows({ profile: 'frame', frames: [0, 15] }), [[0, 1], [15, 16]]);
  assert.deepEqual(profileWindows({ profile: 'frame', frames: [10, 40, 70] }), [[0, 1], [10, 11], [40, 41], [70, 71]]);
  assert.deepEqual(profileWindows({ profile: 'frame', frames: [2, 1] }), [[0, 3]], 'ordenadas e unidas');
  for (const profile of ['draft', 'delivery', 'lint']) assert.equal(profileWindows({ profile, frames: [1] }), null);
});

test('sem vídeos (ou sem vídeo na composição), a entrada volta como estava', async () => {
  const noVideo = input({ assets: [{ assetId: ID_IMAGE, kind: 'image', path: 'C:\\roots\\a\\img.jpg', sha256: 'a'.repeat(64) }] });
  const never = () => assert.fail('não deve rodar o FFmpeg');
  assert.equal(await withVideoFrames(noVideo, { dir: 'C:\\w\\video-frames', run: never }), noVideo);
  const unused = input({ composition: { scenes: [{ kind: 'layers', startFrame: 0, durationFrames: 10, layers: [] }] } });
  assert.equal(await withVideoFrames(unused, { dir: 'C:\\w\\video-frames', run: never }), unused);
  // Um pedido de quadro que não mostra o vídeo (nem no quadro 0, que o ready monta) também não extrai nada.
  const later = { scenes: [{ kind: 'layers', startFrame: 0, durationFrames: 60, layers: [
    { element: { id: 'media.video', version: 1 }, startFrame: 30, endFrame: 40, props: { asset: ID_VIDEO, startSeconds: 0, loop: true } }] }] };
  const elsewhere = input({ profile: 'frame', frames: [50], composition: later });
  assert.equal(await withVideoFrames(elsewhere, { dir: 'C:\\w\\video-frames', run: never }), elsewhere);
});

/** A fake FFmpeg that writes the frames of [start, start + length) of a video with `total` frames. */
function fakeFfmpeg(total, calls = []) {
  return async (exe, args) => {
    calls.push([exe, args]);
    const outputDir = path.dirname(args.at(-1));
    const start = Number(valueAfter(args, '-start_number'));
    const length = Number(valueAfter(args, '-frames:v'));
    for (let i = start; i < Math.min(total, start + length); i++) await writeFile(path.join(outputDir, `f-${String(i).padStart(6, '0')}.jpg`), 'x');
    return { code: 0, stderr: '' };
  };
}

test('com vídeo: extrai o intervalo, anota frames no asset e libera a pasta para a página', async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const calls = [];
    const original = input({ composition: videoComposition({ frames: 4, startSeconds: 1 }) });
    const result = await withVideoFrames(original, { dir: path.join(work, 'video-frames'), run: fakeFfmpeg(1000, calls) });
    assert.equal(calls.length, 1);
    assert.equal(calls[0][0], 'ffmpeg');
    assert.equal(valueAfter(calls[0][1], '-i'), 'C:\\roots\\a\\clip.mp4');
    assert.equal(valueAfter(calls[0][1], '-start_number'), '30');
    assert.equal(valueAfter(calls[0][1], '-frames:v'), '4');
    assert.equal(result.assets[0].frames, undefined, 'a imagem não ganha frames');
    assert.equal(result.assets[1].frames.count, 34, 'limite inferior: o maior início + produzidos');
    assert.equal(result.assets[1].frames.fps, 30);
    assert.match(result.assets[1].frames.urlPattern, /video-0\/f-%06d\.jpg$/);
    assert.deepEqual(result.allowedRoots, ['C:\\roots\\a', path.join(work, 'video-frames')]);
    assert.equal(original.allowedRoots.length, 1, 'a entrada original não é alterada');
    assert.equal(original.assets[1].frames, undefined);
    // O boot entrega os frames ao runtime.
    const boot = buildBoot({ ...result, composition: {}, fonts: [] });
    assert.deepEqual(boot.assets[ID_VIDEO].frames, result.assets[1].frames);
    assert.equal(boot.assets[ID_IMAGE].frames, undefined);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('fase 2: vídeo curto em loop extrai as voltas que faltam, e count é o total exato', async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const calls = [];
    const original = input({ composition: videoComposition({ frames: 50, startSeconds: 1, loop: true }) });
    const result = await withVideoFrames(original, { dir: path.join(work, 'vf'), run: fakeFfmpeg(45, calls) });
    assert.deepEqual(calls.map(([, args]) => [valueAfter(args, '-start_number'), valueAfter(args, '-frames:v')]), [['30', '50'], ['0', '30']]);
    assert.equal(result.assets[1].frames.count, 45);
    assert.equal((await readdir(path.join(work, 'vf', 'video-0'))).length, 45);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('overlay: só o trecho do overlay é extraído, mais o quadro 0 que o ready monta', async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const calls = [];
    const original = input({ profile: 'overlay', overlay: { startFrame: 100, endFrame: 130 }, composition: videoComposition({ frames: 300 }) });
    await withVideoFrames(original, { dir: path.join(work, 'vf'), run: fakeFfmpeg(1000, calls) });
    assert.deepEqual(calls.map(([, args]) => [valueAfter(args, '-start_number'), valueAfter(args, '-frames:v')]), [['0', '1'], ['100', '30']]);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('frame sem o quadro 0: o quadro de vídeo do 0 (montado no ready) também é extraído', async () => {
  // Regressão P1: pedir 10,40,70 de um vídeo mostrado desde o quadro 0 falhava no ready com
  // runtime.asset_load_failed em f-000000.jpg, porque só os quadros pedidos eram extraídos.
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const calls = [];
    const original = input({ profile: 'frame', frames: [10, 40, 70], composition: videoComposition({ frames: 90 }) });
    const result = await withVideoFrames(original, { dir: path.join(work, 'vf'), run: fakeFfmpeg(1000, calls) });
    assert.deepEqual(calls.map(([, args]) => [valueAfter(args, '-start_number'), valueAfter(args, '-frames:v')]),
      [['0', '1'], ['10', '1'], ['40', '1'], ['70', '1']]);
    assert.deepEqual((await readdir(path.join(work, 'vf', 'video-0'))).sort(), ['f-000000.jpg', 'f-000010.jpg', 'f-000040.jpg', 'f-000070.jpg']);
    assert.equal(result.assets[1].frames.count, 71);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('erros: FFmpeg falhando é render.asset_missing; início depois do fim e limite têm códigos próprios de entrada', async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    await assert.rejects(withVideoFrames(input(), { dir: path.join(work, 'a'), run: async () => ({ code: 1, stderr: 'Invalid data found' }) }), error => {
      assert.ok(error instanceof RenderError);
      assert.equal(error.code, 'render.asset_missing');
      assert.match(error.message, /Invalid data found/);
      return true;
    });
    await assert.rejects(withVideoFrames(input(), { dir: path.join(work, 'b'), run: async () => ({ code: 0, stderr: '' }) }), error => {
      assert.equal(error.code, 'render.video_start_after_end');
      assert.equal(error.detail.assetId, ID_VIDEO);
      return true;
    });
    const many = input({ composition: videoComposition({ frames: 5400 }) });
    await assert.rejects(withVideoFrames(many, { dir: path.join(work, 'c'), run: () => assert.fail('o limite vem antes do FFmpeg'), limit: 5399 }),
      { code: 'render.video_frames_limit' });
    assert.equal(exitCodeFor('render.video_frames_limit'), 2);
    assert.equal(exitCodeFor('render.video_start_after_end'), 2);
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

const ffmpegPresent = spawnSync('ffmpeg', ['-version'], { stdio: 'ignore' }).status === 0;

function makeVideo(file, seconds, rate) {
  const make = spawnSync('ffmpeg', ['-hide_banner', '-v', 'error', '-y', '-f', 'lavfi', '-i', `testsrc2=s=160x284:d=${seconds}:r=${rate}`,
    '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-g', '48', file]);
  assert.equal(make.status, 0, String(make.stderr));
}

test('FFmpeg real: vídeo de 34 s, trecho depois dos 30 s, volta do loop e índices absolutos', { skip: !ffmpegPresent && 'FFmpeg ausente' }, async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const video = path.join(work, 'clip.mp4');
    makeVideo(video, 34, 30);
    // 33 s → quadro 990; 60 quadros passam do fim (1020 quadros), o loop volta ao 0.
    const original = input({
      assets: [{ assetId: ID_VIDEO, kind: 'video', path: video, sha256: 'b'.repeat(64) }],
      composition: videoComposition({ frames: 60, startSeconds: 33, loop: true }),
    });
    const result = await withVideoFrames(original, { dir: path.join(work, 'frames') });
    const { count, urlPattern } = result.assets[0].frames;
    assert.equal(count, 1020);
    const files = (await readdir(path.join(work, 'frames', 'video-0'))).sort();
    assert.equal(files[0], 'f-000000.jpg');
    assert.equal(files.at(-1), 'f-001019.jpg');
    assert.equal(files.length, 30 + 30, '990..1019 e as voltas 0..29');
    assert.ok(fileURLToPath(urlPattern.replace('%06d', '001019')).endsWith('f-001019.jpg'));
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});

test('FFmpeg real: o mesmo índice dá a mesma imagem em qualquer intervalo, também com fonte de 25 fps', { skip: !ffmpegPresent && 'FFmpeg ausente' }, async () => {
  const work = await mkdtemp(path.join(tmpdir(), 'cf-vf-'));
  try {
    const video = path.join(work, 'v25.mp4');
    makeVideo(video, 4, 25);
    const extract = async (dir, start, length) => {
      const out = path.join(work, dir);
      await import('node:fs/promises').then(fs => fs.mkdir(out, { recursive: true }));
      const run = spawnSync('ffmpeg', videoFrameArgs({ input: video, outputDir: out, start, length }));
      assert.equal(run.status, 0, String(run.stderr));
      return out;
    };
    const full = await extract('full', 0, 200);
    assert.equal(countFramesFrom(await readdir(full), 0, 200), 120);
    for (const start of [4, 61, 77]) {
      const part = await extract('r' + start, start, 12);
      for (const name of await readdir(part)) {
        assert.deepEqual(await readFile(path.join(part, name)), await readFile(path.join(full, name)), 'quadro ' + name + ' do intervalo ' + start);
      }
    }
  } finally {
    await rm(work, { recursive: true, force: true });
  }
});
