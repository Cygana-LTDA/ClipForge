// Render orchestration: browsers, static chunk plan, capture, encode, concat,
// mux, self-probe and frame hashes (docs/index.html#animacao-render-input).
//
// Failure model: the first error wins. It stops every process at once
// (Cleanup.stopProcesses), the remaining workers unwind, and the caller
// (cli.mjs) deletes the partial files and writes one `error` event.
import { createHash } from 'node:crypto';
import { mkdir, rename, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import {
  assertPageHealthy, buildBoot, captureFrame, guardPage, launchBrowser, loadRuntime, openPage, probeBrowser, seekFrame,
} from './browser.mjs';
import { RenderError, untrustedTail } from './errors.mjs';
import {
  audioTrack, concatArgs, concatList, muxArgs, overlayFrameName, overlayProbeMismatches, packOverlayArgs, parseProbe, probeArgs, probeMismatches, FPS,
} from './ffmpeg.mjs';
import { pngColor } from './image.mjs';
import { opaqueToRgba } from './png.mjs';
import { chromiumArgs } from './flags.mjs';
import { formatOf } from './format.mjs';
import { checkGpu } from './gpu.mjs';
import { clearGpuNotes } from './gpu-notes.mjs';
import { chooseEncoder, ffmpegVersion, ffprobeFor, runProcess, startChunkEncoder } from './encode.mjs';
import { chunkFileName, chunksForWorker, longLimitMs } from './plan.mjs';
import { ProgressCounter } from './protocol.mjs';
import { withLottieData } from './lottie.mjs';
import { PINNED_BROWSER_VERSION } from './preflight.mjs';
import { CONCAT_LIST, openChunkStore } from './resume.mjs';
import { withVideoFrames } from './video-frames.mjs';

export const STALL_TIMEOUT_MS = 60_000;

const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');

export async function render(input, { protocol, cleanup, signal, forceFallback = false, promote = false, resumeDir = null, rendererVersion, now = () => Date.now() }) {
  const startedAt = now();
  const ctx = { aborted: null };
  const abortWith = error => {
    if (ctx.aborted) return;
    ctx.aborted = error;
    cleanup.stopProcesses().catch(() => {});
  };
  const onAbort = () => abortWith(new RenderError('render.cancelled', 'Render cancelado (' + (signal.reason ?? 'sinal') + '); arquivos parciais apagados.'));
  if (signal?.aborted) onAbort();
  signal?.addEventListener('abort', onAbort, { once: true });
  try {
    const job = prepare(input, cleanup);
    // Video assets become pre-extracted frames before any browser starts (lib/video-frames.mjs); no video, no change.
    input = await withLottieData(input);
    input = await withVideoFrames(input, { dir: path.join(job.privateDir, 'video-frames'), cleanup });
    if (input.browser.gpu.mode === 'gpu' || input.encoder?.preference.includes('h264_amf')) {
      await clearGpuNotes({ browser: input.browser.executablePath, dir: job.privateDir, signal });
      if (ctx.aborted) throw ctx.aborted;
    }
    if (input.profile === 'lint') {
      // Loaded on demand: the lint analyzers are TypeScript modules (lib/lint.mjs).
      const { renderLint } = await import('./lint.mjs');
      return await renderLint(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, rendererVersion, startedAt, now });
    }
    if (input.profile === 'overlay') {
      return await renderOverlay(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, promote, rendererVersion, startedAt, now });
    }
    return input.profile === 'frame'
      ? await renderFrames(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, rendererVersion, startedAt, now })
      : await renderVideo(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, promote, resumeDir, rendererVersion, startedAt, now });
  } catch (error) {
    // A cancellation or an earlier worker failure explains the follow-up
    // errors (closed sessions, broken pipes); report the cause.
    throw ctx.aborted ?? error;
  } finally {
    signal?.removeEventListener('abort', onAbort);
  }
}

