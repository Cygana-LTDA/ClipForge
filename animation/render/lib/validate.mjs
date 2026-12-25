// Structural validation of clipforge.animation-render-input v2, and v1 for
// compatibility (docs/index.html#animacao-render-input). Pure: no filesystem
// access; the existence, hash and emptiness checks live in preflight.mjs.
//
// v1 and v2 differ only in `audio`: v1 = { narration } (the narration WAV,
// muxed as is), v2 = { mix } (the final mix the API built: narration, music and
// Sonify at the loudness target). v3 adds the `overlay` profile and its
// `overlay: { startFrame, endFrame }` range (F5 overlay mode: RGBA PNG captures
// of a transparent page, packed in a MOV, no audio, no encoder). The API writes
// v3 only for overlay renders and v2 for everything else; v1 inputs still render.
//
// Rules: closed objects (an unknown property is an error), `null` never means
// "absent", nothing is repaired or defaulted. Every issue carries a JSON path
// ($.capture.quality) and a message that tells an agent what to write instead.
import path from 'node:path';
import { captureSize, nearestFormat } from './format.mjs';
import { isFilesystemRoot, isInside, isStrictAbsolute, samePath } from './paths.mjs';
import { videoPlanIssues } from './plan.mjs';

export const CONTRACT = 'clipforge.animation-render-input';
export const VERSION = 2;
export const OVERLAY_VERSION = 3;
export const VERSIONS = Object.freeze([1, 2, 3]);
export const PROFILES = Object.freeze(['draft', 'delivery', 'frame', 'lint', 'overlay']);
export const MAX_REQUESTED_FRAMES = 32;
// Profiles without video: no job, no plan, no encoder, no audio (frame PNGs and the layout lint).
const STILL_PROFILES = Object.freeze(['frame', 'lint']);
// 120 scenes x 5400 frames, the most a v1 document could say; over the 36 000 frames of the horizontal too.
export const MAX_DURATION_FRAMES = 120 * 5400;

// Per-profile capture values fixed by the contract (F0 decisions: JPEG q92 for
// opaque video, PNG for single frames, 2/3 scale for the 720x1280 draft).
// The size of the output is the frame of the composition at this scale (format.mjs).
export const PROFILE_CAPTURE = Object.freeze({
  draft: { format: 'jpeg', quality: 92, deviceScaleFactor: 0.6666667 },
  delivery: { format: 'jpeg', quality: 92, deviceScaleFactor: 1 },
  frame: { format: 'png', quality: null, deviceScaleFactor: 1 },
  // Layout pass of the lint; the motion pass runs at a fixed 0.25 scale (lib/lint.mjs).
  lint: { format: 'png', quality: null, deviceScaleFactor: 1 },
  // Alpha needs PNG (F0: PNG only with alpha); the page background is transparent.
  overlay: { format: 'png', quality: null, deviceScaleFactor: 1 },
});

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SHA256 = /^[0-9a-f]{64}$/;
const TOKEN = /^[a-zA-Z][a-zA-Z0-9]*(\.[a-zA-Z0-9-]+)*$/;
const LUID = /^-?\d{1,10},\d{1,10}$/;
const BROWSER_VERSION = /^\d+\.\d+\.\d+\.\d+$/;
const ENCODER_PREFERENCES = [['h264_amf', 'libx264'], ['libx264']];

class Issues {
  constructor() { this.list = []; }
  add(at, message) { this.list.push({ path: at, message }); }
}

const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const describe = value => value === undefined ? 'ausente' : JSON.stringify(value)?.slice(0, 120) ?? String(value);

function closed(issues, value, at, required, optional = []) {
  if (!isObject(value)) {
    issues.add(at, 'precisa ser objeto; recebido ' + describe(value));
    return false;
  }
  for (const key of Object.keys(value)) {
    if (!required.includes(key) && !optional.includes(key)) issues.add(at + '.' + key, 'propriedade desconhecida (o objeto é fechado)');
  }
  for (const key of required) {
    if (!(key in value)) issues.add(at + '.' + key, 'obrigatório');
  }
  return true;
}

function exact(issues, value, at, expected, hint = '') {
  if (value !== expected) issues.add(at, 'esperado ' + JSON.stringify(expected) + hint + '; recebido ' + describe(value));
}

