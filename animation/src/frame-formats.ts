/**
 * The video formats every module shares: `clipforge.frame-format` v1 (docs/index.html#contratos). A copy in code of
 * formats/formats.json, the authority, because the browser reads no file; tests/frame-formats.test.ts fails when they
 * differ. The only TypeScript copy: the frontend reads this one through frontend/src/shared/frameFormats.ts.
 * No imports, so whoever needs a size does not load the engine.
 */

export const FRAME_FORMAT_CONTRACT = 'clipforge.frame-format';
export const FRAME_FORMAT_VERSION = 1;

export type FrameFormatName = 'vertical' | 'horizontal';

/** Edges in pixels of the final video. `right` and `bottom` are where the area ends, not its size. */
export interface FrameArea {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

export interface FrameFormat {
  readonly name: FrameFormatName;
  readonly width: number;
  readonly height: number;
  readonly fps: number;
  /** In the vertical, a limit only where one already existed (the animation document). */
  readonly maxFrames: number;
  /** The canvas the pixel art draws on, and how many times each of its pixels is enlarged. */
  readonly pixelGrid: { readonly width: number; readonly height: number; readonly scale: number };
  /** Null in the vertical, where each module keeps its own ruler. */
  readonly textArea: FrameArea | null;
  readonly captionArea: FrameArea | null;
}

export const DEFAULT_FRAME_FORMAT: FrameFormatName = 'vertical';

export const FRAME_FORMATS: readonly FrameFormat[] = Object.freeze([
  Object.freeze({
    name: 'vertical',
    width: 1080,
    height: 1920,
    fps: 30,
    maxFrames: 5400,
    pixelGrid: Object.freeze({ width: 180, height: 320, scale: 6 }),
    textArea: null,
    captionArea: null,
  }),
  Object.freeze({
    name: 'horizontal',
    width: 1920,
    height: 1080,
    fps: 30,
    maxFrames: 36_000,
    pixelGrid: Object.freeze({ width: 480, height: 270, scale: 4 }),
    textArea: Object.freeze({ left: 96, top: 56, right: 1824, bottom: 1024 }),
    captionArea: Object.freeze({ left: 336, top: 728, right: 1584, bottom: 928 }),
  }),
] satisfies FrameFormat[]);

/** The format of a document; nothing said (undefined or null) is the vertical. An unknown name throws, in Portuguese. */
export function frameFormat(name?: string | null): FrameFormat {
  const wanted = name ?? DEFAULT_FRAME_FORMAT;
  const found = FRAME_FORMATS.find((format) => format.name === wanted);
  if (!found) throw new Error(`Formato de vídeo desconhecido: «${wanted}». Use ${FRAME_FORMATS.map((format) => format.name).join(' ou ')}.`);
  return found;
}

/** The format of a canvas, for a document or a file that only says its size; null when it is no format. */
export function frameFormatForSize(width: number, height: number): FrameFormat | null {
  return FRAME_FORMATS.find((format) => format.width === width && format.height === height) ?? null;
}