// Paths the renderer creates. All live inside workDir, which preflight found
// empty, so deleting them on failure cannot remove anything of the user's.
function prepare(input, cleanup) {
  const workDir = input.workDir;
  const job = {
    privateDir: cleanup.trackPath(path.join(workDir, '.renderer')),
    chunksDir: cleanup.trackPath(path.join(workDir, 'chunks')),
    frameHashesPath: cleanup.trackPath(input.output.frameHashesPath),
  };
  if (input.profile === 'frame') job.framesDir = cleanup.trackPath(input.output.framesDir);
  else if (input.profile === 'lint') job.lintPath = cleanup.trackPath(input.output.lintPath);
  else job.partialPath = cleanup.trackPath(input.output.partialPath);
  return job;
}

// Exported for the lint profile (lib/lint.mjs), which reuses the browser setup.
export function captureSettings(input) {
  const capture = input.capture;
  return { format: capture.format, quality: capture.quality, deviceScaleFactor: capture.deviceScaleFactor, width: capture.outputWidth, height: capture.outputHeight };
}

// Launches `count` browsers, checks version and GPU in each and probes
// beginFrame. If any probe fails the whole render switches to the fallback
// method (one method per render, reported in `started` and `result`).
export async function startBrowsers(input, job, count, { cleanup, protocol, ctx, forceFallback }) {
  const settings = captureSettings(input);
  const layout = formatOf(input.composition);
  const gpu = input.browser.gpu;
  const launchAll = async (beginFrame, tag) => {
    const args = chromiumArgs({ gpuMode: gpu.mode, adapterLuid: gpu.adapterLuid, beginFrame, deviceScaleFactor: settings.deviceScaleFactor, layout });
    await mkdir(job.privateDir, { recursive: true });
    const settled = await Promise.allSettled(Array.from({ length: count }, async (_, worker) => {
      const browser = await launchBrowser({ executablePath: input.browser.executablePath, args, userDataDir: path.join(job.privateDir, 'profile-' + tag + worker) });
      cleanup.trackBrowser(browser);
      return browser;
    }));
    const failed = settled.find(item => item.status === 'rejected');
    if (failed) {
      if (ctx.aborted) throw ctx.aborted;
      throw new RenderError('render.browser_missing', 'chrome-headless-shell não iniciou: ' + untrustedTail(failed.reason?.message, 400));
    }
    const browsers = settled.map(item => item.value);
    for (const browser of browsers) {
      const version = await browser.version();
      if (!version.includes(PINNED_BROWSER_VERSION)) {
        throw new RenderError('render.browser_mismatch', 'O navegador se identificou como ' + untrustedTail(version, 80) + '; esperado ' + PINNED_BROWSER_VERSION + '.');
      }
    }
    const probes = await Promise.all(browsers.map(browser => probeBrowser(browser, { beginFrame, ...settings, layout })));
    let gpuRenderer = null;
    probes.forEach((probe, worker) => {
      const verdict = checkGpu(probe.webgl, { mode: gpu.mode, expectedAdapter: gpu.expectedAdapter });
      if (!verdict.ok) {
        throw new RenderError('render.gpu_unexpected', 'Worker ' + worker + ': ' + verdict.reason + '. Renderer WebGL: ' + untrustedTail(verdict.renderer ?? 'nenhum', 200) + '.', { detail: { worker, renderer: verdict.renderer, adapterLuid: gpu.adapterLuid, expectedAdapter: gpu.expectedAdapter } });
      }
      if (worker === 0) gpuRenderer = verdict.renderer;
    });
    return { browsers, args, probes, gpuRenderer };
  };

  const wantBeginFrame = input.capture.method === 'beginFrame' && !forceFallback;
  if (wantBeginFrame) {
    const first = await launchAll(true, 'b');
    const failedProbe = first.probes.findIndex(probe => !probe.beginFrameOk);
    if (failedProbe === -1) return { ...first, method: 'beginFrame' };
    const reason = first.probes[failedProbe].beginFrameReason;
    if (input.capture.fallback === null) {
      throw new RenderError('render.capture_failed', 'beginFrame falhou na sondagem (' + reason + ') e capture.fallback é null.', { detail: { worker: failedProbe, reason } });
    }
    protocol.warning('render.capture_fallback', 'beginFrame falhou na sondagem do worker ' + failedProbe + ' (' + reason + '); o render inteiro usa ' + input.capture.fallback + '.');
    for (const browser of first.browsers) cleanup.forgetBrowser(browser);
    await Promise.all(first.browsers.map(browser => browser.close().catch(() => browser.process()?.kill('SIGKILL'))));
  }
  if (input.capture.fallback === null && !wantBeginFrame) {
    throw new RenderError('render.capture_failed', '--force-fallback pedido, mas capture.fallback é null.');
  }
  return { ...(await launchAll(false, 'f')), method: input.capture.fallback };
}

