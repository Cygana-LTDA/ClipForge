/**
 * Shapes of the layout lint (docs/index.html#animacao-lint).
 *
 * The page measures (measure.ts, in the runtime bundle) and returns plain JSON;
 * the renderer feeds those measurements and the decoded captures to the pure
 * analyzers (analyze.ts, motion.ts), which it imports from this folder. No
 * file here may depend on the DOM except measure.ts and install.ts, and no
 * file may use non-erasable TypeScript: Node strips the types when the
 * renderer imports them.
 */

import type { TextRole } from '../runtime/text-marks.ts';

/** Axis-aligned box in layout pixels of the frame. */
export interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/** Corner of a line box, in the same pixels. */
export interface Point {
  x: number;
  y: number;
}

/** A line box as drawn: top left, top right, bottom right and bottom left of the text, wherever its transforms put them. */
export type Quad = readonly [Point, Point, Point, Point];

/** Text drawn rotated, skewed or in perspective: `lines` are only the upright boxes around it. */
export interface TiltedText {
  /** Text nodes of the text, in order (`__clipforgeLint.tiltedNode(index, node)`). */
  nodes: number;
  /** Line height, font size and outline of the first node before the transforms. */
  fontHeight: number;
  fontSize: number;
  strokeWidth: number;
}

/**
 * A border of an element that is not upright, or an SVG stroke seen in perspective: `width` is only an estimate until
 * the renderer reads the real corners of `element` (see withStrokeQuad).
 */
export interface TiltedStroke {
  /** Index for `__clipforgeLint.tiltedElement(element)`: the bordered element, or the outer `<svg>` of the stroke. */
  element: number;
  /** Layout size of that element. */
  boxWidth: number;
  boxHeight: number;
  /** Border: widest visible top/bottom and left/right side. */
  sides?: { horizontal: number; vertical: number };
  /** SVG stroke: its width and the middle of its shape, in pixels of the `<svg>` box. */
  mark?: { width: number; x: number; y: number };
}

/** Which copy of a motion.pattern something is drawn in: the index in scene.layers of the pattern, and the one of the copy. */
export interface CopyPlace {
  layer: number;
  index: number;
}

/** One text as rendered in a frame. */
export interface MeasuredText {
  /** Absent outside a pattern. */
  copy?: CopyPlace;
  /** Index in composition.scenes. */
  scene: number;
  /** Index in scene.layers, null for what the template of the scene draws. */
  layer: number | null;
  /** `data-cf-text` pointer relative to the props, null when the element did not mark it. */
  prop: string | null;
  /** `data-cf-place` pointer, null when absent. */
  place: string | null;
  role: TextRole;
  maxLines: number | null;
  /** `data-cf-moves` pointer: the element carries this text across the edge of the screen. Absent when it does not. */
  moves?: string;
  /** Position among the texts with the same scene, layer and prop in this frame (axis labels share one prop). */
  ordinal: number;
  /** Text content, whitespace collapsed, at most 80 code points. */
  text: string;
  /** Rendered line boxes (font ascent to descent), unclipped, in layout pixels. */
  lines: Rect[];
  /** Font size after transforms, in layout pixels. */
  fontSize: number;
  fontWeight: number;
  /** Fill color: sRGB 0–255 and alpha 0–1. */
  color: [number, number, number, number];
  /** Product of the opacity of the text's parent and all its ancestors. */
  opacity: number;
  /** Intersection of the overflow clips of its ancestors inside the frame; null when nothing clips it. */
  clip: Rect | null;
  /** `-webkit-text-stroke-width` after transforms (0 = none). */
  strokeWidth: number;
  /** Present only when the text is not upright. */
  tilted?: TiltedText;
  /** Real line boxes of a tilted text, filled by the renderer (see withQuads). */
  quads?: Quad[];
}

/** A visible stroke: SVG geometry with a stroke, or an element border. */
export interface MeasuredStroke {
  copy?: CopyPlace;
  scene: number;
  layer: number | null;
  kind: 'svg' | 'border';
  /** Tag name, for the message (`path`, `line`, `div`). */
  tag: string;
  ordinal: number;
  /** Width in layout pixels after transforms. */
  width: number;
  bounds: Rect;
  opacity: number;
  tilted?: TiltedStroke;
}

