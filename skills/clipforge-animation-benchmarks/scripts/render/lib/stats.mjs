// Pure aggregation helpers shared by the benchmark scripts. No I/O.

// Summary of a list of samples (ms per frame, fps, ...). Percentiles use the
// nearest-rank method so a summary never reports a value that was not measured.
export function summarize(samples) {
  const values = samples.filter(Number.isFinite);
  if (values.length === 0) return { n: 0, mean: null, median: null, p95: null, min: null, max: null, stdev: null };
  const sorted = [...values].sort((a, b) => a - b);
  const mean = values.reduce((sum, value) => sum + value, 0) / values.length;
  const variance = values.length > 1 ? values.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (values.length - 1) : 0;
  return {
    n: values.length,
    mean: round(mean),
    median: round(percentile(sorted, 50)),
    p95: round(percentile(sorted, 95)),
    min: round(sorted[0]),
    max: round(sorted[sorted.length - 1]),
    stdev: round(Math.sqrt(variance)),
  };
}

export function percentile(sorted, p) {
  if (sorted.length === 0) return null;
  if (p <= 0) return sorted[0];
  const rank = Math.ceil((p / 100) * sorted.length);
  return sorted[Math.min(sorted.length, rank) - 1];
}

export function round(value, digits = 3) {
  if (!Number.isFinite(value)) return null;
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

// Summed throughput of parallel workers. The wall time is the span from the
// first worker start to the last worker end, not the sum of worker times, so a
// straggler lowers the result exactly as it would delay a real render.
export function aggregateWorkers(results) {
  if (results.length === 0) throw new Error('Nenhum worker para agregar.');
  const start = Math.min(...results.map(result => result.startMs));
  const end = Math.max(...results.map(result => result.endMs));
  const frames = results.reduce((sum, result) => sum + result.frames, 0);
  const wallMs = end - start;
  const perWorkerFps = results.map(result => round(result.frames / ((result.endMs - result.startMs) / 1000), 2));
  return { workers: results.length, frames, wallMs: round(wallMs, 1), summedFps: round(frames / (wallMs / 1000), 2), perWorkerFps };
}

// CPU utilisation between two os.cpus() snapshots, 0-100 over all logical cores.
export function cpuPercent(before, after) {
  let idle = 0;
  let total = 0;
  for (let index = 0; index < Math.min(before.length, after.length); index++) {
    const a = before[index].times;
    const b = after[index].times;
    const busy = (b.user - a.user) + (b.nice - a.nice) + (b.sys - a.sys) + (b.irq - a.irq);
    const idleDelta = b.idle - a.idle;
    idle += idleDelta;
    total += busy + idleDelta;
  }
  return total > 0 ? round(100 * (1 - idle / total), 1) : null;
}
