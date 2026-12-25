// Filesystem checks that run after structural validation and before anything
// is launched (docs/index.html#animacao-render-input, exit codes 2 and 3).
//
// Order matters for the exit code: input problems (2) are reported before
// environment problems (3), so an agent fixes its own file first.
import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { readdir, realpath, stat } from 'node:fs/promises';
import path from 'node:path';
import { RenderError } from './errors.mjs';
import { isInside, isInsideAny, isStrictAbsolute } from './paths.mjs';

// Pinned browser build (F0 decision, docs/index.html#animacao-renderer). A different
// build invalidates the capture timings, the GPU findings and the frame hashes.
export const PINNED_BROWSER_VERSION = '159.0.8154.59';

export async function sha256File(file) {
  const hash = createHash('sha256');
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest('hex');
}

async function isFile(file) {
  try {
    return (await stat(file)).isFile();
  } catch {
    return false;
  }
}

// Lexical check plus the same check on the resolved real path, so a junction
// or symlink inside an allowed root cannot point the page at another folder.
async function insideRoots(file, roots) {
  if (!isInsideAny(file, roots)) return false;
  let real;
  try {
    real = await realpath(file);
  } catch {
    return true; // missing file: reported by the existence check
  }
  const realRoots = await Promise.all(roots.map(root => realpath(root).catch(() => root)));
  return isInsideAny(real, realRoots);
}

async function requireInside(file, roots, at, label) {
  if (!(await insideRoots(file, roots))) {
    throw new RenderError('render.path_outside_roots', at + ': ' + label + ' fora de allowedRoots: ' + file + '. Acrescente a pasta em allowedRoots ou use um arquivo de uma pasta autorizada.', { detail: { path: at, file } });
  }
}

async function requireHash(file, expected, code, at, label) {
  if (!(await isFile(file))) {
    throw new RenderError(code, at + ': ' + label + ' não encontrado: ' + file, { detail: { path: at, file, reason: 'missing' } });
  }
  const actual = await sha256File(file);
  if (actual !== expected) {
    throw new RenderError(code, at + ': ' + label + ' com SHA-256 diferente do informado (' + actual + ' ≠ ' + expected + '): ' + file, { detail: { path: at, file, reason: 'sha256', expected, actual } });
  }
}

// Input checks (exit 2). Returns nothing; throws the first RenderError.
export async function checkInputFiles(input) {
  let entries;
  try {
    const info = await stat(input.workDir);
    if (!info.isDirectory()) throw new Error('não é pasta');
    entries = await readdir(input.workDir);
  } catch {
    throw new RenderError('render.input_invalid', '$.workDir: pasta inexistente: ' + input.workDir + '. A API cria workDir vazio antes de chamar o renderer.', { detail: { issues: [{ path: '$.workDir', message: 'pasta inexistente' }] } });
  }
  if (entries.length > 0) {
    throw new RenderError('render.workdir_not_empty', '$.workDir precisa estar vazio; contém ' + entries.length + ' item(ns), por exemplo ' + entries.slice(0, 3).join(', ') + '. Use uma pasta nova por pedido.', { detail: { path: '$.workDir', entries: entries.slice(0, 20) } });
  }
  const roots = input.allowedRoots;
  await requireInside(input.runtime.entry, roots, '$.runtime.entry', 'entrada do runtime');
  if (!(await isFile(input.runtime.entry))) {
    throw new RenderError('render.input_invalid', '$.runtime.entry não existe: ' + input.runtime.entry + '. Rode o build do pacote animation/ antes do render.', { detail: { issues: [{ path: '$.runtime.entry', message: 'arquivo inexistente' }] } });
  }
  for (const [index, font] of input.fonts.entries()) {
    const at = '$.fonts[' + index + '].path';
    await requireInside(font.path, roots, at, 'fonte ' + font.token);
    await requireHash(font.path, font.sha256, 'render.font_missing', at, 'fonte ' + font.token);
  }
  for (const [index, asset] of input.assets.entries()) {
    const at = '$.assets[' + index + '].path';
    await requireInside(asset.path, roots, at, 'asset ' + asset.assetId);
    await requireHash(asset.path, asset.sha256, 'render.asset_missing', at, 'asset ' + asset.assetId);
  }
  // v1: the narration WAV; v2: the final mix the API built (audioTrack in ffmpeg.mjs picks the one present).
  const narration = input.audio?.narration;
  if (narration) {
    await requireInside(narration.path, roots, '$.audio.narration.path', 'narração');
    await requireHash(narration.path, narration.sha256, 'render.asset_missing', '$.audio.narration.path', 'narração');
  }
  const mix = input.audio?.mix;
  if (mix) {
    await requireInside(mix.path, roots, '$.audio.mix.path', 'mix de áudio');
    await requireHash(mix.path, mix.sha256, 'render.asset_missing', '$.audio.mix.path', 'mix de áudio');
  }
}

