/**
 * Boot sequence of the runtime, without DOM access (the browser wiring passes
 * the DOM operations in `RuntimeHost`). Keeping it DOM-free lets Node tests
 * check the contract: codes, ordering, durationFrames and seek rules.
 *
 * Order of `ready` (docs/index.html#animacao-runtime):
 *   1. every boot font through FontFace.load() — a failure rejects ready,
 *      never falls back to another family;
 *   2. every image asset through decode() before the first seek;
 *   3. the composition mounted at frame 0 and laid out.
 */

import type { ResolvedComposition } from '../composition/types.ts';
import {
  RUNTIME_CONTRACT_VERSION,
  RuntimeErrorCode,
  asRuntimeError,
  runtimeError,
  type BootAsset,
  type BootFont,
  type ClipforgeBoot,
  type ClipforgeRuntime,
} from './contract.ts';
import { createSeekController, type SeekableAdapter } from './seek.ts';

export interface RuntimeHost {
  loadFont(font: BootFont): Promise<void>;
  decodeImage(id: string, asset: BootAsset): Promise<void>;
  /**
   * Throws runtime.composition_unsupported when the bundle cannot draw the
   * composition (template, element or brand missing from this build).
   */
  checkSupported(composition: ResolvedComposition): void;
  /** First mount (frame 0), synchronous. */
  mount(frame: number): void;
  /** Synchronous re-render at `frame`. */
  commit(frame: number): void;
  adapters: readonly SeekableAdapter[];
  /** Waits for new images and flushes layout; promise-only (no rAF, no timers). */
  settle(frame: number): Promise<void>;
}

/** Shape check of the boot object; the composition itself was validated by the API. */
export function readBoot(value: unknown): ClipforgeBoot | string {
  if (value === null || typeof value !== 'object') return 'window.__clipforgeBoot ausente';
  const boot = value as Partial<ClipforgeBoot>;
  const composition = boot.composition as Partial<ResolvedComposition> | undefined;
  if (!composition || typeof composition !== 'object') return '__clipforgeBoot.composition ausente';
  // v2 only adds audio (music, sonify), which the page never plays: both versions draw the same way.
  if (composition.contract !== 'clipforge.animation-document' || (composition.version !== 1 && composition.version !== 2)) {
    return '__clipforgeBoot.composition não é clipforge.animation-document v1 ou v2';
  }
  if (!Number.isInteger(composition.durationFrames) || (composition.durationFrames as number) < 1) {
    return '__clipforgeBoot.composition.durationFrames inválido';
  }
  if (!Array.isArray(composition.scenes)) return '__clipforgeBoot.composition.scenes ausente';
  if (!Array.isArray(boot.fonts)) return '__clipforgeBoot.fonts ausente';
  if (!boot.assets || typeof boot.assets !== 'object') return '__clipforgeBoot.assets ausente';
  if (boot.background !== undefined && boot.background !== 'transparent') return '__clipforgeBoot.background só aceita "transparent"';
  return boot as ClipforgeBoot;
}

function rejected(error: Error): Promise<never> {
  const promise = Promise.reject(error);
  // Callers still see the rejection; this only stops an "unhandled rejection"
  // report when nobody awaited ready yet.
  promise.catch(() => undefined);
  return promise;
}

export function createRuntime(bootValue: unknown, host: RuntimeHost): ClipforgeRuntime {
  const boot = readBoot(bootValue);
  if (typeof boot === 'string') {
    const error = runtimeError(RuntimeErrorCode.bootMissing, boot);
    return {
      contractVersion: RUNTIME_CONTRACT_VERSION,
      durationFrames: 0,
      ready: rejected(error),
      seek: () => rejected(error),
    };
  }

  const ready = (async () => {
    try {
      host.checkSupported(boot.composition);
    } catch (error) {
      throw asRuntimeError(RuntimeErrorCode.compositionUnsupported, error);
    }
    // Deduplicate identical faces (display and body often share a file).
    const seen = new Set<string>();
    const fonts = boot.fonts.filter((font) => {
      const key = `${font.family}|${font.url}|${font.weight}|${font.style}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    await Promise.all(
      fonts.map((font) =>
        host.loadFont(font).catch((error: unknown) => {
          throw asRuntimeError(RuntimeErrorCode.fontLoadFailed, `${font.family} (${font.url}): ${errorText(error)}`);
        }),
      ),
    );
    // Sorted so the decode order never depends on object key insertion.
    const images = Object.entries(boot.assets)
      .filter(([, asset]) => asset.kind === 'image')
      .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
    await Promise.all(
      images.map(([id, asset]) =>
        host.decodeImage(id, asset).catch((error: unknown) => {
          throw asRuntimeError(RuntimeErrorCode.assetLoadFailed, `${id} (${asset.url}): ${errorText(error)}`);
        }),
      ),
    );
    try {
      host.mount(0);
    } catch (error) {
      throw asRuntimeError(RuntimeErrorCode.renderFailed, error);
    }
    await host.settle(0);
  })();
  ready.catch(() => undefined);

  const controller = createSeekController({
    durationFrames: boot.composition.durationFrames,
    ready,
    commit: (frame) => host.commit(frame),
    adapters: host.adapters,
    settle: (frame) => host.settle(frame),
  });

  return {
    contractVersion: RUNTIME_CONTRACT_VERSION,
    durationFrames: boot.composition.durationFrames,
    ready,
    seek: (frame) => controller.seek(frame),
  };
}

function errorText(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (error && typeof error === 'object' && 'type' in error) return `evento ${(error as { type: string }).type}`;
  return String(error);
}