export function environmentOf(input, { args, gpuRenderer, ffmpeg, rendererVersion }) {
  return {
    renderer: rendererVersion,
    manifestSha256: input.composition.manifestSha256,
    runtimeBundleSha256: input.runtime.bundleSha256,
    browserVersion: input.browser.version,
    browserSha256: input.browser.sha256,
    flags: args,
    gpuRenderer,
    captureFormat: input.capture.format,
    quality: input.capture.quality,
    deviceScaleFactor: input.capture.deviceScaleFactor,
    ffmpegVersion: ffmpeg,
  };
}

export async function writeFrameHashes(input, job, environment, frames) {
  const document = {
    revisionId: input.revisionId,
    documentSha256: input.composition.documentSha256,
    profile: input.profile,
    plan: input.plan,
    environment,
    frames,
  };
  await writeFile(job.frameHashesPath, JSON.stringify(document, null, 2) + '\n');
}

// Opens a fresh page with the runtime ready. A fresh page per chunk keeps each
// frame's history a function of the static plan (#animacao-determinismo).
export async function openRuntimePage(input, browser, method, where) {
  const beginFrame = method === 'beginFrame';
  const { page, session } = await openPage(browser, { beginFrame, deviceScaleFactor: input.capture.deviceScaleFactor, transparent: input.profile === 'overlay', layout: formatOf(input.composition) });
  const state = await guardPage(session, input.allowedRoots);
  await loadRuntime(session, { entry: input.runtime.entry, boot: buildBoot(input), beginFrame, durationFrames: input.composition.durationFrames, state, where });
  return { page, session, state };
}

// The browser a worker uses for its chunk `position`. A plan cut by scenes in perspective gives each chunk a fresh one:
// a page repeats its captures only when nothing else in perspective ran before it, and the GPU process keeps state from
// the pages it already closed (docs/index.html#animacao-determinismo). Other plans keep one browser per worker.
async function browserForChunk(input, job, started, worker, position, chunk, options) {
  if (position === 0 || !input.plan.cuts) return started.browsers[worker];
  const old = started.browsers[worker];
  options.cleanup.forgetBrowser(old);
  await old.close().catch(() => old.process()?.kill('SIGKILL'));
  const fresh = await startBrowsers(input, { ...job, privateDir: path.join(job.privateDir, 'chunk-' + chunk.index) }, 1, options);
  started.browsers[worker] = fresh.browsers[0];
  // The cleanup of an aborted render may have run while this one was starting.
  if (options.ctx.aborted) await fresh.browsers[0].close().catch(() => fresh.browsers[0].process()?.kill('SIGKILL'));
  if (fresh.method !== started.method) {
    throw new RenderError('render.capture_failed', 'O navegador do chunk ' + chunk.index + ' captura por ' + fresh.method + '; os anteriores, por ' + started.method + '.', { detail: { worker, chunk: chunk.index } });
  }
  return fresh.browsers[0];
}