function uuid(issues, value, at) {
  if (typeof value !== 'string' || !UUID.test(value)) issues.add(at, 'precisa ser UUID; recebido ' + describe(value));
}

function sha(issues, value, at) {
  if (typeof value !== 'string' || !SHA256.test(value)) issues.add(at, 'precisa ser SHA-256 em hexadecimal minúsculo (64 caracteres); recebido ' + describe(value));
}

function absolute(issues, value, at, extension) {
  if (!isStrictAbsolute(value)) {
    issues.add(at, 'precisa ser caminho absoluto com letra de unidade ou compartilhamento UNC; recebido ' + describe(value));
    return false;
  }
  if (extension && !value.toLowerCase().endsWith(extension)) {
    issues.add(at, 'precisa terminar em ' + extension + '; recebido ' + describe(value));
    return false;
  }
  return true;
}

function nonEmptyString(issues, value, at) {
  if (typeof value !== 'string' || value.trim().length === 0) issues.add(at, 'precisa ser texto não vazio; recebido ' + describe(value));
}

// Returns { valid, issues }. `issues` is [] when valid.
export function validateRenderInput(input) {
  const issues = new Issues();
  if (!closed(issues, input, '$', ['contract', 'version', 'jobId', 'projectId', 'revisionId', 'profile', 'composition', 'runtime', 'browser',
    'ffmpeg', 'fonts', 'assets', 'allowedRoots', 'workDir', 'capture', 'plan', 'encoder', 'audio', 'output'], ['frames', 'overlay'])) {
    return result(issues);
  }
  // A different contract or version ends validation with a single issue: the
  // rest of the object follows rules this renderer does not know.
  if (input.contract !== CONTRACT || !VERSIONS.includes(input.version)) {
    return result({ list: [{ path: input.contract !== CONTRACT ? '$.contract' : '$.version', message: 'este renderer lê só ' + CONTRACT + ' v' + VERSIONS.join(' e v') + '; recebido ' + describe(input.contract) + ' v' + describe(input.version) }] });
  }

  const profile = input.profile;
  if (!PROFILES.includes(profile)) {
    issues.add('$.profile', 'precisa ser um de ' + PROFILES.join(', ') + '; recebido ' + describe(profile));
    return result(issues);
  }
  const isFrame = STILL_PROFILES.includes(profile);
  const isOverlay = profile === 'overlay';
  if (isOverlay && input.version < OVERLAY_VERSION) {
    issues.add('$.version', 'o perfil overlay existe só a partir da v' + OVERLAY_VERSION + '; recebido v' + describe(input.version));
  }

  if (isFrame) exact(issues, input.jobId, '$.jobId', null, ' no perfil ' + profile);
  else uuid(issues, input.jobId, '$.jobId');
  uuid(issues, input.projectId, '$.projectId');
  uuid(issues, input.revisionId, '$.revisionId');

  const durationFrames = composition(issues, input.composition, input.revisionId);
  runtime(issues, input.runtime);
  browser(issues, input.browser);
  if (closed(issues, input.ffmpeg, '$.ffmpeg', ['executablePath'])) absolute(issues, input.ffmpeg.executablePath, '$.ffmpeg.executablePath');
  fonts(issues, input.fonts);
  assets(issues, input.assets);
  const rootsValid = roots(issues, input.allowedRoots);
  const workDirValid = absolute(issues, input.workDir, '$.workDir');
  capture(issues, input.capture, profile, nearestFormat(input.composition));
  const range = overlay(issues, input, durationFrames);
  plan(issues, input, durationFrames, range);
  frames(issues, input, durationFrames);
  encoder(issues, input.encoder, isFrame || isOverlay, profile);
  audio(issues, input.audio, isFrame || isOverlay, input.version, durationFrames, profile);
  output(issues, input.output, isFrame, workDirValid ? input.workDir : null, profile);
  if (rootsValid && workDirValid && input.allowedRoots.some(root => isInside(root, input.workDir) || isInside(input.workDir, root))) {
    // The page may read allowed roots; letting it read the folder where
    // captures and chunks are written would let a render read its own output.
    issues.add('$.workDir', 'não pode estar dentro de allowedRoots nem conter uma delas');
  }
  return result(issues);
}

function result(issues) {
  return { valid: issues.list.length === 0, issues: issues.list };
}

