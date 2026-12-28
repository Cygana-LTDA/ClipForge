/**
 * Resolved composition (docs/index.html#animacao-runtime): the document after
 * validation, with absolute frames, resolved defaults and word frames. The
 * Studio Player and the renderer consume exactly this object; the C# Core
 * builds the same one with the same rules.
 */

import { DEFAULT_FRAME_FORMAT, FRAME_FORMATS, type FrameFormat, type FrameFormatName } from '../frame-formats.ts';

export const DOCUMENT_CONTRACT = 'clipforge.animation-document';
/** Version of new documents (v2 adds audio.music and audio.sonify). */
export const DOCUMENT_VERSION = 2;
/** Versions read, validated and rendered; v1 keeps its exact v1 composition shape. */
export const DOCUMENT_VERSIONS = [1, 2] as const;
export type DocumentVersion = (typeof DOCUMENT_VERSIONS)[number];

/** The only document format of v1, and the one of a v2 document nobody asked to be horizontal. */
export const DOCUMENT_WIDTH = 1080;
export const DOCUMENT_HEIGHT = 1920;
export const DOCUMENT_FPS = 30;

/** The formats a version accepts. A document says its format by `width` and `height`; there is no other field. */
export function documentFormats(version: DocumentVersion): readonly FrameFormat[] {
  return version === 1 ? FRAME_FORMATS.filter((format) => format.name === DEFAULT_FRAME_FORMAT) : FRAME_FORMATS;
}

/** Scenes of a document. The horizontal keeps the rhythm of the vertical at its longest: one scene each 1.5 s. */
export const MAX_SCENES: Readonly<Record<FrameFormatName, number>> = { vertical: 120, horizontal: 800 };

/** Where the piece runs. It changes no pixel: it picks the ruler of the layout lint (lint/math.ts). */
export const DESTINATIONS = ['organic', 'ad'] as const;
export type Destination = (typeof DESTINATIONS)[number];

export interface EntryRef {
  id: string;
  version: number;
}

/** `tailFrames` (v2) holds the scene for some frames after its last word. */
export type SceneTiming = { durationFrames: number } | { wordStart: number; wordEnd: number; tailFrames?: number };

export const TRANSITION_KINDS = ['cut', 'fade', 'wipe', 'slide', 'push', 'zoom'] as const;
export type TransitionKind = (typeof TRANSITION_KINDS)[number];
/** Kinds that move along an axis; the others refuse `direction`. */
export const DIRECTED_TRANSITIONS: readonly TransitionKind[] = ['wipe', 'slide', 'push'];
export const TRANSITION_CURVES = ['linear', 'ease-in', 'ease-out', 'ease-in-out'] as const;
export type TransitionCurve = (typeof TRANSITION_CURVES)[number];
/** Where the movement goes: `left` brings the scene in from the right. */
export const TRANSITION_DIRECTIONS = ['left', 'right', 'up', 'down'] as const;
export type TransitionDirection = (typeof TRANSITION_DIRECTIONS)[number];
export const TRANSITION_FRAMES = { min: 4, max: 45 } as const;
export const TRANSITION_DEFAULTS = { curve: 'ease-in-out', direction: 'left' } as const;

/**
 * Entrance of a scene, over its own first `durationFrames`, while the previous scene stays on its last frame. No scene
 * start, word or audio moves because of it. Only `cut` exists in a v1 document.
 */
export interface AnimatedTransition {
  kind: Exclude<TransitionKind, 'cut'>;
  durationFrames: number;
  curve: TransitionCurve;
  /** Only on DIRECTED_TRANSITIONS. */
  direction?: TransitionDirection;
}

export type Transition = { kind: 'cut' } | AnimatedTransition;

export interface ResolvedLayer {
  id: string;
  element: EntryRef;
  /** Relative to the scene start, inclusive. */
  startFrame: number;
  /** Relative to the scene start, exclusive. */
  endFrame: number;
  z: number;
  props: Record<string, unknown>;
}

interface ResolvedSceneBase {
  id: string;
  name: string;
  /** Absolute, inclusive. */
  startFrame: number;
  /** Absolute, exclusive. */
  endFrame: number;
  durationFrames: number;
  /** As written in the document. */
  timing: SceneTiming;
  transition: Transition;
}

export interface ResolvedTemplateScene extends ResolvedSceneBase {
  kind: 'template';
  template: EntryRef;
  props: Record<string, unknown>;
  /** Drawn over the template (v2). Absent when the document has none: a composition of before has no key for it. */
  layers?: ResolvedLayer[];
}

export interface ResolvedLayersScene extends ResolvedSceneBase {
  kind: 'layers';
  layers: ResolvedLayer[];
}

export type ResolvedScene = ResolvedTemplateScene | ResolvedLayersScene;

/** A scene with layers, alone or over a template. */
export type LayeredScene = ResolvedScene & { layers: ResolvedLayer[] };

/** Every rule about layers starts here: a template scene may have them too. */
export function isLayered(scene: ResolvedScene | undefined): scene is LayeredScene {
  return scene?.layers !== undefined;
}

export interface ResolvedWord {
  index: number;
  /** What the captions write: the word as heard, or the one of `captionFixes`; empty when the document hides it. */
  text: string;
  /** floor of the start. */
  startFrame: number;
  /** max(ceil of the end, startFrame + 1). */
  endFrame: number;
}

