/**
 * Brand tokens. A brand is code in this package: colors, the local font files
 * of its kit, default motion values, its gesture and its look. The manifest
 * publishes the colors and fonts (with the font file's SHA-256) so the API can
 * check that every font is on disk before rendering; there is no fallback family.
 */

import type { ManifestBrandFont } from '../manifest/types.ts';

export type BrandFont = ManifestBrandFont & {
  /** License of the font file, for the record (fonts are never downloaded). */
  license: string;
};

export interface BrandMotion {
  /** Default entrance length, in frames at 30 fps. */
  enterFrames: number;
  /** Default cubic-bezier control points for entrances (CSS order). */
  enterCurve: [number, number, number, number];
  /** Default spring for "pop" entrances. */
  spring: { mass: number; stiffness: number; damping: number };
}

/**
 * How a brand moves (docs/identidade-animacao-lotus.md). `path` is the trajectory of a part
 * that enters; gesture.ts turns it into offsets. The gestures are a proposal the user may
 * change: every number of a brand's movement lives in its `<brand>.ts`, and no element
 * repeats one, so a change here reaches all of them.
 */
export interface BrandGesture {
  /**
   * - `radial`: each part comes from its own direction toward a center (Lotus);
   * - `cell`: one grid cell, straight, along one axis (Pixel);
   * - `mask`: the part does not move, a round mask opens over it (Cygana);
   * - `elbow`: along a line with a 45° elbow (AtomX);
   * - `drop`: short and vertical, from above (Shiva Labs);
   * - `arc`: from alternating sides, in a curve (IRISAC).
   */
  path: 'radial' | 'cell' | 'mask' | 'elbow' | 'drop' | 'arc';
  /** Frames between the starts of two parts. */
  staggerFrames: number;
  /** Length of the trajectory, px (0 for `mask`). */
  travelPx: number;
  /** Which part starts first (gesture.ts, gestureRanks). */
  order: 'outside-in' | 'reading' | 'inside-out' | 'trident';
  /** `spring` arrives with the brand's spring (a light breath); `curve` with `motion.enterCurve`. */
  settle: 'curve' | 'spring';
  exitFrames: number;
  /** Trajectory of the exit, px, run backwards from the resting place. */
  exitTravelPx: number;
  /** The part fades (linear) while it leaves; otherwise it leaves whole and is cut. */
  exitFade: boolean;
  /** One text replaced by another in the same place (text.word-rotate). `px` 0 swaps with the mask. */
  swap: { frames: number; px: number };
}

export type GlowCorner = 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right';

/** Kinds of texture `texture.brand-ground` can draw; a new kind is one more entry in its `patterns.ts`. */
export type GroundPattern = 'grid' | 'paths' | 'curves' | 'none';

/**
 * How a brand looks beyond its colors and fonts: ground, shape of the boxes, place of the accent and
 * title treatment. The four arms share palette and typeface, so whatever tells them apart must be
 * changeable HERE, in the kit: an element reads these and never decides one of them by itself.
 */
export interface BrandLook {
  title: {
    /** The manual's SemiBold in Exo 2, Bold in Urbanist. Measured in advances.data.ts: a new weight needs scripts/build-glyph-advances.ts. */
    weight: number;
    /** Letter spacing in em, for titles laid out by CSS (letters placed one by one use the measured advances). */
    tracking: number;
  };
  /** Cards, windows and blocks. */
  card: { radius: number; surface: string; borderColor: string; borderAlpha: number; borderWidth: number };
  /** Pills and tags; 999 is a full pill. */
  pill: { radius: number; fill: string; ink: string };
  /** Where the accent goes: color tokens of the kit. */
  accent: { text: string; fill: string; line: string };
  ground: {
    pattern: GroundPattern;
    /** Opacity of the pattern's white lines. */
    lineAlpha: number;
    glow: { corner: GlowCorner; radius: number; alpha: number; color: string };
    /** White light from above, like a workbench lamp: opacity at the top, 0 for none. */
    topLight: number;
  };
}

export interface Brand {
  id: string;
  name: string;
  /** Token -> #RRGGBB. Must include bg, fg, accent and muted. */
  colors: Record<string, string>;
  /** Must include the tokens display and body. */
  fonts: BrandFont[];
  /** Not part of the manifest contract: only templates and elements read these. */
  motion: BrandMotion;
  gesture: BrandGesture;
  look: BrandLook;
}