// --resume-dir (exit 2): the only folder outside workDir the renderer writes. The page must not be able to read it, and
// workDir, deleted at the end, must not take it along.
export async function checkResumeDir(input, dir) {
  const refuse = message => {
    throw new RenderError('render.input_invalid', '--resume-dir: ' + message, { detail: { issues: [{ path: '--resume-dir', message }] } });
  };
  if (input.profile !== 'draft' && input.profile !== 'delivery') refuse('só existe nos perfis draft e delivery');
  if (!isStrictAbsolute(dir)) refuse('precisa ser um caminho absoluto');
  if (!(await stat(dir).catch(() => null))?.isDirectory()) refuse('pasta inexistente: ' + dir);
  if ([input.workDir, ...input.allowedRoots].some(other => isInside(dir, other) || isInside(other, dir))) refuse('não pode estar dentro de workDir nem de allowedRoots, nem conter uma delas: ' + dir);
}

// The bundle script the entry page loads. runtime.bundleSha256 is the SHA-256
// of this file (the value of files["runtime.js"] in build-info.json), and the
// frame hashes and PNG caches are keyed by it.
export const RUNTIME_SCRIPT = 'runtime.js';

// Checked before any browser starts: a rebuilt or hand-edited bundle would
// render frames that no longer match the bundleSha256 recorded in the
// environment and in frame-hashes.json.
async function checkBundle(input) {
  const script = path.join(path.dirname(input.runtime.entry), RUNTIME_SCRIPT);
  const expected = input.runtime.bundleSha256;
  if (!(await isFile(script))) {
    throw new RenderError('render.bundle_mismatch', RUNTIME_SCRIPT + ' não encontrado ao lado de runtime.entry: ' + script + '. Rode npm run build em animation/.', { detail: { path: '$.runtime.bundleSha256', file: script, reason: 'missing' } });
  }
  const actual = await sha256File(script);
  if (actual !== expected) {
    throw new RenderError('render.bundle_mismatch', 'SHA-256 de ' + RUNTIME_SCRIPT + ' diferente de runtime.bundleSha256 (' + actual + ' ≠ ' + expected + '). O bundle mudou depois que a entrada foi gerada: rode npm run build em animation/ e peça o render de novo.', { detail: { path: '$.runtime.bundleSha256', file: script, reason: 'sha256', expected, actual } });
  }
}

// Environment checks (exit 3).
export async function checkEnvironment(input) {
  await checkBundle(input);
  const exe = input.browser.executablePath;
  if (!(await isFile(exe))) {
    throw new RenderError('render.browser_missing', 'chrome-headless-shell não encontrado em ' + exe + '. Rode scripts/setup-animation.ps1.', { detail: { path: '$.browser.executablePath', file: exe } });
  }
  if (input.browser.version !== PINNED_BROWSER_VERSION) {
    throw new RenderError('render.browser_mismatch', 'Este renderer está fixado no chrome-headless-shell ' + PINNED_BROWSER_VERSION + '; a entrada pede ' + input.browser.version + '.', { detail: { path: '$.browser.version', expected: PINNED_BROWSER_VERSION, actual: input.browser.version } });
  }
  const actual = await sha256File(exe);
  if (actual !== input.browser.sha256) {
    throw new RenderError('render.browser_mismatch', 'SHA-256 do chrome-headless-shell diferente do informado (' + actual + '). Rode scripts/setup-animation.ps1 para reinstalar a versão fixada.', { detail: { path: '$.browser.sha256', expected: input.browser.sha256, actual } });
  }
  // frame and lint encode nothing: FFmpeg is only needed by the video profiles.
  if (input.profile !== 'frame' && input.profile !== 'lint' && !(await isFile(input.ffmpeg.executablePath))) {
    throw new RenderError('render.ffmpeg_missing', 'FFmpeg não encontrado em ' + input.ffmpeg.executablePath + '.', { detail: { path: '$.ffmpeg.executablePath' } });
  }
}
