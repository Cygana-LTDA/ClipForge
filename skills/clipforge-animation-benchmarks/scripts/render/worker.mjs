// One capture worker: its own chrome-headless-shell process, one page, one frame
// range. Started by bench.mjs; speaks JSON lines on stdout and reads commands
// ("go", "stop") on stdin so all workers start capturing at the same instant.
//
//   node worker.mjs '<json options>'
//
// Options: scene, flags[], method (beginFrame|screenshot), format (png|jpeg),
// quality, optimizeForSpeed, deviceScaleFactor, start, end, loop (repeat the
// range until "stop"), encode ({args[], chunkFrames, dir, keepChunks}).
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, rm, stat } from 'node:fs/promises';
import path from 'node:path';
import readline from 'node:readline';
import { captureFrame, evaluate, launch, openScene, withTimeout } from './lib/browser.mjs';
import { COLOR_FILTER, COLOR_TAGS } from './lib/encoders.mjs';
import { summarize } from './lib/stats.mjs';

const options = JSON.parse(process.argv[2]);
const emit = event => process.stdout.write(JSON.stringify(event) + '\n');

const commands = readline.createInterface({ input: process.stdin });
let stopRequested = false;
let resolveGo;
const go = new Promise(resolve => { resolveGo = resolve; });
commands.on('line', line => {
  if (line.trim() === 'go') resolveGo();
  if (line.trim() === 'stop') { stopRequested = true; resolveGo(); }
});

// One FFmpeg per chunk, frames as JPEG/PNG on stdin (image2pipe). A chunk is a
// closed-GOP MP4 as in the planned renderer (§6.6 "Chunks").
function startChunk(file, encode) {
  const codec = options.format === 'png' ? 'png' : 'mjpeg';
  const args = ['-hide_banner', '-nostdin', '-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', codec, '-i', 'pipe:0',
    '-vf', COLOR_FILTER, ...encode.args, ...COLOR_TAGS, '-an', file];
  const child = spawn('ffmpeg', args, { stdio: ['pipe', 'ignore', 'pipe'], windowsHide: true });
  let stderr = '';
  child.stderr.on('data', chunk => { stderr += chunk; });
  child.stdin.on('error', () => {});
  const closed = once(child, 'close');
  closed.catch(() => {});
  return {
    file,
    write: buffer => new Promise((resolve, reject) => child.stdin.write(buffer, error => error ? reject(error) : resolve())),
    async finish() {
      child.stdin.end();
      const [code] = await withTimeout(closed, 120_000, 'ffmpeg terminar o chunk');
      if (code !== 0) throw new Error('FFmpeg falhou no chunk ' + path.basename(file) + ': ' + stderr.trim().slice(-400));
    },
    kill() { if (child.exitCode === null) child.kill(); },
  };
}

async function main() {
  const launchStart = performance.now();
  const { browser, args } = await launch({ flags: options.flags ?? [], beginFrame: options.method === 'beginFrame', deviceScaleFactor: options.deviceScaleFactor ?? 1 });
  let chunk = null;
  try {
    const launchMs = performance.now() - launchStart;
    const { session, blocked, warmupMs, warmupPumps } = await openScene(browser, {
      scene: options.scene, beginFrame: options.method === 'beginFrame', deviceScaleFactor: options.deviceScaleFactor ?? 1,
    });
    const capture = { method: options.method, format: options.format, quality: options.quality, optimizeForSpeed: !!options.optimizeForSpeed };
    // Warm-up outside the measured window: first captures allocate GPU resources.
    for (let index = 0; index < 3; index++) {
      await evaluate(session, 'window.__clipforge.seek(' + (options.start + index) + ')');
      await captureFrame(session, capture);
    }
    emit({ event: 'ready', pid: process.pid, launchMs, warmupMs, warmupPumps, args });
    await go;
    const seekMs = [];
    const captureMs = [];
    const writeMs = [];
    let frames = 0;
    let bytes = 0;
    let missing = 0;
    let chunks = 0;
    const kept = [];
    const startMs = Date.now();
    let frame = options.start;
    if (options.encode) await mkdir(options.encode.dir, { recursive: true });
    while (!stopRequested) {
      if (options.encode && !chunk) {
        chunk = startChunk(path.join(options.encode.dir, 'w' + options.index + '-c' + String(chunks).padStart(4, '0') + '.mp4'), options.encode);
      }
      const t0 = performance.now();
      await evaluate(session, 'window.__clipforge.seek(' + frame + ')');
      const t1 = performance.now();
      const { data } = await captureFrame(session, capture);
      const t2 = performance.now();
      if (!data) missing++;
      else {
        const buffer = Buffer.from(data, 'base64');
        bytes += buffer.length;
        if (chunk) await chunk.write(buffer);
      }
      const t3 = performance.now();
      seekMs.push(t1 - t0);
      captureMs.push(t2 - t1);
      writeMs.push(t3 - t2);
      frames++;
      if (chunk && frames % options.encode.chunkFrames === 0) {
        await chunk.finish();
        const size = (await stat(chunk.file)).size;
        // Keep the first chunk as evidence; the rest are verified by the
        // coordinator's probe of the kept ones and then discarded to save disk.
        if (chunks < (options.encode.keepChunks ?? 1)) kept.push({ file: chunk.file, size });
        else await rm(chunk.file, { force: true });
        emit({ event: 'chunk', index: chunks, size, t: Date.now() });
        chunks++;
        chunk = null;
      }
      if (frames % 15 === 0) emit({ event: 'progress', frames, t: Date.now() });
      frame++;
      if (frame >= options.end) {
        if (!options.loop) break;
        frame = options.start;
      }
    }
    if (chunk) {
      await chunk.finish();
      kept.push({ file: chunk.file, size: (await stat(chunk.file)).size, partial: true });
      chunk = null;
    }
    const endMs = Date.now();
    emit({
      event: 'done', index: options.index, frames, startMs, endMs, bytes, missing, chunks, kept, blocked,
      seekMs: summarize(seekMs), captureMs: summarize(captureMs), writeMs: summarize(writeMs),
    });
  } finally {
    chunk?.kill();
    await browser.close().catch(() => {});
    commands.close();
  }
}

main().catch(error => {
  emit({ event: 'error', message: error.stack ?? error.message });
  process.exitCode = 1;
});
