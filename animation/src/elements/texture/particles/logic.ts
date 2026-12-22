/** Particles in closed form (pure): the place of each one comes from the frame and the seed, never from the frame before. */
import { random } from '../../../time/random.ts';

export interface Particle {
  x: number;
  y: number;
  r: number;
}

export interface ParticleField {
  count: number;
  seed: number;
  x: number;
  y: number;
  radius: number;
  reach: number;
  life: number;
  size: number;
}

export const CLEAR_FRAMES = 12;

/** Specks on screen at a frame. `clearAt`: from then on none is born, and the ones in the air leave faster. */
export function particlesAt(field: ParticleField, frame: number, clearAt = Infinity): Particle[] {
  const cleared = Math.max(0, frame - clearAt) / CLEAR_FRAMES;
  if (cleared >= 1) return [];
  const born = Math.min(frame, clearAt);
  return Array.from({ length: field.count }, (_, i) => {
    const draw = (what: string, lap = 0) => random(`particle:${field.seed}:${i}:${lap}:${what}`);
    // Each one has its own pace; on frame 0 the air is already full.
    const life = field.life * (0.7 + 0.6 * draw('life'));
    const age = born / life + draw('phase');
    const lap = Math.floor(age);
    const t = age - lap;
    const angle = draw('angle', lap) * Math.PI * 2;
    const from = Math.sqrt(draw('from', lap)) * field.radius;
    const along = from + field.reach * (t + cleared * 0.6) * (0.5 + 0.5 * draw('reach', lap));
    // It grows as it leaves and shrinks before it dies: size instead of opacity, so that the edge stays crisp.
    const grown = Math.min(1, t / 0.15, (1 - t) / 0.35) * (1 - cleared);
    return { x: field.x + Math.cos(angle) * along, y: field.y + Math.sin(angle) * along, r: (field.size / 2) * (0.35 + 0.65 * draw('size', lap)) * grown };
  }).filter((particle) => particle.r >= 0.5);
}
