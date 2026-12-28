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

/** Distance from a point to the nearest side of the rings, px. */
function borderDistance({ x, y }: SwarmPoint, rings: readonly Position[][]): number {
  let nearest = Infinity;
  for (const ring of rings) {
    for (let i = 0; i < ring.length; i++) {
      const [ax, ay] = ring[i];
      const [bx, by] = ring[(i + 1) % ring.length];
      const [dx, dy] = [bx - ax, by - ay];
      const length = dx * dx + dy * dy;
      const t = length === 0 ? 0 : Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length));
      nearest = Math.min(nearest, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
  }
  return nearest;
}

/** Rings of a rectangle (for a swarm without a country). */
export function boxRings(box: Box): Position[][] {
  return [[[box.left, box.top], [box.right, box.top], [box.right, box.bottom], [box.left, box.bottom]]];
}

/**
 * A box filled with no hole: every row takes the same number of cells, one more or one less when they do not divide,
 * and each row spreads over the whole width. Same order as swarmLayout().
 */
export function boxLayout(box: Box, { count, seed, order, jitter }: Omit<SwarmInput, 'rings'>): SwarmLayout {
  if (!Number.isInteger(count) || count < 1) throw new RangeError(`swarm: count inteiro ≥ 1 esperado (veio ${count})`);
  const width = box.right - box.left;
  const height = box.bottom - box.top;
  if (!(width > 0 && height > 0)) return { points: [], spacing: 0 };
  let rows = 1;
  let spacing = 0;
  for (let candidate = 1; candidate <= count; candidate++) {
    const fits = Math.min(height / candidate, width / Math.ceil(count / candidate));
    if (fits > spacing) [rows, spacing] = [candidate, fits];
  }
  const amplitude = Math.min(Math.max(jitter, 0), 0.5) * spacing;
  const points: SwarmPoint[] = [];
  // Bottom row first, left to right: the order of `sweep`.
  for (let row = rows - 1; row >= 0; row--) {
    // The rows with one more are spread among the others.
    const cells = Math.floor(((row + 1) * count) / rows) - Math.floor((row * count) / rows);
    for (let cell = 0; cell < cells; cell++) {
      const i = points.length;
      points.push({
        x: box.left + ((cell + 0.5) * width) / cells + (random(`${seed}:jx:${i}`) * 2 - 1) * amplitude,
        y: box.top + ((row + 0.5) * height) / rows + (random(`${seed}:jy:${i}`) * 2 - 1) * amplitude,
      });
    }
  }
  if (order === 'random') {
    const ranked = points.map((point, i) => ({ point, i, rank: random(`${seed}:order:${i}`) })).sort((a, b) => a.rank - b.rank || a.i - b.i);
    return { points: ranked.map(({ point }) => point), spacing };
  }
  return { points, spacing };
}

/** `edges`: what does not fit leaves from the border of the area, so there is no hole inside it. */
export function swarmLayout({ rings, count, seed, order, jitter }: SwarmInput, edges = false): SwarmLayout {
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
  // Keep `count` points: the highest ranks survive, seeded or the farthest from the border.
  const ranked = jittered.map((p, i) => ({ p, i, rank: edges ? borderDistance(centers[i], rings) : random(`${seed}:keep:${i}`) }));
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
