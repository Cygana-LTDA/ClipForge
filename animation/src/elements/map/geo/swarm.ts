/**
 * Seeded placement of a sprite swarm (data.sprite-swarm): N copies of an icon
 * filling a pixel region (a projected country or a rectangle).
 *
 * Algorithm (pure, deterministic, no frame input):
 * 1. a hexagonal grid with the largest spacing s that still puts at least N
 *    cell centers inside the region (shrink from sqrt(area / N), then
 *    bisect); the grid packs evenly, which reads as "the territory is full",
 *    unlike rejection sampling that leaves clumps and gaps;
 * 2. each center jitters by up to `jitter` × s, from random(seed) per cell, and
 *    the jittered point must still be inside the region;
 * 3. when more than N centers fit, the extra ones are dropped by seeded rank,
 *    so the leftover gaps are spread instead of all on one edge;
 * 4. points are returned in appearance order: `sweep` fills from the bottom
 *    up (like pouring into a container), `random` in seeded order.
 *
 * The sprites shown at a frame are a prefix of this list, so frame k never
 * depends on frames rendered before it.
 */

import { random } from '../../../time/random.ts';
import { pointInRings, ringsBounds, type Box } from './projection.ts';
import type { Position } from 'd3-geo';

import type { SwarmOrder } from './swarm-orders.ts';

export { SWARM_ORDERS, type SwarmOrder } from './swarm-orders.ts';

export interface SwarmPoint {
  x: number;
  y: number;
}

export interface SwarmLayout {
  points: SwarmPoint[];
  /** Grid spacing in px: an icon of this size touches its neighbors. */
  spacing: number;
}

export interface SwarmInput {
  rings: readonly Position[][];
  count: number;
  seed: string;
  order: SwarmOrder;
  /** 0..0.5 of the spacing. */
  jitter: number;
}

const SHRINK = 0.96;
const MAX_STEPS = 200;
const BISECT_STEPS = 12;

/** Area of pixel rings under the even-odd rule (64 × 64 sample grid). */
function evenOddAreaEstimate(rings: readonly Position[][], bounds: Box): number {
  // Grid estimate: robust to ring orientation and to holes drawn as separate rings.
  const steps = 64;
  const w = (bounds.right - bounds.left) / steps;
  const h = (bounds.bottom - bounds.top) / steps;
  let inside = 0;
  for (let i = 0; i < steps; i++) {
    for (let j = 0; j < steps; j++) {
      if (pointInRings(bounds.left + (i + 0.5) * w, bounds.top + (j + 0.5) * h, rings)) inside++;
    }
  }
  return inside * w * h;
}

function hexCenters(bounds: Box, spacing: number, rings: readonly Position[][]): SwarmPoint[] {
  const rowHeight = spacing * Math.sqrt(3) / 2;
  const out: SwarmPoint[] = [];
  let row = 0;
  for (let y = bounds.top + rowHeight / 2; y < bounds.bottom; y += rowHeight, row++) {
    const offset = row % 2 === 0 ? spacing / 2 : spacing;
    for (let x = bounds.left + offset - spacing / 2; x < bounds.right; x += spacing) {
      if (pointInRings(x, y, rings)) out.push({ x, y });
    }
  }
  return out;
}

/** Rings of a rectangle (for a swarm without a country). */
export function boxRings(box: Box): Position[][] {
  return [[[box.left, box.top], [box.right, box.top], [box.right, box.bottom], [box.left, box.bottom]]];
}

export function swarmLayout({ rings, count, seed, order, jitter }: SwarmInput): SwarmLayout {
  if (!Number.isInteger(count) || count < 1) throw new RangeError(`swarm: count inteiro ≥ 1 esperado (veio ${count})`);
  const bounds = ringsBounds(rings);
  if (!(bounds.right > bounds.left && bounds.bottom > bounds.top)) return { points: [], spacing: 0 };
  const area = evenOddAreaEstimate(rings, bounds);
  // Largest spacing that still fits `count` centers: shrink until enough fit,
  // then bisect between the last spacing that did not fit and the first that
  // did, so the leftover cells (dropped below) are as few as possible.
  // Start above the hex packing estimate (cell area = s² × √3 / 2), so the loop starts with too few.
  let fits = Math.sqrt(Math.max(area, 1) / count) * 1.3;
  let centers = hexCenters(bounds, fits, rings);
  let tooBig = fits;
  for (let step = 0; centers.length < count && step < MAX_STEPS; step++) {
    tooBig = fits;
    fits *= SHRINK;
    centers = hexCenters(bounds, fits, rings);
  }
  if (tooBig > fits) {
    for (let i = 0; i < BISECT_STEPS; i++) {
      const middle = (fits + tooBig) / 2;
      const candidate = hexCenters(bounds, middle, rings);
      if (candidate.length >= count) {
        fits = middle;
        centers = candidate;
      } else {
        tooBig = middle;
      }
    }
  }
  const spacing = fits;
  const amplitude = Math.min(Math.max(jitter, 0), 0.5) * spacing;
  const jittered = centers.map((c, i) => {
    const x = c.x + (random(`${seed}:jx:${i}`) * 2 - 1) * amplitude;
    const y = c.y + (random(`${seed}:jy:${i}`) * 2 - 1) * amplitude;
    return pointInRings(x, y, rings) ? { x, y } : c;
  });
  // Keep `count` points: the highest seeded ranks survive.
  const ranked = jittered.map((p, i) => ({ p, i, rank: random(`${seed}:keep:${i}`) }));
  ranked.sort((a, b) => b.rank - a.rank || a.i - b.i);
  const kept = ranked.slice(0, count).sort((a, b) => a.i - b.i);
  if (order === 'random') {
    kept.sort((a, b) => random(`${seed}:order:${a.i}`) - random(`${seed}:order:${b.i}`) || a.i - b.i);
  } else {
    // Bottom row first, left to right inside a row (rows are 1/2 spacing apart at least).
    kept.sort((a, b) => b.p.y - a.p.y || a.p.x - b.p.x);
  }
  return { points: kept.map((k) => k.p), spacing };
}
