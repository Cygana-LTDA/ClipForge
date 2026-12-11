/**
 * Split of a perItem scene among its metrics (pure). The scene duration D is
 * divided as evenly as integers allow: metric k covers
 * [floor(k·D/n), floor((k+1)·D/n)). With the perItem rule (n × 60 … n × 180)
 * every metric gets 60–180 frames, give or take one.
 */

export interface MetricSlot {
  index: number;
  from: number;
  durationInFrames: number;
}

export function metricSlots(count: number, durationInFrames: number): MetricSlot[] {
  const slots: MetricSlot[] = [];
  for (let k = 0; k < count; k++) {
    const from = Math.floor((k * durationInFrames) / count);
    const to = Math.floor(((k + 1) * durationInFrames) / count);
    slots.push({ index: k, from, durationInFrames: to - from });
  }
  return slots;
}

/** Slot containing `frame` (clamped to the first/last slot outside the scene). */
export function slotAt(slots: readonly MetricSlot[], frame: number): MetricSlot {
  for (const slot of slots) {
    if (frame < slot.from + slot.durationInFrames) return slot;
  }
  return slots[slots.length - 1];
}
