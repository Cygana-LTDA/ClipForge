// Offline tests for the pure helpers of the F0 render benchmarks.
// No browser, GPU or FFmpeg is started.
//   node --test skills/clipforge-animation-benchmarks/tests/render/
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { COLOR_FILTER, TAG_FILTER, deliveryX264, draftAmf, draftX264, encodeCommand, matchedBitrate, metricCommand } from '../../scripts/render/lib/encoders.mjs';
import { parseProbeFormat, parseProgressBlocks, parsePsnr, parseSsim, parseVmaf } from '../../scripts/render/lib/ffmpeg-parse.mjs';
import { chromiumLuidArg, classifyRenderer, formatLuid, parseAdapters, parseEngineInstance, pickDiscrete } from '../../scripts/render/lib/gpu.mjs';
import { acquire, isStale, readHolder, release, tryAcquire } from '../../scripts/render/lib/lock.mjs';
import { splitFrameRange } from '../../scripts/render/lib/ranges.mjs';
import { normalizeEngine, parseSampleLines, summarizeWindow } from '../../scripts/render/lib/samples.mjs';
import { aggregateWorkers, cpuPercent, percentile, summarize } from '../../scripts/render/lib/stats.mjs';

// Captured from dxgi-adapters.ps1 on the desktop (2026-12-10).
const DXGI = '[{"index":0,"description":"AMD Radeon RX 9060 XT","vendorId":4098,"deviceId":30096,"dedicatedVideoMemory":8439103488,"sharedSystemMemory":8114036736,"luidHigh":0,"luidLow":85225,"flags":0},'
  + '{"index":1,"description":"AMD Radeon(TM) Graphics","vendorId":4098,"deviceId":5710,"dedicatedVideoMemory":509374464,"sharedSystemMemory":8114036736,"luidHigh":0,"luidLow":93903,"flags":0},'
  + '{"index":2,"description":"Microsoft Basic Render Driver","vendorId":5140,"deviceId":140,"dedicatedVideoMemory":0,"sharedSystemMemory":8114036736,"luidHigh":0,"luidLow":93828,"flags":2}]';

test('summarize uses nearest-rank percentiles and ignores non-finite samples', () => {
  const stats = summarize([10, 20, 30, 40, NaN, 50, 60, 70, 80, 90, 100]);
  assert.equal(stats.n, 10);
  assert.equal(stats.mean, 55);
  assert.equal(stats.median, 50);
  assert.equal(stats.p95, 100);
  assert.equal(stats.min, 10);
  assert.equal(stats.max, 100);
  assert.deepEqual(summarize([]), { n: 0, mean: null, median: null, p95: null, min: null, max: null, stdev: null });
  assert.equal(percentile([1, 2, 3], 0), 1);
});

test('aggregateWorkers measures wall time from first start to last end', () => {
  const result = aggregateWorkers([
    { frames: 100, startMs: 1000, endMs: 11000 },
    { frames: 100, startMs: 1000, endMs: 21000 },
  ]);
  assert.equal(result.frames, 200);
  assert.equal(result.wallMs, 20000);
  assert.equal(result.summedFps, 10);
  assert.deepEqual(result.perWorkerFps, [10, 5]);
  assert.throws(() => aggregateWorkers([]));
});

test('cpuPercent computes busy share across all cores', () => {
  const before = [{ times: { user: 0, nice: 0, sys: 0, irq: 0, idle: 0 } }, { times: { user: 0, nice: 0, sys: 0, irq: 0, idle: 0 } }];
  const after = [{ times: { user: 50, nice: 0, sys: 0, irq: 0, idle: 50 } }, { times: { user: 0, nice: 0, sys: 0, irq: 0, idle: 100 } }];
  assert.equal(cpuPercent(before, after), 25);
});

test('splitFrameRange covers every frame once with contiguous ranges', () => {
  for (const [total, workers] of [[600, 1], [600, 7], [300, 8], [5, 8], [0, 3]]) {
    const ranges = splitFrameRange(total, workers);
    let expected = 0;
    for (const range of ranges) {
      assert.equal(range.start, expected);
      expected = range.end;
    }
    assert.equal(expected, total);
    const sizes = ranges.map(range => range.end - range.start);
    assert.ok(Math.max(...sizes) - Math.min(...sizes) <= 1);
  }
  assert.equal(splitFrameRange(5, 8).length, 5);
  assert.throws(() => splitFrameRange(10, 0));
  assert.throws(() => splitFrameRange(1.5, 2));
});

