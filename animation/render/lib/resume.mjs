// Finished chunks that survive an interrupted render (docs/index.html#animacao-retomada).
//
// Without --resume-dir nothing here runs. With it, a chunk leaves workDir only after FFmpeg closed it and ffprobe
// counted its frames; its receipt is written last, so a file without a receipt is a chunk that did not finish. The
// receipt says which render the chunk belongs to (chunkIdentity), which frames it has, its size and SHA-256, and the
// hashes of the captures: with them the resumed render writes the frame-hashes.json of a render that never stopped.
//
// A receipt is checked like any other input: another identity, another range, a wrong size or hash, or JSON that is
// not exactly this shape means "not finished", and the chunk is rendered again. Never repaired.
import { createHash } from 'node:crypto';
import { open, readdir, readFile, rename, rm, stat, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ffprobeFor, runProcess } from './encode.mjs';
import { RenderError } from './errors.mjs';
import { chunkEncodeArgs, parseProbe, probeArgs } from './ffmpeg.mjs';
import { chunkFileName, receiptFileName } from './plan.mjs';
import { sha256File } from './preflight.mjs';

export const RECEIPT_CONTRACT = 'clipforge.animation-chunk';
export const RECEIPT_VERSION = 1;
export const CONCAT_LIST = 'concat.txt';
/** The only names this module writes or deletes: anything else found in the folder is not ours and stays. */
const OWN_FILE = /^(?:chunk-\d{4,}\.(?:mp4|json|json\.tmp)|concat\.txt)$/;
const SHA256 = /^[0-9a-f]{64}$/;
const RENDER_DIR = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
/** Windows class of the display adapters; DriverVersion sits in each of its numbered keys. */
const DISPLAY_CLASS = 'HKLM\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}';

const sha256 = text => createHash('sha256').update(text).digest('hex');

// The adapter LUID changes at every boot and says nothing about the pixels: the adapter itself is in gpuRenderer.
const withoutLuid = flags => flags.filter(flag => !flag.startsWith('--use-adapter-luid='));

/**
 * What of the render input can change a chunk. It is the input minus what is known not to: where files are (their
 * hashes stay), the job, the audio (muxed after the chunks) and the LUID. A field added to the input later is
 * therefore part of the identity without anyone remembering to put it here.
 */
export function drawnInput(input) {
  const { jobId, workDir, allowedRoots, audio, output, ffmpeg, runtime, browser, fonts, assets, ...rest } = input;
  return {
    ...rest,
    runtime: { contractVersion: runtime.contractVersion, bundleSha256: runtime.bundleSha256 },
    browser: { version: browser.version, sha256: browser.sha256, gpu: { mode: browser.gpu.mode, expectedAdapter: browser.gpu.expectedAdapter } },
    fonts: fonts.map(({ path: _, ...font }) => font),
    // `frames` and `data` are added by the renderer from the file the hash names.
    assets: assets.map(({ path: _, frames, data, ...asset }) => asset),
  };
}

/** SHA-256 of everything that decides the bytes of a chunk. Pure: `machine` comes from readMachine. */
export function chunkIdentity({ input, machine, flags, gpuRenderer, captureMethod, encoder }) {
  return sha256(JSON.stringify({
    contract: RECEIPT_CONTRACT,
    version: RECEIPT_VERSION,
    input: drawnInput(input),
    machine,
    flags: withoutLuid(flags),
    gpuRenderer,
    captureMethod,
    encode: chunkEncodeArgs({ profile: input.profile, encoder, imageFormat: input.capture.format, output: '' }),
  }));
}

/** The renderer's own sources: package.json keeps its version when the code changes, so the version alone is not enough. */
async function rendererSha256(directory = RENDER_DIR) {
  const files = ['cli.mjs', 'package-lock.json', ...(await readdir(path.join(directory, 'lib'))).filter(name => name.endsWith('.mjs')).sort().map(name => 'lib/' + name)];
  const lines = [];
  for (const file of files) lines.push(file + ' ' + await sha256File(path.join(directory, file)));
  return sha256(lines.join('\n'));
}

/**
 * What the machine contributes to the pixels and the bytes: the FFmpeg build, the page the runtime loads from, the
 * renderer's sources, the system and, on the GPU, the display drivers (WebGL names the adapter, not its driver).
 */
export async function readMachine(input, { cleanup, run = runProcess } = {}) {
  const output = async (executable, args) => {
    const { code, stdout } = await run(executable, args, { cleanup, timeoutMs: 30_000 });
    if (code !== 0) throw new Error(path.basename(executable) + ' saiu com ' + code);
    return stdout;
  };
  let drivers = null;
  if (input.browser.gpu.mode === 'gpu') {
    drivers = [...(await output('reg', ['query', DISPLAY_CLASS, '/s', '/v', 'DriverVersion'])).matchAll(/DriverVersion\s+REG_SZ\s+([\d.]+)/g)].map(match => match[1]);
    if (drivers.length === 0) throw new Error('nenhum driver de vídeo no registro');
  }
  return {
    ffmpeg: sha256(await output(input.ffmpeg.executablePath, ['-version'])),
    page: await sha256File(input.runtime.entry),
    renderer: await rendererSha256(),
    system: os.type() + ' ' + os.release() + ' ' + os.arch(),
    drivers,
  };
}

