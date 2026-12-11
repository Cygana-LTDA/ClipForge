/**
 * Seekable adapters (idea from HyperFrames, Apache-2.0; code written here).
 *
 * Own primitives (useFrame + time/) are positioned by the React commit itself.
 * Adapters cover animation systems that have their own clock and must be
 * frozen and placed at the frame instead. F1 ships the WAAPI adapter; a Lottie
 * adapter (goToAndStop(frame, true)) comes with LottieLayer in F5.
 */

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