// The composition is owned by clipforge.animation-document and was validated by
// the Core; the renderer checks only what it relies on (size, fps, duration and
// identity), and passes the object to the runtime untouched.
function composition(issues, value, revisionId) {
  if (!isObject(value)) {
    issues.add('$.composition', 'precisa ser a composição resolvida (objeto); recebido ' + describe(value));
    return null;
  }
  exact(issues, value.contract, '$.composition.contract', 'clipforge.animation-document');
  // Document v2 only adds audio, which the API mixes before the render; the page draws v1 and v2 the same way.
  if (value.version !== 1 && value.version !== 2) issues.add('$.composition.version', 'esperado 1 ou 2; recebido ' + describe(value.version));
  if (typeof value.revisionId !== 'string' || typeof revisionId !== 'string' || value.revisionId.toLowerCase() !== revisionId.toLowerCase()) {
    issues.add('$.composition.revisionId', 'precisa ser igual a $.revisionId (' + describe(revisionId) + '); recebido ' + describe(value.revisionId));
  }
  sha(issues, value.documentSha256, '$.composition.documentSha256');
  sha(issues, value.manifestSha256, '$.composition.manifestSha256');
  const format = nearestFormat(value);
  exact(issues, value.width, '$.composition.width', format.width, ' (o rascunho é escala do render, não do documento)');
  exact(issues, value.height, '$.composition.height', format.height);
  exact(issues, value.fps, '$.composition.fps', 30);
  if (!Array.isArray(value.scenes) || value.scenes.length === 0) issues.add('$.composition.scenes', 'precisa ser lista não vazia');
  const duration = value.durationFrames;
  if (!Number.isInteger(duration) || duration < 1 || duration > MAX_DURATION_FRAMES) {
    issues.add('$.composition.durationFrames', 'precisa ser inteiro de 1 a ' + MAX_DURATION_FRAMES + '; recebido ' + describe(duration));
    return null;
  }
  return duration;
}

function runtime(issues, value) {
  if (!closed(issues, value, '$.runtime', ['contractVersion', 'entry', 'bundleSha256'])) return;
  exact(issues, value.contractVersion, '$.runtime.contractVersion', 1, ' (contrato window.__clipforge v1)');
  absolute(issues, value.entry, '$.runtime.entry', '.html');
  sha(issues, value.bundleSha256, '$.runtime.bundleSha256');
}

function browser(issues, value) {
  if (!closed(issues, value, '$.browser', ['executablePath', 'version', 'sha256', 'gpu'])) return;
  absolute(issues, value.executablePath, '$.browser.executablePath');
  if (typeof value.version !== 'string' || !BROWSER_VERSION.test(value.version)) issues.add('$.browser.version', 'precisa ser versão do Chromium como "159.0.8154.59"; recebido ' + describe(value.version));
  sha(issues, value.sha256, '$.browser.sha256');
  const gpu = value.gpu;
  if (!closed(issues, gpu, '$.browser.gpu', ['mode', 'adapterLuid', 'expectedAdapter'])) return;
  if (gpu.mode !== 'gpu' && gpu.mode !== 'software') {
    issues.add('$.browser.gpu.mode', 'precisa ser "gpu" ou "software"; recebido ' + describe(gpu.mode));
    return;
  }
  if (gpu.mode === 'software') {
    // Software rendering ignores both; requiring null keeps a stale LUID from
    // looking meaningful in the stored input.
    exact(issues, gpu.adapterLuid, '$.browser.gpu.adapterLuid', null, ' no modo software');
    exact(issues, gpu.expectedAdapter, '$.browser.gpu.expectedAdapter', null, ' no modo software');
    return;
  }
  if (gpu.adapterLuid !== null) {
    if (typeof gpu.adapterLuid !== 'string' || !LUID.test(gpu.adapterLuid)) {
      // Chromium silently disables the GPU for a hex LUID (F0, render-results.md item 1).
      issues.add('$.browser.gpu.adapterLuid', 'precisa ser "HighPart,LowPart" em DECIMAL lido do DXGI (ex.: "0,85225"); hexadecimal desliga a GPU do Chromium sem aviso; recebido ' + describe(gpu.adapterLuid));
    }
  }
  if (gpu.expectedAdapter !== null) nonEmptyString(issues, gpu.expectedAdapter, '$.browser.gpu.expectedAdapter');
}

