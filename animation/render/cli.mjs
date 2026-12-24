#!/usr/bin/env node
// ClipForge animation renderer (clipforge.animation-render-input; profiles draft, delivery, frame, lint and overlay).
//
//   node animation/render/cli.mjs --input <render-input.json> [options]
//   node animation/render/cli.mjs <render-input.json>            (API form)
//
// Options:
//   --dry-run         validate the input and the files it names, print the plan
//                     as a `result` event, launch nothing (exit 0/2/3)
//   --watch-stdin     cancel when stdin closes (for parents that hold a pipe)
//   --promote         after the self-probe, move partialPath to finalPath
//                     (direct use only; the API promotes by itself)
//   --force-fallback  capture with capture.fallback instead of beginFrame
//                     (diagnostics; recorded in the result)
//   --resume-dir <d>  keep the finished chunks of a video in the existing folder
//                     <d>, outside workDir and on its volume, and start from the
//                     ones an interrupted render of the same input left there
//
// Stdout follows the protocol in lib/protocol.mjs; stderr is free-form
// diagnostics. Exit codes: 0 ok, 1 render failed, 2 invalid input,
// 3 environment (docs/index.html#animacao-render-input).
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { EXIT_OK, RenderError, toRenderError } from './lib/errors.mjs';
import { Cleanup, installCancellation } from './lib/lifecycle.mjs';
import { chunksForWorker } from './lib/plan.mjs';
import { checkEnvironment, checkInputFiles, checkResumeDir } from './lib/preflight.mjs';
import { Protocol } from './lib/protocol.mjs';
import { render } from './lib/render.mjs';
import { chromiumArgs } from './lib/flags.mjs';
import { validateRenderInput } from './lib/validate.mjs';

const ROOT = path.dirname(fileURLToPath(import.meta.url));

export function parseArgs(argv) {
  const options = { input: null, dryRun: false, watchStdin: false, promote: false, forceFallback: false };
  for (let index = 0; index < argv.length; index++) {
    const arg = argv[index];
    if (arg === '--input') options.input = argv[++index] ?? null;
    else if (arg.startsWith('--input=')) options.input = arg.slice('--input='.length);
    else if (arg === '--dry-run') options.dryRun = true;
    else if (arg === '--watch-stdin') options.watchStdin = true;
    else if (arg === '--promote') options.promote = true;
    else if (arg === '--force-fallback') options.forceFallback = true;
    else if (arg === '--resume-dir') options.resumeDir = argv[++index] ?? '';
    else if (!arg.startsWith('--') && options.input === null) options.input = arg;
    else throw new RenderError('render.input_invalid', 'Argumento desconhecido: ' + arg + '. Uso: node cli.mjs --input <render-input.json> [--dry-run] [--watch-stdin] [--promote] [--force-fallback] [--resume-dir <pasta>]');
  }
  if (!options.input) throw new RenderError('render.input_invalid', 'Informe o arquivo de entrada: node cli.mjs --input <render-input.json>');
  return options;
}

export async function loadInput(file) {
  let text;
  try {
    text = await readFile(file, 'utf8');
  } catch (error) {
    throw new RenderError('render.input_invalid', 'Não foi possível ler a entrada ' + file + ' (' + error.code + ').');
  }
  let input;
  try {
    input = JSON.parse(text.replace(/^﻿/, ''));
  } catch (error) {
    throw new RenderError('render.input_invalid', 'A entrada não é JSON válido: ' + error.message, { detail: { issues: [{ path: '$', message: error.message }] } });
  }
  const { valid, issues } = validateRenderInput(input);
  if (!valid) {
    const head = issues.slice(0, 5).map(issue => issue.path + ': ' + issue.message).join(' | ');
    throw new RenderError('render.input_invalid', 'render-input inválido (' + issues.length + ' problema(s)): ' + head, { detail: { issues } });
  }
  return input;
}

async function rendererVersion() {
  return JSON.parse(await readFile(path.join(ROOT, 'package.json'), 'utf8')).version;
}

function dryRunResult(input, version) {
  const gpu = input.browser.gpu;
  const result = {
    status: 'dry-run',
    profile: input.profile,
    frames: input.profile === 'frame' ? input.frames.length : input.profile === 'lint' ? input.frames.length + input.composition.durationFrames
      : input.profile === 'overlay' ? input.overlay.endFrame - input.overlay.startFrame : input.composition.durationFrames,
    renderer: version,
    flags: chromiumArgs({ gpuMode: gpu.mode, adapterLuid: gpu.adapterLuid, beginFrame: input.capture.method === 'beginFrame', deviceScaleFactor: input.capture.deviceScaleFactor }),
    encoderPreference: input.encoder?.preference ?? null,
    audio: input.audio !== null,
  };
  if (input.profile === 'frame') result.requestedFrames = input.frames;
  else if (input.profile === 'lint') result.lint = { layoutFrames: input.frames, motionFrames: input.composition.durationFrames, motionDeviceScaleFactor: 0.25 };
  else {
    if (input.profile === 'overlay') result.overlay = input.overlay;
    result.workers = Array.from({ length: input.plan.workers }, (_, worker) => ({ worker, chunks: chunksForWorker(input.plan, worker) }));
  }
  return result;
}

export async function main(argv, { stdout = process.stdout, proc = process } = {}) {
  const protocol = new Protocol(line => stdout.write(line + '\n'));
  const cleanup = new Cleanup();
  const controller = new AbortController();
  let removeCancellation = () => {};
  let started = false;
  try {
    const options = parseArgs(argv);
    removeCancellation = installCancellation({ proc, watchStdin: options.watchStdin, onCancel: reason => controller.abort(reason) });
    const input = await loadInput(options.input);
    await checkInputFiles(input);
    if (options.resumeDir !== undefined) await checkResumeDir(input, options.resumeDir);
    await checkEnvironment(input);
    const version = await rendererVersion();
    if (options.dryRun) {
      protocol.result(dryRunResult(input, version));
      return EXIT_OK;
    }
    if (controller.signal.aborted) throw new RenderError('render.cancelled', 'Render cancelado antes de começar.');
    started = true;
    const result = await render(input, { protocol, cleanup, signal: controller.signal, forceFallback: options.forceFallback, promote: options.promote, resumeDir: options.resumeDir, rendererVersion: version });
    protocol.result(result);
    return EXIT_OK;
  } catch (caught) {
    const error = toRenderError(caught);
    // Partial files go before the final event: when the API sees `error`, the
    // work directory is already back to what the renderer found.
    if (started) await cleanup.run();
    protocol.error(error);
    return error.exitCode;
  } finally {
    removeCancellation();
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  // A late rejection from a CDP session that was closed during cleanup must
  // not crash the process before the final event; it is only diagnostics.
  process.on('unhandledRejection', reason => process.stderr.write('unhandledRejection: ' + (reason?.stack ?? reason) + '\n'));
  const code = await main(process.argv.slice(2));
  // puppeteer can leave handles behind after close; exit explicitly once
  // stdout has drained so the last JSON line is never cut.
  process.stdout.write('', () => process.exit(code));
}