export function startWatchdog(activity, abortWith) {
  const timer = setInterval(() => {
    const time = Date.now();
    activity.forEach((last, worker) => {
      if (last !== null && time - last > STALL_TIMEOUT_MS) {
        abortWith(new RenderError('render.stalled', 'Worker ' + worker + ' ficou ' + STALL_TIMEOUT_MS / 1000 + ' s sem progresso.', { detail: { worker } }));
      }
    });
  }, 1000);
  timer.unref?.();
  return () => clearInterval(timer);
}

async function renderVideo(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, promote, resumeDir, rendererVersion, startedAt, now }) {
  const ffmpeg = input.ffmpeg.executablePath;
  const settings = captureSettings(input);
  const durationFrames = input.composition.durationFrames;
  const plan = input.plan;
  const hasAudio = input.audio !== null;

  const version = await ffmpegVersion(ffmpeg, cleanup);
  const { encoder, attempts } = await chooseEncoder({ ffmpeg, preference: input.encoder.preference, profile: input.profile, width: settings.width, height: settings.height, cleanup });
  if (attempts.length > 0) protocol.warning('render.encoder_fallback', 'Encoder ' + attempts.map(item => item.encoder).join(', ') + ' indisponível; usando ' + encoder + '.', { detail: { attempts } });

  const started = await startBrowsers(input, job, plan.workers, { cleanup, protocol, ctx, forceFallback });
  const environment = environmentOf(input, { args: started.args, gpuRenderer: started.gpuRenderer, ffmpeg: version, rendererVersion });
  protocol.started({ profile: input.profile, captureMethod: started.method, encoder, environment });

  // Chunks of an interrupted render of this same input (lib/resume.mjs); null without --resume-dir.
  const store = resumeDir ? await openChunkStore(resumeDir, { input, started, encoder, ...settings, protocol, cleanup }) : null;
  const resumed = { chunks: store?.ready.size ?? 0, frames: store?.frames ?? 0 };

  protocol.phase('capture');
  await mkdir(job.chunksDir, { recursive: true });
  const progress = new ProgressCounter(protocol, durationFrames);
  progress.add(resumed.frames);
  progress.flush();
  const hashes = new Array(durationFrames).fill(null);
  for (const chunk of plan.chunks) store?.ready.get(chunk.index)?.forEach((hash, offset) => { hashes[chunk.startFrame + offset] = hash; });
  const activity = started.browsers.map(() => now());
  const stopWatchdog = startWatchdog(activity, abortWith);

  const runWorker = async worker => {
    // The plan stays the one of the whole video: a chunk keeps its worker, its page and its frames when others are ready.
    const pending = chunksForWorker(plan, worker).filter(chunk => !store?.ready.has(chunk.index));
    for (const [position, chunk] of pending.entries()) {
      if (ctx.aborted) return;
      const browser = await browserForChunk(input, job, started, worker, position, chunk, { cleanup, protocol, ctx, forceFallback });
      activity[worker] = now();
      if (ctx.aborted) return;
      const where = { chunk: chunk.index };
      const { page, session, state } = await openRuntimePage(input, browser, started.method, where);
      activity[worker] = now();
      if (ctx.aborted) return;
      const chunkFile = path.join(job.chunksDir, chunkFileName(chunk.index));
      const chunkEncoder = startChunkEncoder({ ffmpeg, profile: input.profile, encoder, imageFormat: settings.format, output: chunkFile, cleanup, chunk: chunk.index });
      for (let frame = chunk.startFrame; frame < chunk.endFrame; frame++) {
        if (ctx.aborted) return;
        const at = { chunk: chunk.index, frame };
        await seekFrame(session, frame, { beginFrame: started.method === 'beginFrame', where: at });
        const bytes = await captureFrame(session, { method: started.method, ...settings, where: at });
        assertPageHealthy(state, at);
        // Hash of the captured bytes before FFmpeg: the determinism evidence.
        hashes[frame] = sha256(bytes);
        await chunkEncoder.write(bytes);
        progress.add(1);
        activity[worker] = now();
      }
      await chunkEncoder.finish();
      await store?.keep(chunk, chunkFile, hashes.slice(chunk.startFrame, chunk.endFrame));
      await page.close().catch(() => {});
      activity[worker] = now();
    }
    activity[worker] = null; // done: the watchdog ignores it
  };

  try {
    await Promise.allSettled(started.browsers.map((_, worker) => runWorker(worker).catch(error => abortWith(error))));
  } finally {
    stopWatchdog();
  }
  if (ctx.aborted) throw ctx.aborted;
  progress.flush();
  for (const browser of started.browsers) cleanup.forgetBrowser(browser);
  await Promise.all(started.browsers.map(browser => browser.close().catch(() => browser.process()?.kill('SIGKILL'))));
  const missing = hashes.findIndex(hash => hash === null);
  if (missing !== -1) throw new RenderError('render.capture_failed', 'O quadro ' + missing + ' não foi capturado.', { frame: missing });

  protocol.phase('concat');
  const chunksDir = store?.dir ?? job.chunksDir;
  const names = plan.chunks.map(chunk => chunkFileName(chunk.index));
  for (const name of names) {
    try {
      await stat(path.join(chunksDir, name));
    } catch {
      throw new RenderError('render.concat_failed', 'Chunk ausente: ' + name + '.');
    }
  }
  const list = path.join(chunksDir, CONCAT_LIST);
  await writeFile(list, concatList(names));
  const concatOutput = hasAudio ? path.join(job.privateDir, 'video.mp4') : job.partialPath;
  const concat = await runProcess(ffmpeg, concatArgs({ list, output: concatOutput, faststart: !hasAudio }), { cleanup, timeoutMs: longLimitMs(300_000, durationFrames) });
  if (ctx.aborted) throw ctx.aborted;
  if (concat.code !== 0) throw new RenderError('render.concat_failed', 'FFmpeg falhou ao concatenar os chunks (código ' + concat.code + ').', { detail: { stderr: untrustedTail(concat.stderr) } });

  if (hasAudio) {
    protocol.phase('mux');
    const mux = await runProcess(ffmpeg, muxArgs({ video: concatOutput, audio: audioTrack(input.audio).path, durationSeconds: durationFrames / FPS, profile: input.profile, output: job.partialPath }), { cleanup, timeoutMs: longLimitMs(300_000, durationFrames) });
    if (ctx.aborted) throw ctx.aborted;
    if (mux.code !== 0) throw new RenderError('render.encoder_failed', 'FFmpeg falhou ao acrescentar o áudio (código ' + mux.code + ').', { detail: { phase: 'mux', stderr: untrustedTail(mux.stderr) } });
  }

  // Self-check with the API's own probe rules, so a bad partial fails here
  // with a precise message instead of later in the API.
  let probe = null;
  const ffprobe = ffprobeFor(ffmpeg);
  if (ffprobe) {
    const result = await runProcess(ffprobe, probeArgs(job.partialPath), { cleanup, timeoutMs: longLimitMs(60_000, durationFrames) });
    if (result.code !== 0) throw new RenderError('render.concat_failed', 'ffprobe não leu o MP4 montado.', { detail: { stderr: untrustedTail(result.stderr) } });
    try {
      probe = parseProbe(result.stdout);
    } catch {
      throw new RenderError('render.concat_failed', 'ffprobe devolveu JSON ilegível para o MP4 montado.');
    }
    const problems = probeMismatches(probe, { width: settings.width, height: settings.height, frames: durationFrames, hasAudio, mixed: Boolean(input.audio?.mix) });
    // Chunks that do not add up to the video would fail the same way in every resumed render.
    if (problems.length > 0) await store?.discard();
    if (problems.length > 0) throw new RenderError('render.concat_failed', 'O MP4 montado não passou na conferência: ' + problems.join('; ') + '.', { detail: { problems, probe } });
  } else if (promote) {
    throw new RenderError('render.ffmpeg_missing', '--promote exige ffprobe ao lado do FFmpeg (' + path.dirname(ffmpeg) + ').');
  } else {
    protocol.warning('render.probe_unavailable', 'ffprobe não encontrado ao lado do FFmpeg; a conferência fica só com a API.');
  }

  await writeFrameHashes(input, job, environment, hashes.map((hash, frame) => ({ frame, sha256: hash })));

  const result = {
    status: 'completed',
    profile: input.profile,
    frames: durationFrames,
    partialPath: job.partialPath,
    frameHashesPath: job.frameHashesPath,
    encoder,
    captureMethod: started.method,
    elapsedMs: 0,
    environment,
  };
  if (probe) result.probe = probe;
  if (store) result.resumed = resumed;
  if (promote) {
    await promotePartial(job.partialPath, input.output.finalPath);
    // Without --promote whoever asked still has to accept the partial, and only then deletes the chunks.
    await store?.discard();
    cleanup.forgetPath(job.partialPath);
    result.finalPath = input.output.finalPath;
  }
  cleanup.forgetPath(job.partialPath);
  cleanup.forgetPath(job.frameHashesPath);
  await cleanup.run(); // removes chunks/ and .renderer/
  result.elapsedMs = Math.round(now() - startedAt);
  return result;
}

