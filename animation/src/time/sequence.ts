/**
 * Timeline layout helpers. All pure: they turn durations into frame offsets,
 * so a template can say "item i starts at frame X" without keeping state.
 */

export interface TimelineSlot {
  index: number;
  /** First frame of the slot, inclusive. */
  from: number;
  durationInFrames: number;
  /** End frame, exclusive (`from + durationInFrames`). */
  to: number;
}

export interface SequenceOptions {
  /** Frame of the first slot. Default 0. */
  offset?: number;
  /** Frames between consecutive slots; negative values overlap them. Default 0. */
  gap?: number;
}

/** Lays durations out back to back: slot i starts where slot i-1 ended (+ gap). */
export function sequence(durations: readonly number[], options: SequenceOptions = {}): TimelineSlot[] {
  const gap = options.gap ?? 0;
  let cursor = options.offset ?? 0;
  return durations.map((durationInFrames, index) => {
    if (!Number.isInteger(durationInFrames) || durationInFrames < 0) {
      throw new RangeError(`sequence: duration ${index} must be a non-negative integer frame count`);
    }
    const slot = { index, from: cursor, durationInFrames, to: cursor + durationInFrames };
    cursor = slot.to + gap;
    return slot;
  });
}

/** Index of the slot active at `frame`, or -1. */
export function activeSlot(slots: readonly TimelineSlot[], frame: number): number {
  for (const slot of slots) {
    if (frame >= slot.from && frame < slot.to) return slot.index;
  }
  return -1;
}

export type StaggerOrder = 'forward' | 'reverse' | 'center' | 'edges';

export interface StaggerOptions {
  /** Frames between consecutive starts. */
  each: number;
  /** Frame of the first start. Default 0. */
  from?: number;
  /** Which item starts first. Default `forward`. */
  order?: StaggerOrder;
}

/** Start frame of each of `count` items, staggered by `each` frames. */
export function stagger(count: number, options: StaggerOptions): number[] {
  if (!Number.isInteger(count) || count < 0) throw new RangeError('stagger: count must be a non-negative integer');
  const base = options.from ?? 0;
  const order = options.order ?? 'forward';
  const center = (count - 1) / 2;
  const rank = (i: number): number => {
    switch (order) {
      case 'forward':
        return i;
      case 'reverse':
        return count - 1 - i;
      case 'center':
        return Math.abs(i - center);
      case 'edges':
        return center - Math.abs(i - center);
    }
  };
  return Array.from({ length: count }, (_, i) => base + rank(i) * options.each);
}

/** True when `frame` is inside [from, from + duration). */
export function isActive(frame: number, from: number, duration: number): boolean {
  return frame >= from && frame < from + duration;
}