/** Where a number comes from when it is not a page of the internet (v2). */
export const SOURCE_ORIGINS = ['document', 'calculation'] as const;
export type SourceOrigin = (typeof SOURCE_ORIGINS)[number];

/** A web page has `url`; a source with `origin` has `note` (which document, or the arithmetic) and no `url`. */
export interface DataSource {
  publisher: string;
  title?: string;
  url?: string;
  origin?: SourceOrigin;
  note?: string;
  accessedAt: string;
}

export interface ResolvedDataSeries {
  id: string;
  label: string;
  unit?: string;
  curve: 'linear' | 'step';
  points: [number, number][];
  source: DataSource;
}

export interface NarrationRef {
  narrationRevisionId: string;
  transcriptRevisionId: string;
  transcriptContentHash: string;
}

/** audio.music of a v2 document with defaults applied (track of clipforge.track-catalog). */
export interface ResolvedMusic {
  trackId: string;
  volume: number;
  duckUnderSpeech: boolean;
  startSeconds: number;
}

export const SONIFY_MODES = ['pitch'] as const;
/**
 * series (default): head value on the metric's final Y scale, so the pitch
 * rises with the data. screen: head height as drawn at each frame (the rescale
 * keeps a new peak at the top, so a rising series is a flat tone). range: head
 * value between the lowest and the highest of the series, without the zero of
 * the chart, so a short fall far from zero takes more of the pitch range.
 */
export const SONIFY_SCALES = ['series', 'screen', 'range'] as const;
export type SonifyScale = (typeof SONIFY_SCALES)[number];
export const SONIFY_WAVEFORMS = ['sine', 'triangle', 'square', 'sawtooth'] as const;
export type SonifyWaveform = (typeof SONIFY_WAVEFORMS)[number];

/**
 * audio.sonify of a v2 document, only when enabled, with defaults applied.
 * The pitch mapping is inferred (docs/index.html#animacao-catalogo), hence explicit.
 */
export interface SonifySound {
  mode: (typeof SONIFY_MODES)[number];
  scale: SonifyScale;
  waveform: SonifyWaveform;
  minHz: number;
  maxHz: number;
  volume: number;
}

export interface ResolvedSonify extends SonifySound {
  /** Scenes with a sound of their own, complete; absent when the document gives none. */
  scenes?: ({ scene: string } & SonifySound)[];
}

export const SONIFY_SCENES_MAX = 100;
export const MUSIC_DEFAULTS = { volume: 0.2, duckUnderSpeech: true, startSeconds: 0 } as const;
export const SONIFY_DEFAULTS = { mode: 'pitch', scale: 'series', waveform: 'sine', minHz: 220, maxHz: 880, volume: 0.5 } as const;
export const SONIFY_HZ_RANGE = { min: 40, max: 4000 } as const;
export const MUSIC_MAX_START_SECONDS = 3600;
export const MUSIC_TRACK_ID_MAX_LENGTH = 200;

export interface ResolvedComposition {
  contract: typeof DOCUMENT_CONTRACT;
  /** Version of the document as written. */
  version: DocumentVersion;
  /** Assigned by the API; null when validating a draft outside the store. */
  revisionId: string | null;
  documentSha256: string | null;
  manifestSha256: string | null;
  width: number;
  height: number;
  fps: number;
  durationFrames: number;
  brand: string;
  /** v2 only, and only when the document has it: compositions from before the field keep their shape. */
  destination?: Destination;
  narration: NarrationRef | null;
  words: ResolvedWord[] | null;
  /** v2 only (absent from a v1 composition, null when the v2 document has none). */
  music?: ResolvedMusic | null;
  /** v2 only (absent from a v1 composition, null when absent or disabled). */
  sonify?: ResolvedSonify | null;
  data: ResolvedDataSeries[];
  scenes: ResolvedScene[];
}

/** Integer microseconds, half up (times are positive), as in C#. */
export function secondsToMicroseconds(seconds: number): number {
  return Math.round(seconds * 1_000_000);
}

const MICROS_PER_SECOND = 1_000_000;

/**
 * floor(µs × fps / 1e6) with integer arithmetic, so C# and JavaScript agree
 * exactly (no floating-point division on the frame boundary).
 */
export function microsecondsToFrameFloor(micros: number, fps: number = DOCUMENT_FPS): number {
  const scaled = micros * fps;
  return (scaled - (scaled % MICROS_PER_SECOND)) / MICROS_PER_SECOND;
}

/** ceil(µs × fps / 1e6) with integer arithmetic. */
export function microsecondsToFrameCeil(micros: number, fps: number = DOCUMENT_FPS): number {
  const scaled = micros * fps;
  const remainder = scaled % MICROS_PER_SECOND;
  return (scaled - remainder) / MICROS_PER_SECOND + (remainder > 0 ? 1 : 0);
}

/** Frame range of a transcript word: start = floor, end = max(ceil, start + 1). */
export function wordFrames(startSeconds: number, endSeconds: number, fps: number = DOCUMENT_FPS): { startFrame: number; endFrame: number } {
  const startFrame = microsecondsToFrameFloor(secondsToMicroseconds(startSeconds), fps);
  const endFrame = Math.max(microsecondsToFrameCeil(secondsToMicroseconds(endSeconds), fps), startFrame + 1);
  return { startFrame, endFrame };
}
