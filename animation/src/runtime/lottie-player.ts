/**
 * One lottie-web animation as a function of the frame (docs/index.html#animacao-runtime).
 *
 * The player has its own clock (requestAnimationFrame), which is never started: `autoplay` is off and the only way
 * to move it is `seek`. The SVG build without expressions (`lottie_light`) is used, so what `validate/lottie.ts`
 * accepts is what is drawn. The library catches its own exceptions and draws a partial frame; here each one is a
 * coded runtime error, because a video with a missing layer must not pass.
 */

import lottie from 'lottie-web/build/player/lottie_light.js';
import type { AnimationItem } from 'lottie-web';
import { RuntimeErrorCode, asRuntimeError, runtimeError } from './contract.ts';

/** Private fields of the pinned version (5.13.0), the only ones that tell a failed load or frame from a good one. */
interface PlayerInternals {
  onError: ((error: { nativeError?: unknown }) => void) | null;
  renderer: { renderedFrame: number } | null;
  firstFrame: number;
}

export interface LottieTiming {
  frameRate: number;
  /** Whole frames, as the player counts them. */
  frames: number;
}

/** Rate and length read from the (validated) animation. */
export function lottieTiming(data: unknown): LottieTiming {
  const { fr, ip, op } = data as { fr: number; ip: number; op: number };
  return { frameRate: fr, frames: Math.floor(op - ip) };
}

export class LottiePlayer {
  private readonly host: HTMLElement;
  private readonly item: AnimationItem & PlayerInternals;
  private failure: unknown = null;
  private frame = 0;

  /** Builds the SVG inside `host` and shows frame 0. `data` is copied: the player writes on the object it gets. */
  constructor(host: HTMLElement, data: unknown, fit: 'cover' | 'contain') {
    this.host = host;
    this.item = lottie.loadAnimation({
      container: host,
      renderer: 'svg',
      loop: false,
      autoplay: false,
      animationData: JSON.parse(JSON.stringify(data)) as unknown,
      rendererSettings: { preserveAspectRatio: fit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet' },
    }) as AnimationItem & PlayerInternals;
    this.item.onError = (error) => (this.failure ??= error.nativeError ?? error);
    // loadAnimation swallows what it throws while building the layers; then no frame was ever rendered.
    if (!this.item.renderer || this.item.renderer.renderedFrame < 0) {
      this.item.destroy();
      host.replaceChildren();
      throw runtimeError(RuntimeErrorCode.assetLoadFailed, 'o player de Lottie não conseguiu montar a animação');
    }
    players.add(this);
  }

  /** Shows `frame` (in frames of the animation, fractions allowed). Synchronous and idempotent. */
  seek(frame: number): void {
    this.frame = frame;
    this.item.goToAndStop(frame, true);
    this.check();
  }

  /** Confirms that the SVG shows the last frame asked and waits for the embedded images. */
  async settle(): Promise<void> {
    this.seek(this.frame);
    await Promise.all(
      Array.from(this.host.querySelectorAll('image'), async (image) => {
        try {
          // SVGImageElement.decode exists in Chromium; TypeScript's DOM library does not list it.
          await (image as SVGImageElement & { decode(): Promise<void> }).decode();
        } catch (error) {
          throw runtimeError(RuntimeErrorCode.assetLoadFailed, `imagem embutida num Lottie: ${String(error)}`);
        }
      }),
    );
  }

  destroy(): void {
    players.delete(this);
    this.item.destroy();
  }

  private check(): void {
    const { renderer, firstFrame } = this.item;
    if (this.failure === null && renderer?.renderedFrame === this.frame + firstFrame) return;
    throw asRuntimeError(RuntimeErrorCode.renderFailed, this.failure ?? `o Lottie não chegou ao quadro ${this.frame}`);
  }
}

const players = new Set<LottiePlayer>();

/** The players mounted now, for the Lottie adapter (adapters.ts). */
export function mountedLottiePlayers(): ReadonlySet<LottiePlayer> {
  return players;
}
