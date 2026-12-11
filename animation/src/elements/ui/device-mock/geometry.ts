/**
 * Device proportions (pure, no React). Generic shapes, not any vendor's
 * product drawing: a phone of ~9:19.5 with a camera pill, a laptop with a
 * 16:10 screen in a lid and a thin base.
 */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { contrastRatio, relativeLuminance } from '../../../lint/math.ts';
import type { DeviceKind } from './manifest.ts';

export interface Rect {
  left: number;
  top: number;
  width: number;
  height: number;
  radius: number;
}

export interface DeviceGeometry {
  /** Whole device box, relative to its top-left corner. */
  width: number;
  height: number;
  /** Phone body or laptop lid. */
  body: Rect;
  screen: Rect;
  /** Phone camera pill. */
  camera?: Rect;
  /** Laptop base (wider than the lid). */
  base?: Rect;
}

const PHONE_RATIO = 2.05;
const LAPTOP_SCREEN_RATIO = 10 / 16;

/** Geometry of a device `width` px wide (for a laptop, width of the base). */
export function deviceGeometry(kind: DeviceKind, width: number): DeviceGeometry {
  if (kind === 'phone') {
    const height = Math.round(width * PHONE_RATIO);
    const bezel = Math.max(6, Math.round(width * 0.035));
    const radius = Math.round(width * 0.14);
    const cameraWidth = Math.round(width * 0.28);
    const cameraHeight = Math.max(8, Math.round(width * 0.07));
    return {
      width,
      height,
      body: { left: 0, top: 0, width, height, radius },
      screen: { left: bezel, top: bezel, width: width - 2 * bezel, height: height - 2 * bezel, radius: radius - bezel },
      camera: { left: Math.round((width - cameraWidth) / 2), top: bezel + Math.round(cameraHeight * 0.6), width: cameraWidth, height: cameraHeight, radius: cameraHeight / 2 },
    };
  }
  const lidWidth = Math.round(width * 0.86);
  const bezel = Math.max(6, Math.round(lidWidth * 0.03));
  const screenWidth = lidWidth - 2 * bezel;
  const screenHeight = Math.round(screenWidth * LAPTOP_SCREEN_RATIO);
  const lidHeight = screenHeight + 2 * bezel;
  const baseHeight = Math.max(10, Math.round(width * 0.04));
  const lidLeft = Math.round((width - lidWidth) / 2);
  return {
    width,
    height: lidHeight + baseHeight,
    body: { left: lidLeft, top: 0, width: lidWidth, height: lidHeight, radius: Math.round(bezel * 1.6) },
    screen: { left: lidLeft + bezel, top: bezel, width: screenWidth, height: screenHeight, radius: Math.round(bezel * 0.6) },
    base: { left: 0, top: lidHeight, width, height: baseHeight, radius: Math.round(baseHeight / 2) },
  };
}

/** Entrance: rises 60 px and fades in over `enterFrames` (0 = static). */
export function deviceEntrance(frame: number, enterFrames: number): { opacity: number; dy: number } {
  if (enterFrames <= 0) return { opacity: 1, dy: 0 };
  return {
    opacity: interpolate(frame, [0, Math.max(1, Math.round(enterFrames * 0.6))], [0, 1]),
    dy: interpolate(frame, [0, enterFrames], [60, 0], { easing: Easing.out(Easing.cubic) }),
  };
}

/** Font size of the placeholder screen text: proportional to the screen width. */
export function screenTextSize(screenWidth: number): number {
  return Math.max(24, Math.round(screenWidth * 0.12));
}

/**
 * Text color for the placeholder screen: white or near-black, whichever has
 * the higher WCAG contrast on the screen color (same formula as the layout
 * lint), so a light screen (data.cyan) never gets white text.
 */
export function screenTextColor(screenHex: string): '#FFFFFF' | '#0A0A0A' {
  const rgb = [1, 3, 5].map((i) => Number.parseInt(screenHex.slice(i, i + 2), 16)) as [number, number, number];
  const screen = relativeLuminance(...rgb);
  const white = contrastRatio(screen, 1);
  const black = contrastRatio(screen, relativeLuminance(10, 10, 10));
  return white >= black ? '#FFFFFF' : '#0A0A0A';
}
