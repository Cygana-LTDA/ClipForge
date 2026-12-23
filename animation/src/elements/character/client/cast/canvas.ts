/**
 * Drawing helpers of the client characters: a 2D canvas on the CPU (the same pixels on every machine and on every
 * run, which a canvas on the GPU does not promise).
 */

export type Ctx = CanvasRenderingContext2D;

export const C = {
  red: '#BE1622',
  redDark: '#8E1019',
  redLight: '#D8434C',
  black: '#0A0A0A',
  g900: '#1C1C1C',
  g700: '#3A3A3A',
  g600: '#494949',
  g400: '#8C8C8C',
  g300: '#B4B4B4',
  g200: '#DDDDDD',
  white: '#FFFFFF',
} as const;

export const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;

export function canvas(width: number, height: number): Ctx {
  const element = document.createElement('canvas');
  element.width = width;
  element.height = height;
  return element.getContext('2d', { willReadFrequently: true })!;
}

export const blinks = (t: number) => {
  const u = t % 2.3;
  return u > 1.6 && u < 1.72;
};
