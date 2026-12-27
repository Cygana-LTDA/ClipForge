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
 * How a brand moves (docs/planos/identidade-animacao-lotus.md). `path` is the trajectory of a part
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
export type GroundPattern = 'grid' | 'paths' | 'curves' | 'desk' | 'bench' | 'none';

/**
 * How a brand looks beyond its colors and fonts: texture, shape of the boxes and title treatment (the
 * colors of each ground are in BrandSurface). The four arms share palette and typeface, so whatever tells them apart must be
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
  card: { radius: number; borderWidth: number };
  /** Pills and tags; 999 is a full pill. */
  pill: { radius: number };
  ground: { pattern: GroundPattern; glow: { corner: GlowCorner; radius: number } };
}

/**
 * Grounds a scene can ask for, by the name the kit gives them (`light`, `accent`, `gray`…). `dark` exists
 * in every kit and is the default. The list is open: a new ground is a key in `surfaces` of one kit.
 */
export type SurfaceName = string;

/**
 * How the word that matters stands out in a title: by color, or inside a shape from the brand's craft
 * (`key` of a keyboard, `cut` slanted, `tag` of a cable, `pill`), filled with the `block` pair.
 */
export type KeywordShape = 'color' | 'key' | 'cut' | 'tag' | 'pill';

/** Filled caption: what is written, on what. `ring` separates it from a ground made of many colors. */
export interface CaptionPair {
  fill: string;
  ink: string;
  ring?: { color: string; width: number };
}

/**
 * Colors that belong together on one ground. An element never assumes a dark ground: it asks for a role
 * (`useSurface()`) or for a neutral token (`useColor('fg')`), and both follow the surface of the scene
 * (surfaces.ts). Colors are tokens of the kit or #RRGGBB.
 */
export interface BrandSurface {
  ground: string;
  /** Text, and secondary text. */
  ink: string;
  inkSoft: string;
  /** The word or number that stands out. */
  accent: string;
  /** Accent lines: divider, ring, route, outline. */
  outline: string;
  /** What is off or yet to come: rail, empty step. */
  track: string;
  /** Cards have inks of their own: a white card on a red ground is not written in the white of the ground. */
  card: { fill: string; ink: string; inkSoft: string; accent: string; borderColor: string; borderAlpha: number };
  /** Second tone of the ground, for a large still area: table top, wall, floor. */
  plane: string;
  /** Hard shadow of an object that rests on it. */
  shadow: string;
  keyword: KeywordShape;
  /** Full block, pill and marker band, and what is written on them. */
  block: { fill: string; ink: string };
  /** Caption pill by phase of the story (`tone` of text.caption v2). */
  caption: { problem: CaptionPair; solution: CaptionPair };
  /** Lines of the ground's pattern. */
  texture: { color: string; alpha: number };
  /** Only when it is not the pattern of `look.ground`. */
  pattern?: GroundPattern;
  glow: { color: string; alpha: number };
  /** White light from above, like a workbench lamp: opacity at the top, 0 for none. */
  topLight: number;
  /** Which version of the logo reads here (logos.data.ts). */
  logo: string;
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
  surfaces: { dark: BrandSurface } & { [name: SurfaceName]: BrandSurface };
}