test('parseAdapters reads DXGI output and flags the software adapter', () => {
  const adapters = parseAdapters('﻿' + DXGI + '\r\n');
  assert.equal(adapters.length, 3);
  assert.equal(adapters[0].luid, '0x00000000_0x00014CE9');
  assert.equal(adapters[2].software, true);
  assert.equal(pickDiscrete(adapters).description, 'AMD Radeon RX 9060 XT');
  assert.equal(pickDiscrete(adapters, 'Radeon(TM)').description, 'AMD Radeon(TM) Graphics');
  assert.throws(() => parseAdapters('[{"description":"x"}]'), /vendorId/);
});

test('chromiumLuidArg is decimal HighPart,LowPart (hex is rejected by Chromium)', () => {
  const [rx, igpu] = parseAdapters(DXGI);
  assert.equal(chromiumLuidArg(rx), '--use-adapter-luid=0,85225');
  assert.equal(chromiumLuidArg(igpu), '--use-adapter-luid=0,93903');
  assert.equal(chromiumLuidArg({ luidHigh: -1, luidLow: 4294967295 }), '--use-adapter-luid=-1,4294967295');
  assert.equal(formatLuid(-1, 1), '0xFFFFFFFF_0x00000001');
});

test('parseEngineInstance extracts LUID and engine type from counter instances', () => {
  assert.deepEqual(parseEngineInstance('pid_10048_luid_0x00000000_0x00014ce9_phys_0_eng_0_engtype_3D'), { luid: '0x00000000_0x00014CE9', engine: '3D' });
  assert.deepEqual(parseEngineInstance('pid_1_luid_0x00000000_0x00016ecf_phys_0_eng_12_engtype_VideoEncode'), { luid: '0x00000000_0x00016ECF', engine: 'VideoEncode' });
  assert.equal(parseEngineInstance('_Total'), null);
});

test('classifyRenderer separates the RX, WARP and SwiftShader', () => {
  assert.deepEqual(classifyRenderer('ANGLE (AMD, AMD Radeon RX 9060 XT (0x00007590) Direct3D11 vs_5_0 ps_5_0, D3D11)'), { backend: 'd3d11', deviceId: 0x7590 });
  assert.equal(classifyRenderer('ANGLE (Microsoft, Microsoft Basic Render Driver (0x0000008C) Direct3D11 vs_5_0 ps_5_0, D3D11)').backend, 'warp');
  assert.equal(classifyRenderer('ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)').backend, 'swiftshader');
  assert.equal(classifyRenderer(undefined).backend, 'unknown');
});

test('parseSsim reads the summary line and refuses a missing one', () => {
  const stderr = 'frame=1\n[Parsed_ssim_2 @ 000001] SSIM Y:0.995432 (23.403000) U:0.998100 (27.212000) V:0.997000 (25.228000) All:0.996000 (23.979000)\n';
  assert.deepEqual(parseSsim(stderr), { Y: 0.995432, U: 0.9981, V: 0.997, All: 0.996, db: 23.979 });
  assert.equal(parseSsim('[x] SSIM R:1.000000 (inf) G:1.000000 (inf) B:1.000000 (inf) All:1.000000 (inf)').db, Infinity);
  assert.throws(() => parseSsim('Conversion failed!'), /SSIM/);
});

test('parsePsnr and parseVmaf read summaries and refuse missing output', () => {
  assert.deepEqual(parsePsnr('[Parsed_psnr_0 @ 0] PSNR y:45.10 u:48.20 v:48.10 average:46.00 min:44.10 max:48.00'), { y: 45.1, u: 48.2, v: 48.1, average: 46, min: 44.1, max: 48 });
  assert.equal(parsePsnr('[p] PSNR y:inf u:inf v:inf average:inf min:inf max:inf').average, Infinity);
  assert.throws(() => parsePsnr(''), /PSNR/);
  assert.equal(parseVmaf('[Parsed_libvmaf_0 @ 0] VMAF score: 96.123456\n'), 96.123456);
  assert.throws(() => parseVmaf('error'), /VMAF/);
});

test('parseProgressBlocks and parseProbeFormat', () => {
  const blocks = parseProgressBlocks('frame=10\nfps=55.5\nout_time_us=333333\nspeed=1.85x\nprogress=continue\nframe=300\nfps=60.1\nspeed=2x\nprogress=end\n');
  assert.equal(blocks.length, 2);
  assert.deepEqual(blocks[1], { frame: 300, fps: 60.1, outTimeUs: null, speed: 2, done: true });
  assert.deepEqual(parseProbeFormat('{"format":{"duration":"10.000000","size":"12500000","bit_rate":"10000000"}}'), { duration: 10, size: 12500000, bitRate: 10000000 });
  assert.equal(parseProbeFormat('{"format":{"duration":"10","size":"1250000"}}').bitRate, 1000000);
  assert.throws(() => parseProbeFormat('{"format":{}}'));
});

