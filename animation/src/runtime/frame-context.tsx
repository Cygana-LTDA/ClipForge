/**
 * Frame and scene context.
 *
 * Determinism invariant: components read time ONLY through `useFrame()` (or
 * `useFrameInfo()`), and every animated value is a pure function of that
 * frame. Components must not keep animation state in useState/useRef/effects:
 * the renderer seeks frames in any order (one page per chunk, the frame
 * endpoint jumps), and the Player scrubs backwards.
 */

import { createContext, useContext, type ReactNode } from 'react';
import type { ResolvedLayer, ResolvedScene } from '../composition/types.ts';

export interface FrameInfo {
  /** Frame relative to the start of the innermost container (scene, layer or Sequence). */
  frame: number;
  /** Length of that container, in frames. */
  durationInFrames: number;
  /** Frame relative to the document start. */
  absoluteFrame: number;
  fps: number;
}

const FrameContext = createContext<FrameInfo | null>(null);
const SceneContext = createContext<ResolvedScene | null>(null);
const VideoFramesContext = createContext<number | null>(null);
const LayerContext = createContext<ResolvedLayer | null>(null);
const HeldContext = createContext(false);

export interface FrameProviderProps {
  frame: number;
  durationInFrames: number;
  absoluteFrame: number;
  fps: number;
  children?: ReactNode;
}

export function FrameProvider({ frame, durationInFrames, absoluteFrame, fps, children }: FrameProviderProps) {
  return <FrameContext.Provider value={{ frame, durationInFrames, absoluteFrame, fps }}>{children}</FrameContext.Provider>;
}

export function useFrameInfo(): FrameInfo {
  const info = useContext(FrameContext);
  if (!info) throw new Error('useFrame() fora de uma <Composition> ou <FrameProvider>');
  return info;
}

/** Current frame relative to the scene (or layer / Sequence) start. */
export function useFrame(): number {
  return useFrameInfo().frame;
}

/** `videoFrames`: length of the whole video. */
export function SceneProvider({ scene, videoFrames, children }: { scene: ResolvedScene; videoFrames?: number; children?: ReactNode }) {
  return (
    <SceneContext.Provider value={scene}>
      <VideoFramesContext.Provider value={videoFrames ?? null}>{children}</VideoFramesContext.Provider>
    </SceneContext.Provider>
  );
}

/** The active resolved scene (id, name, frames, timing). */
export function useScene(): ResolvedScene {
  const scene = useContext(SceneContext);
  if (!scene) throw new Error('useScene() fora de uma cena');
  return scene;
}

export function LayerProvider({ layer, children }: { layer: ResolvedLayer; children?: ReactNode }) {
  return <LayerContext.Provider value={layer}>{children}</LayerContext.Provider>;
}

/**
 * Who reads the time here, for what is counted from the scene and from the video (elements/shared/tracks.ts): the layer, or
 * null in a template scene. Null outside a composition.
 */
export function useTimeOwner(): { scene: ResolvedScene; layer: ResolvedLayer | null; videoFrames: number } | null {
  const scene = useContext(SceneContext);
  const videoFrames = useContext(VideoFramesContext);
  const layer = useContext(LayerContext);
  return scene && videoFrames !== null ? { scene, layer, videoFrames } : null;
}

/** `held`: the outgoing scene of a transition, stopped on its last frame. */
export function HeldProvider({ held, children }: { held: boolean; children?: ReactNode }) {
  return <HeldContext.Provider value={held}>{children}</HeldContext.Provider>;
}

/** True in the outgoing scene of a transition. What follows the narration (a caption) must not be drawn there. */
export function useSceneHeld(): boolean {
  return useContext(HeldContext);
}

export interface SequenceProps {
  /** Start, relative to the parent container. */
  from: number;
  durationInFrames: number;
  children?: ReactNode;
}

/**
 * Shows its children only during [from, from + durationInFrames) of the parent
 * and shifts their frame so they start at 0. Unmounted outside the window.
 */
export function Sequence({ from, durationInFrames, children }: SequenceProps) {
  const parent = useFrameInfo();
  const local = parent.frame - from;
  if (local < 0 || local >= durationInFrames) return null;
  return (
    <FrameProvider frame={local} durationInFrames={durationInFrames} absoluteFrame={parent.absoluteFrame} fps={parent.fps}>
      {children}
    </FrameProvider>
  );
}
