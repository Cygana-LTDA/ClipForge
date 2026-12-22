/**
 * Runtime contract v1 (docs/index.html#animacao-runtime): what the renderer and
 * the Studio Player see on `window`.
 *
 *   window.__clipforgeBoot  set by the host BEFORE the bundle loads
 *   window.__clipforge      defined synchronously by the bundle
 */

import type { ResolvedComposition } from '../composition/types.ts';

export const RUNTIME_CONTRACT_VERSION = 1;

export interface BootFont {
  token: string;
  family: string;
  /** file:// in the renderer, local API URL in the Player. */
  url: string;
  /** CSS font-weight descriptor, e.g. "100 900". */
  weight: string;
  style: 'normal' | 'italic';
}

/**
 * A video asset pre-extracted into one image per frame (F5, `media.video`).
 * The runtime never decodes video inside Chromium (docs/index.html#animacao-principios):
 * the host extracts the frames with FFmpeg BEFORE the first seek and the
 * element only shows the image of the current frame. Frame i is the source at
 * i / fps seconds from the start of the video. Only the indexes the
 * composition shows are extracted (the range rule of
 * animation/render/lib/video-frames.mjs and ClipForge.Core AnimationVideoFrames).
 */
export interface BootVideoFrames {
  /** URL template with one `%06d` token, replaced by the zero-padded ABSOLUTE frame index (0-based). */
  urlPattern: string;
  /**
   * The video's exact frame count at `fps` when the extraction reached its end
   * (loop wraps and hold use it); otherwise a lower bound no index the
   * composition asks for reaches. Not the number of files.
   */
  count: number;
  fps: number;
}

export interface BootAsset {
  kind: 'image' | 'video' | 'audio' | 'lottie';
  url: string;
  /**
   * Only on `video` assets the composition shows, set by the host: the renderer extracts them itself; the Studio
   * Player gets them from the API (POST /api/animation/projects/{id}/player-assets).
   */
  frames?: BootVideoFrames;
  /**
   * Only on `lottie` assets, set by the host: the parsed animation, already accepted by validate/lottie.ts (the page
   * cannot read files, so the URL alone would not do).
   */
  data?: unknown;
}

export interface ClipforgeBoot {
  composition: ResolvedComposition;
  fonts: BootFont[];
  assets: Record<string, BootAsset>;
  /**
   * Overlay mode only (render-input v3, profile `overlay`): the page and the
   * composition root are left transparent instead of the brand's `bg`, so the
   * captures keep alpha. Absent in every other boot.
   */
  background?: 'transparent';
}

export interface ClipforgeRuntime {
  contractVersion: typeof RUNTIME_CONTRACT_VERSION;
  /** Same as composition.durationFrames (0 when the boot is missing). */
  durationFrames: number;
  /** Fonts loaded, images decoded, composition mounted and laid out. */
  ready: Promise<void>;
  /** Resolves when the DOM shows `frame` and is stable for capture. */
  seek(frame: number): Promise<void>;
}

/**
 * Error codes. ready/seek reject with an Error whose message STARTS with the
 * code, so the renderer can map failures without parsing prose.
 * The first five are from the spec; composition_unsupported and render_failed
 * cover a composition this bundle cannot draw (template/element/brand not in
 * this build) and an exception thrown while rendering a frame.
 */
export const RuntimeErrorCode = {
  bootMissing: 'runtime.boot_missing',
  fontLoadFailed: 'runtime.font_load_failed',
  assetLoadFailed: 'runtime.asset_load_failed',
  seekOutOfRange: 'runtime.seek_out_of_range',
  seekConcurrent: 'runtime.seek_concurrent',
  compositionUnsupported: 'runtime.composition_unsupported',
  renderFailed: 'runtime.render_failed',
} as const;

export type RuntimeErrorCodeValue = (typeof RuntimeErrorCode)[keyof typeof RuntimeErrorCode];

export function runtimeError(code: RuntimeErrorCodeValue, detail: string): Error {
  return new Error(`${code}: ${detail}`);
}

/** Wraps any thrown value into a coded runtime error (keeps an existing code). */
export function asRuntimeError(code: RuntimeErrorCodeValue, error: unknown): Error {
  const message = error instanceof Error ? error.message : String(error);
  if (/^runtime\.[a-z_]+:/.test(message)) return error instanceof Error ? error : new Error(message);
  return runtimeError(code, message);
}

declare global {
  interface Window {
    __clipforgeBoot?: ClipforgeBoot;
    __clipforge?: ClipforgeRuntime;
  }
}
