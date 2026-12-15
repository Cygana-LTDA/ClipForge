/**
 * Brand tokens. A brand is code in this package: colors, the local font files
 * of its kit and default motion values. The manifest publishes the colors and
 * fonts (with the font file's SHA-256) so the API can check that every font is
 * on disk before rendering; there is no fallback family.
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

export interface Brand {
  id: string;
  name: string;
  /** Token -> #RRGGBB. Must include bg, fg, accent and muted. */
  colors: Record<string, string>;
  /** Must include the tokens display and body. */
  fonts: BrandFont[];
  /** Not part of the manifest contract: only templates read these. */
  motion: BrandMotion;
}