/** A drawing with an object mark (runtime/object-marks.ts); the elements of one layer with one name are one object. */
export interface MeasuredObject {
  copy?: CopyPlace;
  scene: number;
  layer: number | null;
  name: string;
  /** It matters even when it stands still. */
  key: boolean;
  /** Middle of it in the world of the scene, when the scene has one. */
  at?: number[];
  /** Share of each caption (by its place path) that has this object right behind it, by what is drawn and not by the box. */
  behind?: Record<string, number>;
  bounds: Rect;
  opacity: number;
}

/** A copy of a motion.pattern with something painted in this frame. */
export interface MeasuredCopy extends CopyPlace {
  scene: number;
  /** Some of it is inside the frame. */
  inside: boolean;
  /** Its text with the largest share under what other copies paint. */
  covered?: { text: string; share: number };
}

export interface FrameMeasurement {
  frame: number;
  texts: MeasuredText[];
  strokes: MeasuredStroke[];
  objects?: MeasuredObject[];
}

export type LintSeverity = 'error' | 'warning';

/** Same shape as the validator issues (AnimationIssue), always with `frame`. */
export interface LintIssue {
  severity: LintSeverity;
  code: LintCode;
  path: string;
  message: string;
  frame: number;
  expected?: string;
  actual?: string;
  hint?: string;
}

/** Stable codes; renaming one is a contract change for every agent that reads them. */
export const LintCodes = {
  safeAreaMinimum: 'lint.safe_area.minimum',
  safeAreaConservative: 'lint.safe_area.conservative',
  safeAreaAd: 'lint.safe_area.ad',
  textTooSmall: 'lint.text.too_small',
  // Warning (15/12/2026): critical text or caption at 24–32 px (see SMALL_TEXT_WARNING_PX).
  textSmall: 'lint.text.small',
  strokeTooThin: 'lint.stroke.too_thin',
  flash: 'lint.flash',
  // Within the flash limit and still bad for people sensitive to light (lint/light.ts) (warnings).
  flashRed: 'lint.flash.red',
  flashSustained: 'lint.flash.sustained',
  flashStripes: 'lint.flash.stripes',
  contrastLow: 'lint.contrast.low',
  contrastNear: 'lint.contrast.near',
  textOverflow: 'lint.text.overflow',
  staticSegment: 'lint.static_segment',
  hookEmptyFirstFrame: 'lint.hook.empty_first_frame',
  // Static check of the renderer (lint/lottie-text.ts): text the DOM measurement cannot see (warning).
  lottieTextUnmeasured: 'lint.lottie.text_unmeasured',
  // What the entrance of a scene hides (lint/transition.ts), computed from the composition (warnings).
  transitionEventCovered: 'lint.transition.event_covered',
  transitionReadingTime: 'lint.transition.reading_time',
  // Two texts added over each other by a dissolve (lint/transition-texts.ts) (warning).
  transitionTextsMixed: 'lint.transition.texts_mixed',
  // A dark gradient the video turns into bands (lint/dark-gradient.ts) (warning).
  gradientBanding: 'lint.gradient.banding',
  // The caption over something that matters or that moves (lint/caption-objects.ts), and its change of tone inside a
  // sentence (lint/caption-tone.ts) (warnings).
  captionObjectOverlap: 'lint.caption.object_overlap',
  captionToneMidSentence: 'lint.caption.tone_mid_sentence',
  // Letters of a keyword against its pill (lint/caption-tone.ts) (warning).
  captionKeywordContrast: 'lint.caption.keyword_contrast',
  // What goes wrong only on the horizontal screen (lint/wide-screen.ts) (warnings).
  pictureCropped: 'lint.picture.cropped',
  textTouching: 'lint.text.touching',
  // Static template check (src/templates/static-checks.ts), computed from the
  // props before any capture and written to the same lint.json (warning).
  devBoardPenOverText: 'template.dev_board.pen_over_text',
  textWobble: 'lint.text.wobble',
  // What goes wrong in one copy of a motion.pattern and not in the drawing alone (lint/pattern.ts) (warnings).
  patternTextCovered: 'lint.pattern.text_covered',
  patternCopyOffScreen: 'lint.pattern.copy_off_screen',
} as const;

export type LintCode = (typeof LintCodes)[keyof typeof LintCodes];

export const LINT_CODES: readonly LintCode[] = Object.values(LintCodes);

/** Decoded capture: `channels` bytes per pixel (3 = RGB, 4 = RGBA), rows top to bottom. */
export interface PixelImage {
  width: number;
  height: number;
  channels: 3 | 4;
  data: Uint8Array;
}

/** What the scene-level rules need from the composition. */
export interface LintScene {
  startFrame: number;
  endFrame: number;
}