test('encoder argument builders follow §6.11', () => {
  const delivery = deliveryX264().join(' ');
  for (const part of ['-preset slow', '-crf 18', '-maxrate 16M', '-bufsize 32M', '-g 30', '-keyint_min 30', '-sc_threshold 0', '-bf 2']) assert.ok(delivery.includes(part), part);
  assert.ok(draftAmf().join(' ').includes('-c:v h264_amf -usage transcoding -quality quality -rc vbr_peak -b:v 14M -maxrate 16M'));
  assert.ok(draftX264().join(' ').includes('-preset veryfast -crf 23'));
  assert.ok(matchedBitrate('h264_amf', 10e6).join(' ').includes('-b:v 10000000 -maxrate 15000000 -bufsize 20000000'));
  assert.ok(matchedBitrate('libx264', 10e6, 'slow').join(' ').includes('-preset slow -b:v 10000000'));
  assert.throws(() => matchedBitrate('hevc_amf', 1));
  const command = encodeCommand('in.mkv', 'out.mp4', draftX264());
  assert.equal(command.at(-1), 'out.mp4');
  assert.ok(command.join(' ').includes('-colorspace bt709 -color_primaries bt709 -color_trc bt709'));
  // Colour tags must be stamped on the frames too (FFmpeg 9 ignores the CLI tags alone).
  assert.equal(command[command.indexOf('-vf') + 1], 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv');
  assert.ok(COLOR_FILTER.endsWith(TAG_FILTER));
  // Metrics pair frames by index on a common time base.
  const vmaf = metricCommand('a.mp4', 'b.mkv', 'vmaf');
  assert.equal(vmaf[vmaf.indexOf('-lavfi') + 1], '[0:v]settb=1/30,setpts=N[d];[1:v]settb=1/30,setpts=N[r];[d][r]libvmaf=n_threads=6');
  assert.equal(vmaf[vmaf.indexOf('-i') + 1], 'a.mp4');
  assert.throws(() => metricCommand('a', 'b', 'butteraugli'));
});

test('sampler lines aggregate per adapter inside the window only', () => {
  const lines = [
    '﻿{"t":1000,"engines":{"0x00000000_0x00014CE9|3D":40,"0x00000000_0x00016ECF|3D":5},"vramBytes":{"0x00000000_0x00014CE9":1048576000},"availableMb":9000,"chrome":{"workingSet":524288000},"ffmpeg":{"workingSet":0}}',
    '{"t":2000,"engines":{"0x00000000_0x00014CE9|3d":60,"0x00000000_0x00014CE9|VideoEncode":30},"availableMb":8000,"chrome":{"workingSet":1048576000},"ffmpeg":{"workingSet":104857600}}',
    '{"t":9000,"engines":{"0x00000000_0x00014CE9|3D":100},"availableMb":100}',
    '{"t":3000,"engines":',
  ].join('\n');
  const samples = parseSampleLines(lines);
  assert.equal(samples.length, 3);
  const summary = summarizeWindow(samples, { fromMs: 0, toMs: 5000, luids: { rx: '0x00000000_0x00014CE9', igpu: '0x00000000_0x00016ECF' } });
  assert.equal(summary.samples, 2);
  assert.deepEqual(summary.gpu['rx.3D'], { mean: 50, max: 60 });
  assert.deepEqual(summary.gpu['rx.VideoCodec'], { mean: 15, max: 30 });
  assert.deepEqual(summary.gpu['igpu.3D'], { mean: 2.5, max: 5 });
  assert.equal(summary.gpu['rx.vramMaxMB'], 1000);
  assert.equal(summary.chromeWorkingSetMaxMB, 1000);
  assert.equal(summary.ffmpegWorkingSetMaxMB, 100);
  assert.equal(summary.availableMinMB, 8000);
  // AMD names the encoder "video codec engine"; it is grouped with VideoEncode.
  assert.equal(normalizeEngine('video codec engine'), 'VideoCodec');
  assert.equal(normalizeEngine('VideoEncode'), 'VideoCodec');
  assert.equal(normalizeEngine('3d'), '3D');
  assert.equal(normalizeEngine('Compute 0'), 'compute0');
});

test('lock: the lock of an owner that is gone does not block', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-lock-'));
  const lock = path.join(dir, 'heavy-measure.lock');
  try {
    const gone = spawnSync(process.execPath, ['-e', '']).pid;
    await writeFile(lock, JSON.stringify({ owner: 'voice', pid: gone, startedAt: new Date().toISOString() }));
    const events = [];
    await acquire(lock, 'render', { timeoutMs: 0, log: event => events.push(event.event) });
    assert.deepEqual(events, ['reclaimed']);
    assert.equal((await readHolder(lock)).owner, 'render');
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('lock: the measurement around this process is not waited for', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-lock-'));
  const lock = path.join(dir, 'heavy-measure.lock');
  const before = process.env.CLIPFORGE_HEAVY_MEASURE_HELD;
  try {
    const held = await tryAcquire(lock, 'scheduler-measure');
    delete process.env.CLIPFORGE_HEAVY_MEASURE_HELD;
    await assert.rejects(acquire(lock, 'render', { timeoutMs: 0 }), { code: 'LOCK_TIMEOUT' });
    process.env.CLIPFORGE_HEAVY_MEASURE_HELD = String(held.record.pid);
    const events = [];
    await acquire(lock, 'render', { timeoutMs: 0, log: event => events.push(event.event) });
    assert.deepEqual(events, ['covered']);
    assert.equal(await release(lock, 'render'), false);
    assert.equal((await readHolder(lock)).owner, 'scheduler-measure');
  } finally {
    if (before === undefined) delete process.env.CLIPFORGE_HEAVY_MEASURE_HELD;
    else process.env.CLIPFORGE_HEAVY_MEASURE_HELD = before;
    await rm(dir, { recursive: true, force: true });
  }
});

test('lock: inside a turn of the machine it refuses instead of waiting', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-lock-'));
  const lock = path.join(dir, 'heavy-measure.lock');
  const options = { env: { CLIPFORGE_SCHEDULER_HELD: 'x.ticket' }, sleep: async () => assert.fail('waited inside the turn') };
  try {
    await tryAcquire(lock, 'voice');
    await assert.rejects(acquire(lock, 'render', options), { code: 'LOCK_INSIDE_TURN', message: /voice.*já tem uma vez/ });
    await release(lock, 'voice');
    assert.equal((await acquire(lock, 'render', options)).owner, 'render');       // a free lock is no impasse
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});

test('lock: exclusive create, owner-only release, stale detection, waiting', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-lock-'));
  const lock = path.join(dir, 'nested', 'heavy-measure.lock');
  try {
    const first = await tryAcquire(lock, 'render', Date.parse('2026-12-10T10:00:00Z'));
    assert.equal(first.acquired, true);
    const second = await tryAcquire(lock, 'voice');
    assert.equal(second.acquired, false);
    assert.equal(second.holder.owner, 'render');
    assert.equal(isStale(second.holder, Date.parse('2026-12-10T12:59:00Z')), false);
    assert.equal(isStale(second.holder, Date.parse('2026-12-10T13:01:00Z')), true);
    // Someone else's lock is never released by us.
    assert.equal(await release(lock, 'voice'), false);
    assert.equal(await release(lock, 'render', process.pid + 1), false);
    assert.ok(await readHolder(lock));

    // acquire() polls until the holder releases; a stale holder is reported once and kept.
    const events = [];
    let sleeps = 0;
    const record = await acquire(lock, 'voice', {
      pollMs: 1, env: {},
      now: () => Date.parse('2026-12-10T14:00:00Z'),
      log: event => events.push(event.event),
      sleep: async () => { sleeps++; if (sleeps === 2) await release(lock, 'render'); },
    });
    assert.equal(record.owner, 'voice');
    assert.deepEqual(events, ['stale', 'waiting']);
    assert.equal(JSON.parse(await readFile(lock, 'utf8')).owner, 'voice');
    assert.equal(await release(lock, 'voice'), true);
    assert.equal(await readHolder(lock), null);

    // Timeout leaves the foreign lock in place.
    await writeFile(lock, 'not json');
    await assert.rejects(acquire(lock, 'render', { pollMs: 1, timeoutMs: 0, sleep: async () => {} }), error => error.code === 'LOCK_TIMEOUT');
    const half = await readHolder(lock);
    assert.deepEqual([half.owner, half.unreadable, isStale(half)], ['unknown', true, false]);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