// The bytes of an overlay frame, always 8-bit RGBA.
function overlayFrame(captured, at) {
  const color = pngColor(captured);
  if (color?.bitDepth === 8 && color.colorType === 6) return captured;
  let reason = color ? 'PNG tipo ' + color.colorType + ', ' + color.bitDepth + ' bits' : 'PNG ilegível';
  if (color?.bitDepth === 8 && color.colorType === 2) {
    try {
      return opaqueToRgba(captured);
    } catch (error) {
      reason = error.message;
    }
  }
  throw new RenderError('render.overlay_not_rgba', 'O quadro ' + at.frame + ' não virou RGBA de 8 bits (' + reason + ').', { ...at, detail: color });
}

// Overlay profile (render-input v3, F5): the frames [overlay.startFrame,
// overlay.endFrame) of a transparent page, captured as 8-bit RGBA PNG by the
// static range plan, written as chunks/frames/<index in range>.png and packed
// into partialPath (a MOV) by stream copy. No encoder and no audio. A capture with
// every pixel opaque comes from Chromium as RGB and gets its alpha channel back.
// The hashes in frame-hashes.json are of the PNG bytes in the MOV, keyed by
// animation frame.
async function renderOverlay(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, promote, rendererVersion, startedAt, now }) {
  const ffmpeg = input.ffmpeg.executablePath;
  const settings = captureSettings(input);
  const { startFrame, endFrame } = input.overlay;
  const total = endFrame - startFrame;
  const plan = input.plan;
  const version = await ffmpegVersion(ffmpeg, cleanup);
  const started = await startBrowsers(input, job, plan.workers, { cleanup, protocol, ctx, forceFallback });
  const environment = { ...environmentOf(input, { args: started.args, gpuRenderer: started.gpuRenderer, ffmpeg: version, rendererVersion }), background: 'transparent' };
  protocol.started({ profile: input.profile, captureMethod: started.method, encoder: null, environment });

  protocol.phase('capture');
  const framesDir = path.join(job.chunksDir, 'frames');
  await mkdir(framesDir, { recursive: true });
  const progress = new ProgressCounter(protocol, total);
  progress.flush();
  const hashes = new Array(total).fill(null);
  const activity = started.browsers.map(() => now());
  const stopWatchdog = startWatchdog(activity, abortWith);

  const runWorker = async worker => {
    for (const [position, chunk] of chunksForWorker(plan, worker).entries()) {
      if (ctx.aborted) return;
      const browser = await browserForChunk(input, job, started, worker, position, chunk, { cleanup, protocol, ctx, forceFallback });
      activity[worker] = now();
      if (ctx.aborted) return;
      const { page, session, state } = await openRuntimePage(input, browser, started.method, { chunk: chunk.index });
      activity[worker] = now();
      for (let frame = chunk.startFrame; frame < chunk.endFrame; frame++) {
        if (ctx.aborted) return;
        const at = { chunk: chunk.index, frame };
        await seekFrame(session, frame, { beginFrame: started.method === 'beginFrame', where: at });
        const captured = await captureFrame(session, { method: started.method, ...settings, where: at });
        assertPageHealthy(state, at);
        const bytes = overlayFrame(captured, at);
        hashes[frame - startFrame] = sha256(bytes);
        const file = path.join(framesDir, overlayFrameName(frame - startFrame));
        try {
          await writeFile(file, bytes);
        } catch (error) {
          throw new RenderError('render.io_failed', 'Não foi possível gravar ' + file + ': ' + error.code, at);
        }
        progress.add(1);
        activity[worker] = now();
      }
      await page.close().catch(() => {});
      activity[worker] = now();
    }
    activity[worker] = null;
  };

  try {
    await Promise.allSettled(started.browsers.map((_, worker) => runWorker(worker).catch(error => abortWith(error))));
  } finally {
    stopWatchdog();
  }
  if (ctx.aborted) throw ctx.aborted;
  progress.flush();
  for (const browser of started.browsers) cleanup.forgetBrowser(browser);
  await Promise.all(started.browsers.map(browser => browser.close().catch(() => browser.process()?.kill('SIGKILL'))));
  const missing = hashes.findIndex(hash => hash === null);
  if (missing !== -1) throw new RenderError('render.capture_failed', 'O quadro ' + (startFrame + missing) + ' não foi capturado.', { frame: startFrame + missing });

  protocol.phase('pack');
  const pack = await runProcess(ffmpeg, packOverlayArgs({ framesDir, output: job.partialPath }), { cleanup, timeoutMs: 300_000 });
  if (ctx.aborted) throw ctx.aborted;
  if (pack.code !== 0) throw new RenderError('render.concat_failed', 'FFmpeg falhou ao montar o MOV do overlay (código ' + pack.code + ').', { detail: { stderr: untrustedTail(pack.stderr) } });

  let probe = null;
  const ffprobe = ffprobeFor(ffmpeg);
  if (ffprobe) {
    const result = await runProcess(ffprobe, probeArgs(job.partialPath), { cleanup, timeoutMs: 60_000 });
    if (result.code !== 0) throw new RenderError('render.concat_failed', 'ffprobe não leu o MOV do overlay.', { detail: { stderr: untrustedTail(result.stderr) } });
    try {
      probe = parseProbe(result.stdout);
    } catch {
      throw new RenderError('render.concat_failed', 'ffprobe devolveu JSON ilegível para o MOV do overlay.');
    }
    const problems = overlayProbeMismatches(probe, { width: settings.width, height: settings.height, frames: total });
    if (problems.length > 0) throw new RenderError('render.concat_failed', 'O MOV do overlay não passou na conferência: ' + problems.join('; ') + '.', { detail: { problems, probe } });
  } else if (promote) {
    throw new RenderError('render.ffmpeg_missing', '--promote exige ffprobe ao lado do FFmpeg (' + path.dirname(ffmpeg) + ').');
  } else {
    protocol.warning('render.probe_unavailable', 'ffprobe não encontrado ao lado do FFmpeg; a conferência fica só com a API.');
  }

  await writeFrameHashes(input, job, environment, hashes.map((hash, index) => ({ frame: startFrame + index, sha256: hash })));
  const result = {
    status: 'completed',
    profile: input.profile,
    frames: total,
    overlay: { startFrame, endFrame },
    partialPath: job.partialPath,
    frameHashesPath: job.frameHashesPath,
    encoder: null,
    captureMethod: started.method,
    elapsedMs: 0,
    environment,
  };
  if (probe) result.probe = probe;
  if (promote) {
    await promotePartial(job.partialPath, input.output.finalPath);
    result.finalPath = input.output.finalPath;
  }
  cleanup.forgetPath(job.partialPath);
  cleanup.forgetPath(job.frameHashesPath);
  await cleanup.run(); // removes chunks/ (the PNG frames) and .renderer/
  result.elapsedMs = Math.round(now() - startedAt);
  return result;
}

