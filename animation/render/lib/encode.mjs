// FFmpeg/ffprobe processes. Their output is untrusted: only exit codes and
// bounded stderr tails are used, and ffprobe JSON goes through parseProbe.
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { RenderError, untrustedTail } from './errors.mjs';
import { chunkEncodeArgs, encoderProbeArgs, parseFfmpegVersion } from './ffmpeg.mjs';

const CHUNK_FINISH_TIMEOUT_MS = 120_000;

// Runs a process to completion and collects its output (small outputs only).
export function runProcess(executable, args, { cleanup, timeoutMs = 120_000 } = {}) {
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(executable, args, { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
    } catch (error) {
      reject(error);
      return;
    }
    cleanup?.trackChild(child);
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', chunk => { if (stdout.length < 4_000_000) stdout += chunk; });
    child.stderr.on('data', chunk => { if (stderr.length < 200_000) stderr += chunk; });
    const timer = setTimeout(() => child.kill(), timeoutMs);
    child.once('error', error => { clearTimeout(timer); reject(error); });
    child.once('close', (code, signal) => { clearTimeout(timer); resolve({ code, signal, stdout, stderr }); });
  });
}

export async function ffmpegVersion(ffmpeg, cleanup) {
  try {
    const { code, stdout } = await runProcess(ffmpeg, ['-version'], { cleanup, timeoutMs: 30_000 });
    if (code !== 0) throw new Error('exit ' + code);
    return parseFfmpegVersion(stdout) ?? 'unknown';
  } catch (error) {
    throw new RenderError('render.ffmpeg_missing', 'FFmpeg não executou (' + untrustedTail(error.message, 200) + '): ' + ffmpeg);
  }
}

// ffprobe is not in the input contract; it is looked up next to FFmpeg, which
// is how both FFmpeg distributions used on Windows (gyan.dev, BtbN) ship it.
export function ffprobeFor(ffmpeg) {
  const ext = path.extname(ffmpeg);
  const candidate = path.join(path.dirname(ffmpeg), 'ffprobe' + ext);
  return existsSync(candidate) ? candidate : null;
}

// Picks the first encoder of `preference` that encodes a few frames with the
// profile's exact options. Chosen once per render: a later failure is
// render.encoder_failed, never a silent switch (no mixed encoders in one MP4).
export async function chooseEncoder({ ffmpeg, preference, profile, width, height, cleanup }) {
  const attempts = [];
  for (const encoder of preference) {
    const { code, stderr } = await runProcess(ffmpeg, encoderProbeArgs({ profile, encoder, width, height }), { cleanup, timeoutMs: 60_000 })
      .catch(error => ({ code: -1, stderr: error.message }));
    if (code === 0) return { encoder, attempts };
    attempts.push({ encoder, exitCode: code, stderr: untrustedTail(stderr, 400) });
  }
  throw new RenderError('render.encoder_unavailable', 'Nenhum encoder de ' + JSON.stringify(preference) + ' funcionou neste FFmpeg.', { detail: { attempts } });
}

// One FFmpeg per chunk; frames are written to its stdin. `write` resolves when
// the bytes were handed to the pipe, which gives backpressure to the capture loop.
export function startChunkEncoder({ ffmpeg, profile, encoder, imageFormat, output, cleanup, chunk }) {
  const child = spawn(ffmpeg, chunkEncodeArgs({ profile, encoder, imageFormat, output }), { stdio: ['pipe', 'ignore', 'pipe'], windowsHide: true });
  cleanup.trackChild(child);
  let stderr = '';
  let spawnError = null;
  child.stderr.on('data', data => { if (stderr.length < 100_000) stderr += data; });
  child.stdin.on('error', () => {}); // EPIPE is reported through the exit code
  child.once('error', error => { spawnError = error; });
  const closed = new Promise(resolve => child.once('close', (code, signal) => resolve({ code, signal })));
  const failure = reason => new RenderError('render.encoder_failed', 'FFmpeg (' + encoder + ') falhou no chunk ' + chunk + ': ' + reason, { chunk, detail: { stderr: untrustedTail(stderr, 1500) } });
  return {
    write(buffer) {
      return new Promise((resolve, reject) => {
        if (spawnError) { reject(failure(spawnError.message)); return; }
        child.stdin.write(buffer, error => error ? reject(failure(error.message)) : resolve());
      });
    },
    async finish() {
      child.stdin.end();
      let timer;
      const result = await Promise.race([
        closed,
        new Promise(resolve => { timer = setTimeout(() => resolve(null), CHUNK_FINISH_TIMEOUT_MS); }),
      ]).finally(() => clearTimeout(timer));
      if (result === null) {
        child.kill();
        throw failure('não terminou em ' + CHUNK_FINISH_TIMEOUT_MS / 1000 + ' s');
      }
      if (spawnError) throw failure(spawnError.message);
      if (result.code !== 0) throw failure('código de saída ' + result.code + (result.signal ? ' (' + result.signal + ')' : ''));
    },
  };
}