function fonts(issues, value) {
  if (!Array.isArray(value)) {
    issues.add('$.fonts', 'precisa ser lista; recebido ' + describe(value));
    return;
  }
  const tokens = new Set();
  value.forEach((font, index) => {
    const at = '$.fonts[' + index + ']';
    if (!closed(issues, font, at, ['token', 'family', 'path', 'sha256', 'weight', 'style'])) return;
    if (typeof font.token !== 'string' || !TOKEN.test(font.token) || font.token.length > 64) issues.add(at + '.token', 'precisa seguir ^[a-zA-Z][a-zA-Z0-9]*(\\.[a-zA-Z0-9-]+)*$ com até 64 caracteres; recebido ' + describe(font.token));
    else if (tokens.has(font.token)) issues.add(at + '.token', 'token repetido: ' + font.token);
    else tokens.add(font.token);
    nonEmptyString(issues, font.family, at + '.family');
    absolute(issues, font.path, at + '.path');
    sha(issues, font.sha256, at + '.sha256');
    if (closed(issues, font.weight, at + '.weight', ['min', 'max'])) {
      const { min, max } = font.weight;
      if (!Number.isInteger(min) || min < 100 || min > 900) issues.add(at + '.weight.min', 'precisa ser inteiro de 100 a 900; recebido ' + describe(min));
      if (!Number.isInteger(max) || max < 100 || max > 900) issues.add(at + '.weight.max', 'precisa ser inteiro de 100 a 900; recebido ' + describe(max));
      if (Number.isInteger(min) && Number.isInteger(max) && min > max) issues.add(at + '.weight', 'min maior que max');
    }
    if (font.style !== 'normal' && font.style !== 'italic') issues.add(at + '.style', 'precisa ser "normal" ou "italic"; recebido ' + describe(font.style));
  });
}

function assets(issues, value) {
  if (!Array.isArray(value)) {
    issues.add('$.assets', 'precisa ser lista; recebido ' + describe(value));
    return;
  }
  const ids = new Set();
  value.forEach((asset, index) => {
    const at = '$.assets[' + index + ']';
    if (!closed(issues, asset, at, ['assetId', 'kind', 'path', 'sha256'])) return;
    uuid(issues, asset.assetId, at + '.assetId');
    if (typeof asset.assetId === 'string') {
      const key = asset.assetId.toLowerCase();
      if (ids.has(key)) issues.add(at + '.assetId', 'assetId repetido');
      ids.add(key);
    }
    if (!['image', 'video', 'audio', 'lottie'].includes(asset.kind)) issues.add(at + '.kind', 'precisa ser "image", "video", "audio" ou "lottie"; recebido ' + describe(asset.kind));
    absolute(issues, asset.path, at + '.path');
    sha(issues, asset.sha256, at + '.sha256');
  });
}

function roots(issues, value) {
  if (!Array.isArray(value) || value.length === 0) {
    issues.add('$.allowedRoots', 'precisa ser lista não vazia de pastas absolutas');
    return false;
  }
  let valid = true;
  value.forEach((root, index) => {
    const at = '$.allowedRoots[' + index + ']';
    if (!absolute(issues, root, at)) valid = false;
    else if (isFilesystemRoot(root)) {
      issues.add(at, 'não pode ser a raiz de uma unidade; autorize só as pastas usadas');
      valid = false;
    }
  });
  return valid;
}

function capture(issues, value, profile, format) {
  if (!closed(issues, value, '$.capture', ['method', 'fallback', 'format', 'quality', 'deviceScaleFactor', 'outputWidth', 'outputHeight'])) return;
  exact(issues, value.method, '$.capture.method', 'beginFrame', ' (decisão da F0)');
  if (value.fallback !== null && value.fallback !== 'captureScreenshot') issues.add('$.capture.fallback', 'precisa ser "captureScreenshot" ou null; recebido ' + describe(value.fallback));
  const { deviceScaleFactor } = PROFILE_CAPTURE[profile];
  const want = { ...PROFILE_CAPTURE[profile], ...captureSize(format, deviceScaleFactor) };
  for (const key of Object.keys(want)) exact(issues, value[key], '$.capture.' + key, want[key], ' no perfil ' + profile);
}

