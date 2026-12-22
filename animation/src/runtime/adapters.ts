/**
 * Seekable adapters (idea from HyperFrames, Apache-2.0; code written here).
 *
 * Own primitives (useFrame + time/) are positioned by the React commit itself.
 * Adapters cover animation systems that have their own clock and must be
 * frozen and placed at the frame instead: CSS/Web Animations and Lottie.
 */

import { mountedLottiePlayers } from './lottie-player.ts';
import type { SeekableAdapter } from './seek.ts';

/** Attribute the Composition puts on each scene and layer wrapper. */
export const LOCAL_FRAME_ATTRIBUTE = 'data-cf-local-frame';

/**
 * Web Animations / CSS animations: every animation in the document is paused
 * and its currentTime set from the LOCAL frame of the scene or layer that
 * contains its target, so a CSS keyframe animation inside a scene starts at the
 * scene start no matter when the element was mounted.
 *
 * `document.getAnimations()` also flushes pending style, so animations created
 * by the commit that just happened are included. CSS transitions are not
 * seekable this way (they depend on the previous frame's style) and are
 * blocked by the determinism lint in elements/ and templates/.
 */
export function createWaapiAdapter(doc: Document, fps: number): SeekableAdapter {
  return {
    name: 'waapi',
    seek(frame: number) {
      for (const animation of doc.getAnimations()) {
        animation.pause();
        const effect = animation.effect as KeyframeEffect | null;
        const target = effect?.target ?? null;
        const host = target ? target.closest(`[${LOCAL_FRAME_ATTRIBUTE}]`) : null;
        const local = host ? Number(host.getAttribute(LOCAL_FRAME_ATTRIBUTE)) : frame;
        animation.currentTime = (local * 1000) / fps;
      }
    },
  };
}

/**
 * Lottie (`media.lottie`): the element places its player in a layout effect, with the frame, speed and loop of its
 * props, so the commit already shows the right frame wherever a <Composition> is mounted (Studio Player included).
 * What the commit cannot do is wait: this adapter confirms that every mounted player drew the frame it was asked and
 * decodes the images embedded in the animation before the capture.
 */
export function createLottieAdapter(): SeekableAdapter {
  return {
    name: 'lottie',
    seek() {
      const players = [...mountedLottiePlayers()];
      if (players.length > 0) return Promise.all(players.map((player) => player.settle())).then(() => undefined);
    },
  };
}
