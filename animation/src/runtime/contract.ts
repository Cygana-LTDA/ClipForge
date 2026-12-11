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

export interface BootAsset {
  kind: 'image' | 'video' | 'audio';
  url: string;
}

export interface ClipforgeBoot {
  composition: ResolvedComposition;
  fonts: BootFont[];
  assets: Record<string, BootAsset>;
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