// `overlay` exists only in the overlay profile: the animation frames
// [startFrame, endFrame) the render captures. Returns the range or null.
function overlay(issues, input, durationFrames) {
  if (input.profile !== 'overlay') {
    if ('overlay' in input) issues.add('$.overlay', 'só existe no perfil overlay');
    return null;
  }
  const value = input.overlay;
  if (!closed(issues, value, '$.overlay', ['startFrame', 'endFrame'])) return null;
  const { startFrame, endFrame } = value;
  let valid = true;
  if (!Number.isInteger(startFrame) || startFrame < 0) {
    issues.add('$.overlay.startFrame', 'precisa ser inteiro ≥ 0; recebido ' + describe(startFrame));
    valid = false;
  }
  if (!Number.isInteger(endFrame) || (Number.isInteger(startFrame) && endFrame <= startFrame) || (durationFrames !== null && endFrame > durationFrames)) {
    issues.add('$.overlay.endFrame', 'precisa ser inteiro maior que startFrame e no máximo durationFrames (' + durationFrames + '); recebido ' + describe(endFrame));
    valid = false;
  }
  return valid ? { startFrame, endFrame } : null;
}

function plan(issues, input, durationFrames, range = null) {
  const value = input.plan;
  if (!closed(issues, value, '$.plan', ['workers', 'chunkFrames', 'chunks'], ['cuts'])) return;
  if (STILL_PROFILES.includes(input.profile)) {
    exact(issues, value.workers, '$.plan.workers', 1, ' no perfil ' + input.profile);
    exact(issues, value.chunkFrames, '$.plan.chunkFrames', null, ' no perfil ' + input.profile);
    if ('cuts' in value) issues.add('$.plan.cuts', 'não existe no perfil ' + input.profile);
    if (!Array.isArray(value.chunks) || value.chunks.length !== 0) issues.add('$.plan.chunks', 'precisa ser lista vazia no perfil ' + input.profile + '; recebido ' + describe(value.chunks));
    return;
  }
  if (durationFrames === null) return; // already reported on the composition
  const scenes = input.composition.scenes;
  const starts = Array.isArray(scenes) ? scenes.map(scene => scene?.startFrame) : [];
  if (input.profile === 'overlay') {
    if (range === null) return; // already reported on $.overlay
    for (const issue of videoPlanIssues(value, range.endFrame, '$.plan', range.startFrame, starts)) issues.add(issue.path, issue.message);
    return;
  }
  for (const issue of videoPlanIssues(value, durationFrames, '$.plan', 0, starts)) issues.add(issue.path, issue.message);
}

function frames(issues, input, durationFrames) {
  if (!STILL_PROFILES.includes(input.profile)) {
    if ('frames' in input) issues.add('$.frames', 'só existe no perfil frame ou no perfil lint');
    return;
  }
  const value = input.frames;
  // lint: the layout samples the API chose; at most one per frame of the document.
  const max = input.profile === 'lint' ? (durationFrames ?? MAX_DURATION_FRAMES) : MAX_REQUESTED_FRAMES;
  if (!Array.isArray(value) || value.length < 1 || value.length > max) {
    issues.add('$.frames', 'precisa ser lista de 1 a ' + max + ' quadros no perfil ' + input.profile + '; recebido ' + describe(value));
    return;
  }
  value.forEach((frame, index) => {
    const at = '$.frames[' + index + ']';
    if (!Number.isInteger(frame) || frame < 0 || (durationFrames !== null && frame >= durationFrames)) {
      issues.add(at, 'precisa ser inteiro de 0 a durationFrames − 1 (' + (durationFrames === null ? '?' : durationFrames - 1) + '); recebido ' + describe(frame));
    } else if (index > 0 && Number.isInteger(value[index - 1]) && frame <= value[index - 1]) {
      issues.add(at, 'os quadros precisam ser crescentes e sem repetição');
    }
  });
}

function encoder(issues, value, isFrame, profile) {
  if (isFrame) {
    // overlay: the PNG captures are packed without re-encoding.
    exact(issues, value, '$.encoder', null, ' no perfil ' + profile);
    return;
  }
  if (!closed(issues, value, '$.encoder', ['preference'])) return;
  const preference = value.preference;
  if (!ENCODER_PREFERENCES.some(option => Array.isArray(preference) && option.length === preference.length && option.every((name, index) => preference[index] === name))) {
    issues.add('$.encoder.preference', 'precisa ser ["h264_amf", "libx264"] ou ["libx264"]; recebido ' + describe(preference));
  }
}

