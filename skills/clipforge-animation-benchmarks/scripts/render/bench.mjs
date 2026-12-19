// F0 render benchmarks for the ClipForge animation engine (docs/index.html#animacao-renderer).
//
//   node bench.mjs <command> [--apply] [options]
//
// Commands (item numbers from §10 F0):
//   inventory                machine, versions, adapters, lock state (always read-only)
//   gpu         item 1       WEBGL_debug_renderer_info and adapter use per flag set
//   capture     items 2, 3   beginFrame vs captureScreenshot, PNG/JPEG, optimizeForSpeed
//   legibility  item 3       SSIM of text crops against the lossless PNG (needs capture)
//   workers     items 4, 5   summed fps / CPU / RAM / GPU for N headless-shell processes
//   encode      item 6       libx264 vs h264_amf, idle and with capture workers running
//   stability   item 7       long render with h264_amf chunks and a hang watchdog
//
// Without --apply every command prints its plan and touches nothing (dry-run).
// Measured commands (capture, workers, encode, stability) hold the exclusive
// heavy-measure lock shared with the voice benchmarks while they run.
import { spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { mkdir, readFile, readdir, rm, stat, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import readline from 'node:readline';
import { fileURLToPath } from 'node:url';
import { captureFrame, evaluate, flagSet, launch, openScene, webglInfo, withTimeout } from './lib/browser.mjs';
import { BROWSER_BUILD_ID, HEAVY_LOCK_PATH, artifactsDir, browserManifestPath } from './lib/config.mjs';
import { COLOR_FILTER, deliveryX264, draftAmf, draftX264, encodeCommand, matchedBitrate, metricCommand } from './lib/encoders.mjs';
import { parseProbeFormat, parsePsnr, parseSsim, parseVmaf } from './lib/ffmpeg-parse.mjs';
import { chromiumLuidArg, classifyRenderer, parseAdapters, pickDiscrete } from './lib/gpu.mjs';
import { acquire, readHolder, release, isStale } from './lib/lock.mjs';
import { splitFrameRange } from './lib/ranges.mjs';
import { parseSampleLines, summarizeWindow } from './lib/samples.mjs';
import { aggregateWorkers, cpuPercent, round, summarize } from './lib/stats.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OWNER = 'render';

// ---------- argument parsing ----------
function parseArgs(argv) {
  const [command, ...rest] = argv;
  const options = { command, apply: false };
  for (let index = 0; index < rest.length; index++) {
    const arg = rest[index];
    if (arg === '--apply') options.apply = true;
    else if (arg === '--optimize') options.optimize = true;
    else if (arg.startsWith('--')) {
      const value = rest[++index];
      if (value === undefined) throw new Error('Valor ausente para ' + arg);
      options[arg.slice(2)] = value;
    } else throw new Error('Argumento inesperado: ' + arg);
  }
  return options;
}
const list = (value, fallback) => (value ?? fallback).split(',').map(item => item.trim()).filter(Boolean);
const int = (value, fallback) => (value === undefined ? fallback : Number.parseInt(value, 10));

// ---------- process helpers ----------
function run(command, args, { timeoutMs = 600_000, input } = {}) {
  return new Promise((resolve, reject) => {
    const started = performance.now();
    const child = spawn(command, args, { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', chunk => { stdout += chunk; });
    child.stderr.on('data', chunk => { stderr += chunk; });
    const timer = setTimeout(() => { killTree(child.pid); reject(new Error('Tempo esgotado (' + timeoutMs + ' ms): ' + command + ' ' + args.join(' ').slice(0, 200))); }, timeoutMs);
    child.on('error', error => { clearTimeout(timer); reject(error); });
    child.on('close', code => { clearTimeout(timer); resolve({ code, stdout, stderr, ms: performance.now() - started }); });
    if (input) child.stdin.end(input); else child.stdin.end();
  });
}

// Windows: child.kill() would leave chrome-headless-shell/ffmpeg grandchildren behind.
function killTree(pid) {
  if (!pid) return;
  spawnSync('taskkill', ['/T', '/F', '/PID', String(pid)], { stdio: 'ignore', windowsHide: true });
}

async function powershell(script, timeoutMs = 120_000) {
  const result = await run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script], { timeoutMs });
  if (result.code !== 0) throw new Error('PowerShell falhou: ' + result.stderr.trim().slice(0, 400));
  return result.stdout;
}

async function adapters() {
  const result = await run('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(HERE, 'dxgi-adapters.ps1')], { timeoutMs: 60_000 });
  if (result.code !== 0) throw new Error('dxgi-adapters.ps1 falhou: ' + result.stderr.trim());
  return parseAdapters(result.stdout);
}

async function luidLabels() {
  const all = await adapters();
  const rx = pickDiscrete(all, 'RX 9060');
  const igpu = all.find(adapter => !adapter.software && adapter !== rx);
  return { all, rx, igpu, labels: { ...(rx ? { rx: rx.luid } : {}), ...(igpu ? { igpu: igpu.luid } : {}) } };
}

function startSampler(file) {
  const stopFile = file + '.stop';
  const child = spawn('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(HERE, 'gpu-sampler.ps1'), '-Out', file, '-StopFile', stopFile],
    { stdio: 'ignore', windowsHide: true });
  return {
    async stop() {
      await writeFile(stopFile, 'stop');
      const exited = new Promise(resolve => child.once('close', resolve));
      await Promise.race([exited, new Promise(resolve => setTimeout(resolve, 8000))]);
      if (child.exitCode === null) killTree(child.pid);
      await rm(stopFile, { force: true });
      return existsSync(file) ? parseSampleLines(await readFile(file, 'utf8')) : [];
    },
  };
}

// ---------- results ----------
async function outDir(...parts) {
  const dir = path.join(artifactsDir(), ...parts);
  await mkdir(dir, { recursive: true });
  return dir;
}

async function writeResult(command, data) {
  const dir = await outDir(command);
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const record = { command, recordedAt: new Date().toISOString(), browserBuildId: BROWSER_BUILD_ID, ...data };
  await writeFile(path.join(dir, stamp + '.json'), JSON.stringify(record, null, 2) + '\n');
  await writeFile(path.join(dir, 'latest.json'), JSON.stringify(record, null, 2) + '\n');
  console.error('resultado: ' + path.join(dir, stamp + '.json'));
  return record;
}

// ---------- lock ----------
async function withLock(label, fn) {
  // The voice half re-takes the lock between short chunks, so a 30 s poll can
  // starve; CLIPFORGE_F0_LOCK_POLL_MS shortens it (each poll is one exclusive
  // create attempt, cheap and still atomic). Only holder changes are logged.
  const pollMs = Number(process.env.CLIPFORGE_F0_LOCK_POLL_MS ?? 30_000);
  console.error('[lock] aguardando ' + HEAVY_LOCK_PATH + ' (poll ' + pollMs + ' ms)');
  let lastHolder = '';
  await acquire(HEAVY_LOCK_PATH, OWNER, {
    pollMs,
    log: ({ event, holder }) => {
      const text = JSON.stringify(holder);
      if (event !== 'stale' && text === lastHolder) return;
      lastHolder = text;
      console.error('[lock] ' + (event === 'stale' ? 'ANTIGO (>3 h), não removido: ' : 'ocupado por ') + text);
    },
  });
  console.error('[lock] adquirido para ' + label);
  const releaseOnSignal = () => { release(HEAVY_LOCK_PATH, OWNER).finally(() => process.exit(130)); };
  process.once('SIGINT', releaseOnSignal);
  process.once('SIGTERM', releaseOnSignal);
  try {
    return await fn();
  } finally {
    process.off('SIGINT', releaseOnSignal);
    process.off('SIGTERM', releaseOnSignal);
    await release(HEAVY_LOCK_PATH, OWNER);
    console.error('[lock] liberado');
  }
}

// ---------- worker pool ----------
// Spawns `count` worker.mjs processes, waits until every browser is warm, then
// releases them together so the summed fps measures concurrent capture only.
async function runWorkers({ count, scene, flags, method, format, quality, optimizeForSpeed, deviceScaleFactor = 1, totalFrames, loop = false,
  encode = null, whileRunning = null, stallMs = 90_000, durationMs = null }) {
  const ranges = loop
    ? Array.from({ length: count }, (_, index) => ({ index, start: 0, end: 900 }))
    : splitFrameRange(totalFrames, count);
  const workers = ranges.map(range => {
    const child = spawn(process.execPath, [path.join(HERE, 'worker.mjs'), JSON.stringify({
      index: range.index, scene, flags, method, format, quality, optimizeForSpeed, deviceScaleFactor, start: range.start, end: range.end, loop,
      encode: encode && { ...encode, dir: encode.dir },
    })], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    const state = { child, range, ready: null, done: null, error: null, lastProgress: Date.now(), frames: 0, chunks: [], stderr: '' };
    state.readyPromise = new Promise((resolve, reject) => { state.resolveReady = resolve; state.rejectReady = reject; });
    state.donePromise = new Promise((resolve, reject) => { state.resolveDone = resolve; state.rejectDone = reject; });
    readline.createInterface({ input: child.stdout }).on('line', line => {
      let event;
      try { event = JSON.parse(line); } catch { return; }
      if (event.event === 'ready') { state.ready = event; state.lastProgress = Date.now(); state.resolveReady(event); }
      if (event.event === 'progress') { state.frames = event.frames; state.lastProgress = Date.now(); }
      if (event.event === 'chunk') { state.chunks.push(event); state.lastProgress = Date.now(); }
      if (event.event === 'done') { state.done = event; state.resolveDone(event); }
      if (event.event === 'error') { state.error = event.message; state.rejectReady(new Error(event.message)); state.rejectDone(new Error(event.message)); }
    });
    child.stderr.on('data', chunk => { state.stderr = (state.stderr + chunk).slice(-4000); });
    child.on('close', code => {
      if (!state.done) {
        const error = new Error('worker ' + range.index + ' saiu com ' + code + ': ' + (state.error ?? state.stderr.trim().slice(-600)));
        state.rejectReady(error);
        state.rejectDone(error);
      }
    });
    state.readyPromise.catch(() => {});
    state.donePromise.catch(() => {});
    return state;
  });
  const killAll = () => workers.forEach(worker => killTree(worker.child.pid));
  let watchdog;
  let hang = null;
  try {
    await withTimeout(Promise.all(workers.map(worker => worker.readyPromise)), 180_000, count + ' workers prontos');
    const cpuBefore = os.cpus();
    const memBefore = os.totalmem() - os.freemem();
    const goAt = Date.now();
    workers.forEach(worker => worker.child.stdin.write('go\n'));
    // Watchdog: a worker without progress for stallMs is a hang (item 7).
    let peakUsed = memBefore;
    watchdog = setInterval(() => {
      peakUsed = Math.max(peakUsed, os.totalmem() - os.freemem());
      for (const worker of workers) {
        if (!worker.done && Date.now() - worker.lastProgress > stallMs && !hang) {
          hang = { worker: worker.range.index, at: new Date().toISOString(), lastProgressAgoMs: Date.now() - worker.lastProgress, frames: worker.frames };
          console.error('[watchdog] worker ' + worker.range.index + ' parado há ' + Math.round((Date.now() - worker.lastProgress) / 1000) + ' s');
          killAll();
        }
      }
    }, 1000);
    let during = null;
    if (whileRunning) during = await whileRunning();
    else if (durationMs) await new Promise(resolve => setTimeout(resolve, durationMs));
    if (loop) workers.forEach(worker => worker.child.stdin.write('stop\n'));
    const results = await Promise.allSettled(workers.map(worker => withTimeout(worker.donePromise, loop ? 180_000 : 1_800_000, 'worker terminar')));
    const cpuAfter = os.cpus();
    const endAt = Date.now();
    const done = results.filter(result => result.status === 'fulfilled').map(result => result.value);
    const failures = results.filter(result => result.status === 'rejected').map(result => String(result.reason?.message ?? result.reason).slice(0, 600));
    return {
      aggregate: done.length ? aggregateWorkers(done) : null,
      cpuPercent: cpuPercent(cpuBefore, cpuAfter),
      systemUsedBeforeMB: Math.round(memBefore / 1048576),
      systemUsedPeakMB: Math.round(peakUsed / 1048576),
      window: { fromMs: goAt, toMs: endAt },
      perWorker: done.map(result => ({ index: result.index, frames: result.frames, fps: round(result.frames / ((result.endMs - result.startMs) / 1000), 2), seekMs: result.seekMs.mean, captureMs: result.captureMs.mean, captureP95: result.captureMs.p95, writeMs: result.writeMs.mean, missing: result.missing, chunks: result.chunks, kept: result.kept, blocked: result.blocked.length })),
      launch: workers.map(worker => ({ launchMs: round(worker.ready?.launchMs, 0), warmupMs: round(worker.ready?.warmupMs, 0) })),
      failures,
      hang,
      during,
    };
  } finally {
    clearInterval(watchdog);
    for (const worker of workers) if (worker.child.exitCode === null) setTimeout(() => killTree(worker.child.pid), 15_000).unref();
  }
}

// Flag sets by name; gpu-luid pins the RX by the LUID read from DXGI right now,
// so it keeps working if adapter order changes (e.g. a monitor moves to the iGPU).
async function resolveFlags(name) {
  if (name !== 'gpu-luid') return flagSet(name);
  const { rx } = await luidLabels();
  if (!rx) throw new Error('RX não encontrada entre os adaptadores DXGI.');
  return flagSet('gpu-luid', { luidArg: chromiumLuidArg(rx) });
}

// ---------- inventory ----------
async function inventory() {
  const all = await adapters().catch(error => ({ error: error.message }));
  const video = await powershell('Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,DriverDate | ConvertTo-Json -Compress').catch(error => error.message);
  const ffmpeg = await run('ffmpeg', ['-hide_banner', '-version']).then(result => result.stdout.split(/\r?\n/)[0]).catch(error => error.message);
  const encoders = await run('ffmpeg', ['-hide_banner', '-encoders']).then(result => ['h264_amf', 'hevc_amf', 'av1_amf', 'libx264'].filter(name => result.stdout.includes(' ' + name + ' '))).catch(() => []);
  const filters = await run('ffmpeg', ['-hide_banner', '-filters']).then(result => ['ssim', 'psnr', 'libvmaf'].filter(name => new RegExp('\\s' + name + '\\s').test(result.stdout))).catch(() => []);
  const manifest = existsSync(browserManifestPath()) ? JSON.parse(readFileSync(browserManifestPath(), 'utf8')) : null;
  const holder = await readHolder(HEAVY_LOCK_PATH);
  const pkg = name => JSON.parse(readFileSync(path.join(HERE, 'node_modules', ...name.split('/'), 'package.json'), 'utf8')).version;
  return {
    os: os.version() + ' ' + os.release(), cpu: os.cpus()[0]?.model.trim(), logicalCpus: os.cpus().length, ramGB: round(os.totalmem() / 1073741824, 1),
    node: process.version, ffmpeg, ffmpegEncoders: encoders, ffmpegFilters: filters,
    puppeteerCore: pkg('puppeteer-core'), puppeteerBrowsers: pkg('@puppeteer/browsers'),
    browser: manifest, adapters: all, videoControllers: safeJson(video),
    lock: { path: HEAVY_LOCK_PATH, holder, stale: holder ? isStale(holder) : false },
    artifacts: artifactsDir(),
  };
}
const safeJson = text => { try { return JSON.parse(text); } catch { return text; } };

// ---------- item 1: GPU selection ----------
async function gpuCommand(options) {
  const { all, rx, igpu } = await luidLabels();
  const sets = [
    { name: 'default', flags: flagSet('default') },
    { name: 'gpu-graphite', flags: flagSet('gpu-graphite') },
    { name: 'gpu', flags: flagSet('gpu') },
    ...(rx ? [{ name: 'gpu-luid-rx', flags: flagSet('gpu-luid', { luidArg: chromiumLuidArg(rx) }) }] : []),
    // Selecting the iGPU on purpose proves the LUID switch is honoured at all.
    ...(igpu ? [{ name: 'gpu-luid-igpu', flags: flagSet('gpu-luid', { luidArg: chromiumLuidArg(igpu) }) }] : []),
    { name: 'software', flags: flagSet('software') },
    { name: 'swiftshader', flags: flagSet('swiftshader') },
  ];
  if (!options.apply) return { mode: 'dry-run', adapters: all, sets };
  const results = [];
  for (const set of sets) {
    const { browser } = await launch({ flags: set.flags });
    try {
      const browserSession = await browser.target().createCDPSession();
      const info = await browserSession.send('SystemInfo.getInfo');
      const { session } = await openScene(browser, { scene: 'typical' });
      const webgl = await webglInfo(session);
      // Draw a few frames so the GPU process has used whichever adapter it opened.
      for (let frame = 0; frame < 20; frame++) {
        await evaluate(session, 'window.__clipforge.seek(' + frame * 7 + ')');
        await captureFrame(session, { method: 'screenshot', format: 'jpeg', quality: 80 });
      }
      const adapterUse = await chromeAdapterUse(browser.process().pid);
      results.push({
        name: set.name, flags: set.flags,
        webgl, webglClass: classifyRenderer(webgl.webgl?.renderer),
        activeDevice: info.gpu.devices[0]?.deviceString, featureStatus: info.gpu.featureStatus,
        adapterUse: adapterUse.map(use => ({ ...use, adapter: all.find(adapter => adapter.luid.toUpperCase() === use.luid.toUpperCase())?.description ?? 'unknown' })),
      });
    } catch (error) {
      results.push({ name: set.name, flags: set.flags, error: error.message });
    } finally {
      await browser.close().catch(() => {});
    }
  }
  return { adapters: all, rxLuidArg: rx ? chromiumLuidArg(rx) : null, igpuLuidArg: igpu ? chromiumLuidArg(igpu) : null, results };
}

// Which adapters the browser's process tree actually ran work on: cumulative
// "Running Time" of every GPU engine instance owned by those PIDs, per LUID.
async function chromeAdapterUse(rootPid) {
  const script = `
$root = ${rootPid}
$all = Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId
$ids = New-Object System.Collections.Generic.HashSet[int]
[void]$ids.Add($root)
do { $added = $false; foreach ($p in $all) { if ($ids.Contains([int]$p.ParentProcessId) -and $ids.Add([int]$p.ProcessId)) { $added = $true } } } while ($added)
$samples = (Get-Counter -Counter '\\GPU Engine(*)\\Running Time' -MaxSamples 1 -ErrorAction SilentlyContinue).CounterSamples
$out = @{}
foreach ($s in $samples) {
  if ($s.InstanceName -match '^pid_(\\d+)_luid_(0x[0-9a-f]{8})_(0x[0-9a-f]{8})_.*engtype_(.*)$') {
    if ($ids.Contains([int]$Matches[1])) {
      $key = $Matches[2].ToUpper().Replace('0X','0x') + '_' + $Matches[3].ToUpper().Replace('0X','0x')
      if (-not $out.ContainsKey($key)) { $out[$key] = 0.0 }
      $out[$key] += [double]$s.RawValue
    }
  }
}
$out.GetEnumerator() | ForEach-Object { [pscustomobject]@{ luid = $_.Key; runningTime100ns = $_.Value } } | ConvertTo-Json -Compress`;
  const text = (await powershell(script)).trim();
  if (!text) return [];
  const parsed = JSON.parse(text);
  return (Array.isArray(parsed) ? parsed : [parsed]).map(entry => ({ luid: entry.luid, runningTimeMs: round(entry.runningTime100ns / 10_000, 1) }));
}

// ---------- items 2 and 3: capture method and frame format ----------
const FORMATS = [
  { id: 'png', format: 'png' },
  { id: 'jpeg80', format: 'jpeg', quality: 80 },
  { id: 'jpeg92', format: 'jpeg', quality: 92 },
];
const LEGIBILITY_FRAMES = [75, 310, 620];

async function captureCommand(options) {
  const scenes = list(options.scenes, 'typical,heavy');
  const methods = list(options.methods, 'beginFrame,screenshot');
  const frames = int(options.frames, 60);
  const flagName = options.flags ?? 'gpu';
  const plan = { scenes, methods, formats: FORMATS.map(format => format.id), optimizeForSpeed: [false, true], framesPerConfig: frames, legibilityFrames: LEGIBILITY_FRAMES, flags: flagName };
  if (!options.apply) return { mode: 'dry-run', plan };
  return withLock('capture', async () => {
    const frameDir = await outDir('capture', flagName === 'gpu' ? 'frames' : 'frames-' + flagName);
    const results = [];
    for (const scene of scenes) {
      for (const method of methods) {
        const beginFrame = method === 'beginFrame';
        const { browser } = await launch({ flags: await resolveFlags(flagName), beginFrame });
        try {
          const opened = await openScene(browser, { scene, beginFrame });
          const { session } = opened;
          const configs = [];
          for (const format of FORMATS) {
            for (const optimizeForSpeed of [false, true]) {
              const capture = { method, format: format.format, quality: format.quality, optimizeForSpeed };
              for (let index = 0; index < 5; index++) {
                await evaluate(session, 'window.__clipforge.seek(' + (100 + index) + ')');
                await captureFrame(session, capture);
              }
              const seekMs = [], captureMs = [], totalMs = [], bytes = [];
              let missing = 0;
              for (let index = 0; index < frames; index++) {
                const t0 = performance.now();
                await evaluate(session, 'window.__clipforge.seek(' + (120 + index) + ')');
                const t1 = performance.now();
                const { data } = await captureFrame(session, capture);
                const buffer = data ? Buffer.from(data, 'base64') : null;
                const t2 = performance.now();
                if (!buffer) missing++; else bytes.push(buffer.length);
                seekMs.push(t1 - t0); captureMs.push(t2 - t1); totalMs.push(t2 - t0);
              }
              const total = summarize(totalMs);
              configs.push({ format: format.id, optimizeForSpeed, seekMs: summarize(seekMs), captureMs: summarize(captureMs), totalMs: total,
                fpsSingle: round(1000 / total.mean, 2), meanBytes: Math.round(bytes.reduce((a, b) => a + b, 0) / Math.max(1, bytes.length)), missing });
              console.error(scene + ' ' + method + ' ' + format.id + (optimizeForSpeed ? ' opt' : '') + ': ' + total.mean + ' ms/quadro');
              // Untimed: frames for the legibility comparison (item 3).
              for (const frame of LEGIBILITY_FRAMES) {
                await evaluate(session, 'window.__clipforge.seek(' + frame + ')');
                const { data: saved } = await captureFrame(session, capture);
                if (saved) await writeFile(path.join(frameDir, [scene, method, format.id, optimizeForSpeed ? 'opt' : 'std', 'f' + frame].join('-') + '.' + (format.format === 'png' ? 'png' : 'jpg')), Buffer.from(saved, 'base64'));
              }
            }
          }
          // Text crop rectangles for item 3; layout does not depend on the format.
          for (const frame of LEGIBILITY_FRAMES) {
            await evaluate(session, 'window.__clipforge.seek(' + frame + ')');
            const rects = await evaluate(session, 'window.__clipforge.cropRects()');
            await writeFile(path.join(frameDir, scene + '-f' + frame + '-crops.json'), JSON.stringify(rects, null, 2));
          }
          // Determinism: frame 100 captured twice, with other frames in between.
          const hashes = [];
          for (const frame of [100, 400, 100]) {
            await evaluate(session, 'window.__clipforge.seek(' + frame + ')');
            const { data } = await captureFrame(session, { method, format: 'png' });
            hashes.push(data ? createHash('sha256').update(Buffer.from(data, 'base64')).digest('hex') : null);
          }
          // Draft scale: same layout at deviceScaleFactor 2/3 -> 720x1280 (§6.6
          // "Escala"), in a fresh browser because beginFrame needs the scale at launch.
          const draftMs = [];
          let draftSize = null;
          const draftBrowser = (await launch({ flags: await resolveFlags(flagName), beginFrame, deviceScaleFactor: 2 / 3 })).browser;
          try {
            const draftPage = await openScene(draftBrowser, { scene, beginFrame, deviceScaleFactor: 2 / 3 });
            for (let index = 0; index < frames + 5; index++) {
              const t0 = performance.now();
              await evaluate(draftPage.session, 'window.__clipforge.seek(' + (120 + index) + ')');
              const { data } = await captureFrame(draftPage.session, { method, format: 'jpeg', quality: 92, optimizeForSpeed: true });
              if (index >= 5) draftMs.push(performance.now() - t0);
              if (data && !draftSize) draftSize = jpegSize(Buffer.from(data, 'base64'));
            }
          } finally {
            await draftBrowser.close().catch(() => {});
          }
          results.push({
            scene, method, warmupMs: round(opened.warmupMs, 1), warmupPumps: opened.warmupPumps, blockedRequests: opened.blocked.length, configs,
            determinism: { frame: 100, identical: hashes[0] !== null && hashes[0] === hashes[2], sha256: hashes[0] },
            draft: { deviceScaleFactor: '2/3', size: draftSize, format: 'jpeg92 opt', totalMs: summarize(draftMs), fpsSingle: round(1000 / summarize(draftMs).mean, 2) },
          });
        } catch (error) {
          results.push({ scene, method, error: error.stack ?? error.message });
          console.error(scene + ' ' + method + ' falhou: ' + error.message);
        } finally {
          await browser.close().catch(() => {});
        }
      }
    }
    return { plan, results, frameDir };
  });
}

// Width/height from a JPEG SOF marker, to confirm the draft really is 720x1280.
function jpegSize(buffer) {
  for (let offset = 2; offset < buffer.length - 9;) {
    if (buffer[offset] !== 0xff) return null;
    const marker = buffer[offset + 1];
    const length = buffer.readUInt16BE(offset + 2);
    if (marker >= 0xc0 && marker <= 0xc3) return { width: buffer.readUInt16BE(offset + 7), height: buffer.readUInt16BE(offset + 5) };
    offset += 2 + length;
  }
  return null;
}

// ---------- item 3: legibility ----------
async function legibilityCommand(options) {
  const frameDir = path.join(artifactsDir(), 'capture', 'frames');
  const method = options.method ?? 'beginFrame';
  if (!options.apply) return { mode: 'dry-run', frameDir, method, reference: 'png std', compares: ['png opt', 'jpeg80 std/opt', 'jpeg92 std/opt'], spaces: ['yuv444p', 'yuv420p (pipeline)'] };
  const files = await readdir(frameDir);
  const scenes = [...new Set(files.filter(file => file.endsWith('-crops.json')).map(file => file.split('-f')[0]))];
  const results = [];
  const jobs = [];
  for (const scene of scenes) {
    for (const frame of LEGIBILITY_FRAMES) {
      const crops = JSON.parse(await readFile(path.join(frameDir, scene + '-f' + frame + '-crops.json'), 'utf8'));
      const reference = path.join(frameDir, [scene, method, 'png', 'std', 'f' + frame].join('-') + '.png');
      if (!existsSync(reference)) continue;
      for (const format of FORMATS) {
        for (const opt of ['std', 'opt']) {
          if (format.id === 'png' && opt === 'std') continue;
          const file = path.join(frameDir, [scene, method, format.id, opt, 'f' + frame].join('-') + '.' + (format.format === 'png' ? 'png' : 'jpg'));
          if (!existsSync(file)) continue;
          const regions = [{ id: 'full', x: 0, y: 0, w: 1080, h: 1920 }, ...crops];
          for (const region of regions) {
            for (const space of ['yuv444p', 'yuv420p']) {
              jobs.push({ scene, frame, format: format.id, opt, region: region.id, space, file, reference, crop: region });
            }
          }
        }
      }
    }
  }
  // Small pool: each comparison is one short FFmpeg process.
  const queue = [...jobs];
  await Promise.all(Array.from({ length: 6 }, async () => {
    while (queue.length) {
      const job = queue.shift();
      const convert = 'crop=' + job.crop.w + ':' + job.crop.h + ':' + job.crop.x + ':' + job.crop.y + ',scale=out_color_matrix=bt709:out_range=tv,format=' + job.space;
      const result = await run('ffmpeg', ['-hide_banner', '-nostdin', '-i', job.file, '-i', job.reference, '-lavfi', '[0:v]' + convert + '[a];[1:v]' + convert + '[b];[a][b]ssim', '-f', 'null', '-'], { timeoutMs: 60_000 });
      try {
        const ssim = parseSsim(result.stderr);
        results.push({ scene: job.scene, frame: job.frame, format: job.format, opt: job.opt, region: job.region, space: job.space, ssim: ssim.All, y: ssim.Y, u: ssim.U, v: ssim.V, db: ssim.db });
      } catch (error) {
        results.push({ ...job, error: error.message });
      }
    }
  }));
  // Worst case per format over every text crop (legibility is limited by the worst text).
  const summary = {};
  for (const row of results.filter(row => !row.error)) {
    const key = row.scene + ' ' + row.format + ' ' + row.opt + ' ' + row.space;
    summary[key] ??= { full: [], text: [] };
    (row.region === 'full' ? summary[key].full : summary[key].text).push(row.ssim);
  }
  const table = Object.entries(summary).map(([key, value]) => ({
    key, fullMean: round(value.full.reduce((a, b) => a + b, 0) / value.full.length, 5),
    textMean: round(value.text.reduce((a, b) => a + b, 0) / value.text.length, 5), textMin: round(Math.min(...value.text), 5),
  })).sort((a, b) => a.key.localeCompare(b.key));
  const worst = results.filter(row => !row.error && row.region !== 'full').sort((a, b) => a.ssim - b.ssim).slice(0, 12);
  return { method, comparisons: results.length, errors: results.filter(row => row.error).length, table, worst };
}

// ---------- items 4 and 5: worker curve ----------
async function workersCommand(options) {
  const counts = list(options.counts, '1,3,4,5,6,8').map(Number);
  const scenes = list(options.scenes, 'typical,heavy');
  const flagName = options.flags ?? 'gpu';
  const method = options.method ?? 'beginFrame';
  const format = options.format ?? 'jpeg';
  const quality = int(options.quality, 92);
  const totals = { typical: int(options['typical-frames'], 600), heavy: int(options['heavy-frames'], 300) };
  const plan = { counts, scenes, flags: flagName, method, format, quality, optimizeForSpeed: !!options.optimize, totals };
  if (!options.apply) return { mode: 'dry-run', plan };
  return withLock('workers', async () => {
    const { labels } = await luidLabels();
    const dir = await outDir('workers');
    const results = [];
    for (const scene of scenes) {
      for (const count of counts) {
        const samplesFile = path.join(dir, 'samples-' + flagName + '-' + scene + '-' + count + '-' + Date.now() + '.jsonl');
        const sampler = startSampler(samplesFile);
        await new Promise(resolve => setTimeout(resolve, 1500));
        let outcome;
        try {
          outcome = await runWorkers({ count, scene, flags: await resolveFlags(flagName), method, format, quality, optimizeForSpeed: !!options.optimize, totalFrames: totals[scene] });
        } catch (error) {
          outcome = { error: error.message };
        }
        const samples = await sampler.stop();
        const resources = outcome.window ? summarizeWindow(samples, { ...outcome.window, luids: labels }) : null;
        results.push({ scene, count, ...outcome, resources });
        console.error(scene + ' x' + count + ' (' + flagName + '): ' + (outcome.aggregate?.summedFps ?? outcome.error) + ' fps somados, CPU ' + outcome.cpuPercent + '%');
        await new Promise(resolve => setTimeout(resolve, 3000));
      }
    }
    return { plan, luids: labels, results };
  });
}

// ---------- item 6: encoders ----------
async function makeReference({ scene, deviceScaleFactor, frames, file }) {
  const { browser } = await launch({ flags: flagSet('gpu'), beginFrame: true, deviceScaleFactor });
  const ffmpeg = spawn('ffmpeg', ['-hide_banner', '-nostdin', '-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'png', '-i', 'pipe:0',
    '-vf', COLOR_FILTER, '-c:v', 'ffv1', '-level', '3', '-threads', '8', file], { stdio: ['pipe', 'ignore', 'pipe'], windowsHide: true });
  let stderr = '';
  ffmpeg.stderr.on('data', chunk => { stderr += chunk; });
  const closed = new Promise(resolve => ffmpeg.once('close', resolve));
  try {
    const { session } = await openScene(browser, { scene, beginFrame: true, deviceScaleFactor });
    for (let frame = 0; frame < frames; frame++) {
      await evaluate(session, 'window.__clipforge.seek(' + (120 + frame) + ')');
      const { data } = await captureFrame(session, { method: 'beginFrame', format: 'png' });
      if (!data) throw new Error('Quadro sem imagem na referência: ' + frame);
      await new Promise((resolve, reject) => ffmpeg.stdin.write(Buffer.from(data, 'base64'), error => error ? reject(error) : resolve()));
    }
    ffmpeg.stdin.end();
    const code = await withTimeout(closed, 300_000, 'referência FFV1');
    if (code !== 0) throw new Error('FFV1 falhou: ' + stderr);
  } finally {
    if (ffmpeg.exitCode === null) killTree(ffmpeg.pid);
    await browser.close().catch(() => {});
  }
}

async function probe(file) {
  const result = await run('ffprobe', ['-v', 'error', '-show_entries', 'format=duration,size,bit_rate', '-of', 'json', file], { timeoutMs: 60_000 });
  return parseProbeFormat(result.stdout);
}

async function encodeOnce(reference, output, codecArgs, frames) {
  const result = await run('ffmpeg', encodeCommand(reference, output, codecArgs), { timeoutMs: 900_000 });
  if (result.code !== 0) throw new Error('Encode falhou: ' + result.stderr.trim().slice(-500));
  const info = await probe(output);
  return { wallMs: round(result.ms, 0), fps: round(frames / (result.ms / 1000), 1), mbps: round(info.bitRate / 1e6, 2), bytes: info.size };
}

async function quality(output, reference, { vmaf = true } = {}) {
  const out = {};
  const ssim = await run('ffmpeg', metricCommand(output, reference, 'ssim'), { timeoutMs: 600_000 });
  out.ssim = parseSsim(ssim.stderr).All;
  const psnr = await run('ffmpeg', metricCommand(output, reference, 'psnr'), { timeoutMs: 600_000 });
  out.psnr = parsePsnr(psnr.stderr).average;
  if (vmaf) {
    const result = await run('ffmpeg', metricCommand(output, reference, 'vmaf'), { timeoutMs: 1_200_000 });
    try { out.vmaf = round(parseVmaf(result.stderr), 2); } catch (error) { out.vmafError = result.stderr.trim().slice(-300); }
  }
  return out;
}

async function encodeCommandRun(options) {
  const scenes = list(options.scenes, 'typical,heavy');
  const frames = int(options.frames, 300);
  const loadWorkers = int(options['load-workers'], 5);
  const plan = { scenes, frames, loadWorkers, reference: 'FFV1 yuv420p BT.709 tv from beginFrame PNG', delivery: deliveryX264(), draftAmf: draftAmf(), draftX264: draftX264() };
  if (!options.apply) return { mode: 'dry-run', plan };
  return withLock('encode', async () => {
    const { labels } = await luidLabels();
    const tmp = path.join(os.tmpdir(), 'clipforge-f0-encode');
    await mkdir(tmp, { recursive: true });
    const dir = await outDir('encode');
    const results = [];
    try {
      for (const scene of scenes) {
        const refs = { delivery: path.join(tmp, scene + '-ref-1080.mkv'), draft: path.join(tmp, scene + '-ref-720.mkv') };
        await makeReference({ scene, deviceScaleFactor: 1, frames, file: refs.delivery });
        await makeReference({ scene, deviceScaleFactor: 2 / 3, frames, file: refs.draft });
        // Delivery bitrate sets the same-bitrate comparison.
        const jobs = [];
        const slow = path.join(tmp, scene + '-x264-slow-crf18.mp4');
        const slowIdle = await encodeOnce(refs.delivery, slow, deliveryX264(), frames);
        const deliveryBps = slowIdle.mbps * 1e6;
        jobs.push({ id: 'x264-slow-crf18 (entrega)', ref: 'delivery', args: deliveryX264(), file: slow, idle: slowIdle });
        jobs.push({ id: 'amf @ bitrate da entrega', ref: 'delivery', args: matchedBitrate('h264_amf', deliveryBps) });
        jobs.push({ id: 'x264-veryfast @ bitrate da entrega', ref: 'delivery', args: matchedBitrate('libx264', deliveryBps, 'veryfast') });
        jobs.push({ id: 'x264-slow @ bitrate da entrega (ABR)', ref: 'delivery', args: matchedBitrate('libx264', deliveryBps, 'slow') });
        jobs.push({ id: 'amf draft 14M/16M (720)', ref: 'draft', args: draftAmf() });
        jobs.push({ id: 'x264-veryfast-crf23 draft (720)', ref: 'draft', args: draftX264() });
        for (const job of jobs) {
          job.file ??= path.join(tmp, scene + '-' + job.id.replace(/[^a-z0-9]+/gi, '_') + '.mp4');
          job.idle ??= await encodeOnce(refs[job.ref], job.file, job.args, frames);
        }
        // Draft same-bitrate pair: x264 veryfast at the AMF draft's real bitrate.
        const amfDraft = jobs.find(job => job.id.startsWith('amf draft'));
        const matched = { id: 'x264-veryfast @ bitrate do amf draft (720)', ref: 'draft', args: matchedBitrate('libx264', amfDraft.idle.mbps * 1e6, 'veryfast') };
        matched.file = path.join(tmp, scene + '-x264vf-at-amf-draft.mp4');
        matched.idle = await encodeOnce(refs.draft, matched.file, matched.args, frames);
        jobs.push(matched);
        // Same encodes again while capture workers saturate CPU and GPU.
        const samplesFile = path.join(dir, 'samples-' + scene + '-' + Date.now() + '.jsonl');
        const sampler = startSampler(samplesFile);
        const loaded = await runWorkers({
          count: loadWorkers, scene: 'typical', flags: flagSet('gpu'), method: 'beginFrame', format: 'jpeg', quality: 92, optimizeForSpeed: true, loop: true,
          whileRunning: async () => {
            const timings = [];
            for (const job of jobs) {
              const loadedFile = job.file.replace(/\.mp4$/, '-load.mp4');
              const timing = await encodeOnce(refs[job.ref], loadedFile, job.args, frames);
              await rm(loadedFile, { force: true });
              timings.push({ id: job.id, ...timing });
            }
            return timings;
          },
        });
        const samples = await sampler.stop();
        for (const job of jobs) job.underLoad = loaded.during?.find(timing => timing.id === job.id) ?? null;
        for (const job of jobs) job.quality = await quality(job.file, refs[job.ref]);
        results.push({
          scene, frames, deliveryMbps: slowIdle.mbps,
          encoders: jobs.map(job => ({ id: job.id, args: job.args.join(' '), idle: job.idle, underLoad: job.underLoad, quality: job.quality })),
          load: { workers: loadWorkers, captureFps: loaded.aggregate?.summedFps, cpuPercent: loaded.cpuPercent, failures: loaded.failures, resources: summarizeWindow(samples, { ...loaded.window, luids: labels }) },
        });
        // Keep one small sample per encoder family; the rest is temporary.
        for (const job of jobs) if (job.id.includes('draft') && !job.id.startsWith('x264-veryfast @')) await copySmall(job.file, path.join(dir, scene + '-' + path.basename(job.file)));
      }
    } finally {
      await rm(tmp, { recursive: true, force: true });
    }
    return { plan, results };
  });
}

async function copySmall(from, to) {
  if (!existsSync(from)) return;
  if ((await stat(from)).size > 40 * 1048576) return;
  await writeFile(to, await readFile(from));
}

// ---------- item 7: AMF stability ----------
async function systemEvents(sinceIso) {
  const script = `$since = [DateTime]::Parse('${sinceIso}').ToLocalTime()
$events = Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since; Level = 1,2,3 } -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -match 'Display|amd|dxgkrnl|LiveKernel|Kernel-Power|WHEA' } |
  Select-Object -First 50 TimeCreated, Id, ProviderName, LevelDisplayName, @{n='Message';e={ ($_.Message -split [Environment]::NewLine)[0] }}
if ($events) { $events | ConvertTo-Json -Compress } else { '[]' }`;
  const text = (await powershell(script)).trim();
  const parsed = safeJson(text || '[]');
  return Array.isArray(parsed) ? parsed : [parsed];
}

async function stabilityCommand(options) {
  const minutes = Number(options.minutes ?? 10);
  const count = int(options.workers, 5);
  const draft = (options.profile ?? 'draft') === 'draft';
  const plan = { minutes, workers: count, scene: options.scene ?? 'typical', profile: draft ? 'draft 720x1280 (dsf 2/3)' : 'delivery 1080x1920',
    encoder: draftAmf(), chunkFrames: 300, watchdogStallMs: 60_000, capture: 'beginFrame jpeg92 optimizeForSpeed' };
  if (!options.apply) return { mode: 'dry-run', plan };
  return withLock('stability', async () => {
    const { labels } = await luidLabels();
    const dir = await outDir('stability');
    const tmp = path.join(os.tmpdir(), 'clipforge-f0-stability');
    await rm(tmp, { recursive: true, force: true });
    const since = new Date().toISOString();
    const samplesFile = path.join(dir, 'samples-' + Date.now() + '.jsonl');
    const sampler = startSampler(samplesFile);
    let outcome;
    try {
      outcome = await runWorkers({
        count, scene: plan.scene, flags: flagSet('gpu'), method: 'beginFrame', format: 'jpeg', quality: 92, optimizeForSpeed: true,
        deviceScaleFactor: draft ? 2 / 3 : 1, loop: true, durationMs: minutes * 60_000, stallMs: 60_000,
        encode: { args: draftAmf(), chunkFrames: 300, dir: tmp, keepChunks: 1 },
      });
    } catch (error) {
      outcome = { error: error.message };
    }
    const samples = await sampler.stop();
    // Every kept chunk must decode end to end (untrusted output: probe before trusting).
    const verified = [];
    for (const worker of outcome.perWorker ?? []) {
      for (const chunk of worker.kept ?? []) {
        const decode = await run('ffmpeg', ['-hide_banner', '-v', 'error', '-i', chunk.file, '-f', 'null', '-'], { timeoutMs: 120_000 });
        const info = await probe(chunk.file).catch(error => ({ error: error.message }));
        verified.push({ file: path.basename(chunk.file), size: chunk.size, partial: !!chunk.partial, decodeErrors: decode.stderr.trim().slice(0, 300), ...info });
      }
    }
    const sample = (outcome.perWorker ?? [])[0]?.kept?.[0]?.file;
    if (sample) await copySmall(sample, path.join(dir, 'sample-chunk.mp4'));
    await rm(tmp, { recursive: true, force: true });
    // Per-minute throughput from the sampler timeline is not available per frame,
    // so report the encode engine and 3D load over the run instead.
    return {
      plan, startedAt: since, ...outcome,
      resources: outcome.window ? summarizeWindow(samples, { ...outcome.window, luids: labels }) : null,
      minuteBuckets: minuteBuckets(samples, outcome.window, labels),
      verifiedChunks: verified,
      systemEvents: await systemEvents(since).catch(error => [{ error: error.message }]),
    };
  });
}

function minuteBuckets(samples, window, labels) {
  if (!window) return [];
  const buckets = [];
  for (let from = window.fromMs; from < window.toMs; from += 60_000) {
    const summary = summarizeWindow(samples, { fromMs: from, toMs: Math.min(window.toMs, from + 60_000), luids: labels });
    buckets.push({ minute: buckets.length + 1, rx3d: summary.gpu['rx.3D']?.mean ?? null, rxEncode: summary.gpu['rx.VideoCodec']?.mean ?? null, chromeMB: summary.chromeWorkingSetMaxMB, availableMinMB: summary.availableMinMB });
  }
  return buckets;
}

// ---------- main ----------
const COMMANDS = {
  inventory: async () => inventory(),
  gpu: gpuCommand,
  capture: captureCommand,
  legibility: legibilityCommand,
  workers: workersCommand,
  encode: encodeCommandRun,
  stability: stabilityCommand,
};

async function main(argv) {
  const options = parseArgs(argv);
  const handler = COMMANDS[options.command];
  if (!handler) throw new Error('Uso: node bench.mjs <' + Object.keys(COMMANDS).join('|') + '> [--apply] [opções]');
  const data = await handler(options);
  if (options.command === 'inventory' || !options.apply) {
    console.log(JSON.stringify(data, null, 2));
    if (options.command === 'inventory' && options.apply) await writeResult('inventory', data);
    return;
  }
  const label = options.flags ? options.command + '-' + options.flags : options.command;
  await writeResult(label, { options, ...data });
  console.log(JSON.stringify(data, null, 2).slice(0, 20000));
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.stack ?? error.message);
  process.exitCode = 1;
});
