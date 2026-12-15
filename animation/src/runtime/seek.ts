/**
 * Seek controller: the part of `window.__clipforge.seek` that has no DOM, so it
 * can be tested in Node.
 *
 * Why seek works this way:
 * - The renderer captures with HeadlessExperimental.beginFrame, which does not
 *   run requestAnimationFrame or timers between frames. So seek may only wait
 *   on promises: a synchronous React commit, the seekable adapters and image
 *   decoding. Waiting on rAF or setTimeout would hang the render.
 * - The frame drawn must be a function of (composition, frame) only. The
 *   controller keeps no state between seeks besides "a seek is in flight";
 *   seeking 10 then 3 draws the same frame 3 as seeking 3 directly.
 * - Overlapping seeks are rejected (runtime.seek_concurrent) instead of
 *   queued: the renderer awaits each seek, so an overlap is a caller bug, and
 *   queueing would hide it.
 */

import { RuntimeErrorCode, asRuntimeError, runtimeError } from './contract.ts';

/** Something that positions itself at a frame (own primitives, WAAPI, Lottie later). */
export interface SeekableAdapter {
  readonly name: string;
  /** Positions everything this adapter owns at `frame` (absolute document frame). */
  seek(frame: number): void | Promise<void>;
}

export interface SeekControllerOptions {
  durationFrames: number;
  /** Seeks wait for ready; if ready rejects, they reject with the same error. */
  ready: Promise<void>;
  /** Synchronous commit of the frame (React flushSync). */
  commit(frame: number): void;
  /** Adapters advanced after each commit, in order. */
  adapters: readonly SeekableAdapter[];
  /** Final wait: new images decoded and layout flushed. */
  settle(frame: number): Promise<void>;
}

export interface SeekController {
  seek(frame: number): Promise<void>;
  /** True while a seek has not resolved yet. */
  readonly busy: boolean;
}

export function createSeekController(options: SeekControllerOptions): SeekController {
  let inFlight = false;

  async function apply(frame: number): Promise<void> {
    await options.ready;
    try {
      options.commit(frame);
    } catch (error) {
      throw asRuntimeError(RuntimeErrorCode.renderFailed, error);
    }
    for (const adapter of options.adapters) {
      try {
        await adapter.seek(frame);
      } catch (error) {
        throw asRuntimeError(RuntimeErrorCode.renderFailed, error);
      }
    }
    await options.settle(frame);
  }

  return {
    get busy() {
      return inFlight;
    },
    seek(frame: number): Promise<void> {
      if (!Number.isInteger(frame) || frame < 0 || frame >= options.durationFrames) {
        return Promise.reject(
          runtimeError(
            RuntimeErrorCode.seekOutOfRange,
            `quadro ${String(frame)} fora de 0…${options.durationFrames - 1}`,
          ),
        );
      }
      if (inFlight) {
        return Promise.reject(runtimeError(RuntimeErrorCode.seekConcurrent, `seek(${frame}) antes do seek anterior resolver`));
      }
      inFlight = true;
      return apply(frame).finally(() => {
        inFlight = false;
      });
    },
  };
}