// Optional promotion for direct CLI use (--promote). The API never asks for it:
// it probes the partial itself and promotes it atomically (contract). Never
// overwrites an existing file; rename is atomic on the same volume.
async function promotePartial(partialPath, finalPath) {
  try {
    await stat(finalPath);
    throw new RenderError('render.io_failed', 'finalPath já existe; o renderer não sobrescreve: ' + finalPath);
  } catch (error) {
    if (error instanceof RenderError) throw error;
    if (error.code !== 'ENOENT') throw new RenderError('render.io_failed', 'Não foi possível conferir finalPath: ' + error.message);
  }
  try {
    await mkdir(path.dirname(finalPath), { recursive: true });
    await rename(partialPath, finalPath);
  } catch (error) {
    throw new RenderError('render.io_failed', 'Não foi possível mover o parcial para finalPath (' + error.code + '): ' + finalPath);
  }
}

async function renderFrames(input, job, { protocol, cleanup, ctx, abortWith, forceFallback, rendererVersion, startedAt, now }) {
  const settings = captureSettings(input);
  // One browser: a frame request is small (1-32 frames) and latency matters
  // more than throughput (API frame endpoint, agent self-checks).
  const started = await startBrowsers(input, job, 1, { cleanup, protocol, ctx, forceFallback });
  const environment = environmentOf(input, { args: started.args, gpuRenderer: started.gpuRenderer, ffmpeg: null, rendererVersion });
  protocol.started({ profile: input.profile, captureMethod: started.method, encoder: null, environment });
  protocol.phase('capture');
  await mkdir(job.framesDir, { recursive: true });
  const progress = new ProgressCounter(protocol, input.frames.length);
  progress.flush();
  const activity = [now()];
  const stopWatchdog = startWatchdog(activity, abortWith);
  const files = [];
  try {
    const { page, session, state } = await openRuntimePage(input, started.browsers[0], started.method, {});
    activity[0] = now();
    for (const frame of input.frames) {
      if (ctx.aborted) throw ctx.aborted;
      const at = { frame };
      await seekFrame(session, frame, { beginFrame: started.method === 'beginFrame', where: at });
      const bytes = await captureFrame(session, { method: started.method, ...settings, where: at });
      assertPageHealthy(state, at);
      const file = path.join(job.framesDir, 'frame-' + frame + '.png');
      try {
        await writeFile(file, bytes);
      } catch (error) {
        throw new RenderError('render.io_failed', 'Não foi possível gravar ' + file + ': ' + error.code, at);
      }
      files.push({ frame, path: file, sha256: sha256(bytes) });
      progress.add(1);
      activity[0] = now();
    }
    await page.close().catch(() => {});
  } catch (error) {
    abortWith(error);
  } finally {
    stopWatchdog();
  }
  if (ctx.aborted) throw ctx.aborted;
  await writeFrameHashes(input, job, environment, files.map(file => ({ frame: file.frame, sha256: file.sha256 })));
  cleanup.forgetPath(job.framesDir);
  cleanup.forgetPath(job.frameHashesPath);
  await cleanup.run();
  return {
    status: 'completed',
    profile: 'frame',
    frames: files.length,
    framesDir: job.framesDir,
    frameHashesPath: job.frameHashesPath,
    files,
    encoder: null,
    captureMethod: started.method,
    elapsedMs: Math.round(now() - startedAt),
    environment,
  };
}
