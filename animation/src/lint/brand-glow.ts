/**
 * The light `texture.brand-ground` draws by itself when its glow is the one of the kit, or less than it: the bands it makes
 * are of a ground the brand chose, not something the document did (docs/index.html#animacao-lint). The numbers repeat
 * BrandGround.tsx, whose version 1 is published and does not change.
 */
import { findBrand } from '../brand/index.ts';
import { resolveSurface } from '../brand/surfaces.ts';
import type { ResolvedComposition, ResolvedScene } from '../composition/types.ts';
import { glowCenter, TOP_LIGHT } from '../elements/texture/brand-ground/logic.ts';
import type { BrandGroundProps } from '../elements/texture/brand-ground/manifest.ts';

/** Opacity of the glow at a distance from its center, in radii: the three stops of the radial gradient. */
const STOPS = [[0, 1], [0.45, 0.38], [1, 0]] as const;

type Color = readonly [number, number, number];
/** Color of the ground, without its pattern, at a point of the frame. */
export type GroundColor = (x: number, y: number) => Color;

const rgb = (hex: string): Color => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)) as unknown as Color;

/** Levels, of 255, the glow adds at its center on the channel it changes the most. */
const strength = (glow: Color, ground: Color, alpha: number) => alpha * Math.max(...glow.map((value, c) => Math.abs(value - ground[c])));

/** Position of the brand ground on screen in a frame of the video, the one drawn last; -1 without one. */
export function groundAt(scene: ResolvedScene, frame: number): number {
  const at = frame - scene.startFrame;
  return (scene.layers ?? []).reduce((top, { element, startFrame, endFrame, z }, i, all) =>
    (element.id === 'texture.brand-ground' && at >= startFrame && at < endFrame && (top < 0 || z >= all[top].z) ? i : top), -1);
}

/** What that ground draws; null when the document made its glow larger or stronger than the one of the kit. */
export function kitGround(composition: ResolvedComposition, scene: ResolvedScene, index: number, frame: number): GroundColor | null {
  const brand = findBrand(composition.brand);
  const layer = scene.layers?.[index];
  if (!brand || !layer) return null;
  const props = layer.props as unknown as BrandGroundProps;
  const surface = resolveSurface(brand, props.surface);
  const { glow } = brand.look.ground;
  const ground = rgb(surface.ground);
  const color = props.glowColor === undefined ? surface.glow.color : (surface.tokens[props.glowColor] ?? brand.colors[props.glowColor] ?? props.glowColor);
  const radius = props.glowRadius ?? glow.radius;
  const alpha = props.glowAlpha ?? surface.glow.alpha;
  const light = rgb(color);
  // One level of slack: the colors of the kit differ by less than that in what they add.
  const own = props.glowCorner !== 'none';
  if (own && (radius > glow.radius || strength(light, ground, alpha) > strength(rgb(surface.glow.color), ground, surface.glow.alpha) + 1)) return null;

  const format = composition.width < composition.height ? 'vertical' : 'horizontal';
  const length = layer.endFrame - layer.startFrame;
  const progress = length <= 1 ? 0 : (frame - scene.startFrame - layer.startFrame) / (length - 1);
  const center = own ? glowCenter(props.glowCorner === 'brand' ? glow.corner : (props.glowCorner as typeof glow.corner), props.drift, progress, format) : null;
  return (x, y) => {
    const far = center ? Math.hypot(x - center.x, y - center.y) / radius : 1;
    const next = STOPS.findIndex(([at]) => far < at);
    const share = next < 0 ? 0 : STOPS[next - 1][1] + ((STOPS[next][1] - STOPS[next - 1][1]) * (far - STOPS[next - 1][0])) / (STOPS[next][0] - STOPS[next - 1][0]);
    const top = surface.topLight * Math.max(0, 1 - y / TOP_LIGHT[format]);
    return ground.map((value, c) => {
      const lit = value + (light[c] - value) * alpha * share;
      return lit + (255 - lit) * top;
    }) as unknown as Color;
  };
}