function audio(issues, value, isFrame, version, durationFrames, profile) {
  if (value === null) return;
  if (isFrame) {
    // An overlay is silent: the sequence keeps its own mix (docs/index.html#animacao-overlay).
    issues.add('$.audio', 'precisa ser null no perfil ' + profile);
    return;
  }
  const key = version === 1 ? 'narration' : 'mix';
  if (!closed(issues, value, '$.audio', [key])) return;
  const track = value[key];
  const at = '$.audio.' + key;
  if (!closed(issues, track, at, ['path', 'sha256', 'durationSeconds'])) return;
  absolute(issues, track.path, at + '.path', version === 1 ? undefined : '.wav');
  sha(issues, track.sha256, at + '.sha256');
  if (typeof track.durationSeconds !== 'number' || !Number.isFinite(track.durationSeconds) || track.durationSeconds <= 0) {
    issues.add(at + '.durationSeconds', 'precisa ser número finito maior que zero; recebido ' + describe(track.durationSeconds));
  } else if (version !== 1 && durationFrames !== null && Math.abs(track.durationSeconds - durationFrames / 30) > 1e-6) {
    // The mix is built to the exact document length; another length means the API mixed another revision.
    issues.add(at + '.durationSeconds', 'precisa ser durationFrames / 30 = ' + durationFrames / 30 + ' (o mix tem a duração exata do documento); recebido ' + describe(track.durationSeconds));
  }
}

// Write paths stay inside workDir: the API deletes workDir on cancellation, so
// nothing the renderer writes can outlive a killed process elsewhere.
function output(issues, value, isFrame, workDir, profile) {
  const keys = profile === 'lint' ? ['lintPath', 'frameHashesPath'] : isFrame ? ['framesDir', 'frameHashesPath'] : ['partialPath', 'finalPath', 'frameHashesPath'];
  if (!closed(issues, value, '$.output', keys)) return;
  const inWork = (key, extension) => {
    const at = '$.output.' + key;
    if (!absolute(issues, value[key], at, extension) || workDir === null) return;
    if (!isInside(value[key], workDir) || samePath(value[key], workDir)) issues.add(at, 'precisa ficar dentro de workDir (' + workDir + ')');
    else if (path.basename(value[key]).toLowerCase() === 'chunks' || isInside(value[key], path.join(workDir, 'chunks')) || isInside(value[key], path.join(workDir, '.renderer'))) {
      issues.add(at, 'não pode usar workDir/chunks nem workDir/.renderer, reservados aos arquivos temporários do renderer');
    }
  };
  if (profile === 'lint') {
    inWork('lintPath', '.json');
    inWork('frameHashesPath', '.json');
    if (isStrictAbsolute(value.lintPath) && isStrictAbsolute(value.frameHashesPath) && samePath(value.lintPath, value.frameHashesPath)) {
      issues.add('$.output.frameHashesPath', 'precisa ser diferente de lintPath');
    }
    return;
  }
  if (isFrame) {
    inWork('framesDir');
    inWork('frameHashesPath', '.json');
    if (typeof value.framesDir === 'string' && typeof value.frameHashesPath === 'string' && isStrictAbsolute(value.framesDir) && isInside(value.frameHashesPath, value.framesDir)) {
      issues.add('$.output.frameHashesPath', 'não pode ficar dentro de framesDir');
    }
    return;
  }
  // The overlay is a MOV of PNG frames; the other video profiles write MP4.
  const extension = profile === 'overlay' ? '.mov' : '.mp4';
  inWork('partialPath', extension);
  inWork('frameHashesPath', '.json');
  // finalPath is the API's promotion target; the renderer only writes it with
  // the explicit --promote CLI option.
  if (absolute(issues, value.finalPath, '$.output.finalPath', extension) && isStrictAbsolute(value.partialPath) && samePath(value.finalPath, value.partialPath)) {
    issues.add('$.output.finalPath', 'precisa ser diferente de partialPath');
  }
  if (isStrictAbsolute(value.partialPath) && isStrictAbsolute(value.frameHashesPath) && samePath(value.partialPath, value.frameHashesPath)) {
    issues.add('$.output.frameHashesPath', 'precisa ser diferente de partialPath');
  }
}
