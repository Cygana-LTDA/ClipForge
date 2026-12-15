// Splits [0, total) into `workers` contiguous, non-overlapping frame ranges.
// Contiguous ranges mirror the planned renderer (§6.6 "Chunks"): each worker
// owns one closed-GOP chunk that FFmpeg concatenates later. Earlier ranges get
// the remainder, so sizes differ by at most one frame.
export function splitFrameRange(total, workers) {
  if (!Number.isInteger(total) || total < 0) throw new Error('total precisa ser inteiro >= 0: ' + total);
  if (!Number.isInteger(workers) || workers < 1) throw new Error('workers precisa ser inteiro >= 1: ' + workers);
  const count = Math.min(workers, Math.max(total, 1));
  const base = Math.floor(total / count);
  const extra = total % count;
  const ranges = [];
  let start = 0;
  for (let index = 0; index < count; index++) {
    const size = base + (index < extra ? 1 : 0);
    ranges.push({ index, start, end: start + size });
    start += size;
  }
  return ranges;
}