/** The receipt of `chunk` when `text` is exactly one for this identity, or null. Pure. */
export function readReceipt(text, chunk, identity) {
  let receipt;
  try {
    receipt = JSON.parse(text);
  } catch {
    return null;
  }
  const wanted = { contract: RECEIPT_CONTRACT, version: RECEIPT_VERSION, identity, index: chunk.index, startFrame: chunk.startFrame, endFrame: chunk.endFrame };
  if (receipt === null || typeof receipt !== 'object' || Object.keys(receipt).length !== Object.keys(wanted).length + 3) return null;
  if (Object.entries(wanted).some(([key, value]) => receipt[key] !== value)) return null;
  const { bytes, sha256: file, frames } = receipt;
  if (!Number.isSafeInteger(bytes) || bytes <= 0 || !SHA256.test(file)) return null;
  if (!Array.isArray(frames) || frames.length !== chunk.endFrame - chunk.startFrame || !frames.every(hash => typeof hash === 'string' && SHA256.test(hash))) return null;
  return receipt;
}

/** Why the encoded chunk is not the one the plan asked for, or null. Its frames are counted here so that the sum of the chunks is the document. */
export function chunkProblem(probe, { width, height, frames }) {
  const { video } = probe;
  if (probe.videoStreams !== 1 || video.codec !== 'h264') return 'não é um H.264 sozinho';
  if (video.width !== width || video.height !== height) return 'saiu em ' + video.width + '×' + video.height + ', esperado ' + width + '×' + height;
  return video.frames === frames ? null : 'tem ' + video.frames + ' quadros, esperados ' + frames;
}

// A power cut can keep a renamed file and lose its content: the bytes go to the disk before the name says "done".
async function flush(file) {
  const handle = await open(file, 'r+');
  try {
    await handle.sync();
  } finally {
    await handle.close();
  }
}

export class ChunkStore {
  constructor(dir, { identity, ffprobe, width, height, cleanup, run = runProcess }) {
    Object.assign(this, { dir, identity, ffprobe, width, height, cleanup, run });
    /** index → SHA-256 of each capture of the chunk, in order. */
    this.ready = new Map();
  }

  /** Finished frames found when the store was opened. */
  get frames() {
    return [...this.ready.values()].reduce((sum, frames) => sum + frames.length, 0);
  }

  /** Reads the folder: keeps the chunks of this render and deletes the rest of what this module wrote there. */
  async load(plan) {
    const names = new Set(await readdir(this.dir));
    const kept = new Set();
    for (const chunk of plan.chunks) {
      const [file, receiptFile] = [chunkFileName(chunk.index), receiptFileName(chunk.index)];
      if (!names.has(file) || !names.has(receiptFile)) continue;
      const receipt = readReceipt(await readFile(path.join(this.dir, receiptFile), 'utf8'), chunk, this.identity);
      const target = path.join(this.dir, file);
      if (!receipt || (await stat(target)).size !== receipt.bytes || await sha256File(target) !== receipt.sha256) continue;
      this.ready.set(chunk.index, receipt.frames);
      kept.add(file).add(receiptFile);
    }
    await this.#remove([...names].filter(name => !kept.has(name)));
    return this;
  }

  /** Moves a finished chunk out of workDir and signs it. Same volume as workDir: a rename, never a copy. */
  async keep(chunk, source, frames) {
    const { code, stdout } = await this.run(this.ffprobe, probeArgs(source), { cleanup: this.cleanup, timeoutMs: 60_000 });
    const problem = code === 0 ? chunkProblem(parseProbe(stdout), { width: this.width, height: this.height, frames: frames.length }) : 'o ffprobe não leu o arquivo';
    if (problem) throw new RenderError('render.encoder_failed', 'O trecho ' + chunk.index + ' ' + problem + '.', { chunk: chunk.index });
    const target = path.join(this.dir, chunkFileName(chunk.index));
    const receiptFile = path.join(this.dir, receiptFileName(chunk.index));
    try {
      await flush(source);
      const receipt = {
        contract: RECEIPT_CONTRACT, version: RECEIPT_VERSION, identity: this.identity, index: chunk.index, startFrame: chunk.startFrame, endFrame: chunk.endFrame,
        bytes: (await stat(source)).size, sha256: await sha256File(source), frames,
      };
      await rename(source, target);
      await writeFile(receiptFile + '.tmp', JSON.stringify(receipt) + '\n');
      await flush(receiptFile + '.tmp');
      await rename(receiptFile + '.tmp', receiptFile);
    } catch (error) {
      throw new RenderError('render.io_failed', 'Não foi possível guardar o trecho ' + chunk.index + ' em ' + this.dir + ': ' + (error.code ?? error.message), { chunk: chunk.index });
    }
  }

  /** Forgets every chunk: the render is complete, or what they add up to did not pass the check. */
  async discard() {
    this.ready.clear();
    await this.#remove(await readdir(this.dir));
  }

  async #remove(names) {
    for (const name of names) if (OWN_FILE.test(name)) await rm(path.join(this.dir, name), { force: true });
  }
}

/**
 * Opens the store of this render, or null with a warning when it cannot tell which render a chunk belongs to or
 * whether it is whole: then the render runs as if --resume-dir had not been given.
 */
export async function openChunkStore(dir, { input, started, encoder, width, height, protocol, cleanup }) {
  const ffprobe = ffprobeFor(input.ffmpeg.executablePath);
  let machine;
  try {
    if (!ffprobe) throw new Error('ffprobe não está ao lado do FFmpeg');
    machine = await readMachine(input, { cleanup });
  } catch (error) {
    protocol.warning('render.resume_unavailable', 'Este render não poderá ser retomado se parar no meio: ' + error.message + '.');
    return null;
  }
  const identity = chunkIdentity({ input, machine, flags: started.args, gpuRenderer: started.gpuRenderer, captureMethod: started.method, encoder });
  return new ChunkStore(dir, { identity, ffprobe, width, height, cleanup }).load(input.plan);
}
