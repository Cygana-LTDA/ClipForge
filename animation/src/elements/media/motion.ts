/**
 * Pure helpers of the media elements (no React): Ken Burns zoom/pan as a
 * function of the frame and the frame of a pre-extracted video. Both are
 * closed-form in (frame, props), so any seek order draws the same pixels
 * (docs/index.html#animacao-pacote).
 */

import type { BootVideoFrames } from '../../runtime/contract.ts';
import { Easing, type EasingFn } from '../../time/easing.ts';

export const KEN_BURNS_EASINGS = ['linear', 'ease-in-out', 'ease-out'] as const;
export type KenBurnsEasing = (typeof KEN_BURNS_EASINGS)[number];

const EASINGS: Record<KenBurnsEasing, EasingFn> = {
  linear: Easing.linear,
  'ease-in-out': Easing.inOut(Easing.cubic),
  'ease-out': Easing.out(Easing.cubic),
};

export interface KenBurnsParams {
  zoomFrom: number;
  zoomTo: number;
  /** Focus (the point of the picture kept at the center of the box), percent of the box, at the first frame. */
  fromX: number;
  fromY: number;
  /** Focus at the last frame. */
  toX: number;
  toY: number;
  easing: KenBurnsEasing;
}

/** Ken Burns defaults of the templates: a slow push-in on the center. */
export const KEN_BURNS_DEFAULTS: KenBurnsParams = { zoomFrom: 1, zoomTo: 1.18, fromX: 50, fromY: 50, toX: 50, toY: 50, easing: 'ease-in-out' };

export interface KenBurnsState {
  scale: number;
  /** Translate in px, applied before the scale (`translate(tx, ty) scale(s)`, origin at the center of the box). */
  tx: number;
  ty: number;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

/**
 * Keeps the visible window inside the picture: with scale s the box shows
 * 1/s of each axis, so the focus can only go from 0.5/s to 1 − 0.5/s. Without
 * this, a zoom of 1.0 with a pan would slide the picture off and show the
 * background.
 */
export function clampFocus(focus: number, scale: number): number {
  const half = 0.5 / Math.max(scale, 1);
  return Math.min(Math.max(focus, half), 1 - half);
}

/** Eased 0–1 from the first to the last frame. */
function kenBurnsProgress(frame: number, durationFrames: number, easing: KenBurnsEasing): number {
  return EASINGS[easing](Math.min(Math.max(frame / Math.max(durationFrames - 1, 1), 0), 1));
}

/**
 * Zoom and pan at `frame` of a layer or scene `durationFrames` long: progress
 * runs 0 → 1 from the first to the last frame (a 1-frame duration stays at 0).
 * The focus is put at the center of the `width` × `height` box.
 */
export function kenBurnsState(frame: number, durationFrames: number, params: KenBurnsParams, width: number, height: number): KenBurnsState {
  const eased = kenBurnsProgress(frame, durationFrames, params.easing);
  const scale = lerp(params.zoomFrom, params.zoomTo, eased);
  const focusX = clampFocus(lerp(params.fromX, params.toX, eased) / 100, scale);
  const focusY = clampFocus(lerp(params.fromY, params.toY, eased) / 100, scale);
  return { scale, tx: -scale * (focusX - 0.5) * width, ty: -scale * (focusY - 0.5) * height };
}

/**
 * The zoom of a picture shown whole (`fit: whole`): the same move, scaled so that the closest moment is the picture
 * exactly fitted to its box. The camera still comes in or goes out, and no moment cuts the subject.
 */
export function wholeZoom(frame: number, durationFrames: number, params: KenBurnsParams): number {
  return kenBurnsState(frame, durationFrames, params, 0, 0).scale / Math.max(params.zoomFrom, params.zoomTo);
}

/** Where the camera is over a picture taller than its box (`fit: travel`), 0–1 of the way on each axis, and its zoom. */
export function travelState(frame: number, durationFrames: number, params: KenBurnsParams): { x: number; y: number; scale: number } {
  const eased = kenBurnsProgress(frame, durationFrames, params.easing);
  return { x: lerp(params.fromX, params.toX, eased) / 100, y: lerp(params.fromY, params.toY, eased) / 100, scale: lerp(params.zoomFrom, params.zoomTo, eased) };
}

/**
 * CSS `transform` of the picture under a travelling camera. The percent is of the picture itself, whose height only the
 * browser knows: at 0 its top is on the top of the box, at 1 its bottom is on the bottom.
 */
export function travelTransform(y: number, boxHeight: number): string {
  return `translateY(calc(${(y * boxHeight).toFixed(3)}px - ${(y * 100).toFixed(4)}%))`;
}

/** CSS `transform` of a Ken Burns state (fixed precision: the string is part of the frame hash). */
export function kenBurnsTransform(state: KenBurnsState): string {
  return `translate(${state.tx.toFixed(3)}px, ${state.ty.toFixed(3)}px) scale(${state.scale.toFixed(5)})`;
}

export interface VideoFramePick {
  /** Index into the extracted frames. */
  index: number;
  /** True when the video ran out and the last frame is held (loop off). */
  held: boolean;
}

/**
 * Extracted frame to show at `layerFrame` (frame of the layer or scene, 0 at
 * its start) for a video read from `startSeconds`. The source plays at real
 * speed: composition frame f is the source at startSeconds + f / compositionFps,
 * and the extraction fps (the same as the composition's, 30) maps it to the
 * index. `loop` wraps around the end; otherwise the last frame is held.
 */
export function pickVideoFrame(layerFrame: number, startSeconds: number, frames: Pick<BootVideoFrames, 'count' | 'fps'>, compositionFps: number, loop: boolean): VideoFramePick {
  const count = Math.max(frames.count, 1);
  const wanted = Math.round(startSeconds * frames.fps) + Math.round((layerFrame * frames.fps) / compositionFps);
  if (loop) return { index: ((wanted % count) + count) % count, held: false };
  return wanted >= count ? { index: count - 1, held: true } : { index: Math.max(wanted, 0), held: false };
}

/** URL of the extracted frame `index` (the pattern's `%06d` token zero-padded). */
export function videoFrameUrl(frames: Pick<BootVideoFrames, 'urlPattern'>, index: number): string {
  return frames.urlPattern.replace('%06d', String(index).padStart(6, '0'));
}
