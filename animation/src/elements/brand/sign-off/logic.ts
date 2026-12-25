/** Pure layout of brand.sign-off. */
import type { BrandLogo } from '../../../brand/logos.data.ts';
import { balanced, placeWords, type TypeFace } from '../../text/shared/glyphs.ts';

/** Frames after the cut in which the slogan and the site start. */
export const SLOGAN_AT = 6;
export const SITE_AT = 10;

/** Center of the frame; 680 px of text around it stay inside the conservative safe area (200 px on the right). */
export const CENTER_X = 540;

/** Height of the logo in video, px (identity document, "Logotipo e encerramento"): vertical, horizontal, symbol. */
const VERTICAL = 200;
const HORIZONTAL = 72;
const SYMBOL = 64;
/** The same on the wide screen, where the logo has its own side of the frame. */
const WIDE = { vertical: 300, horizontal: 124, symbol: 200 } as const;

/** The slogan beside the logo on the wide screen, px, and the widest it gets. */
export const WIDE_SLOGAN_SIZE = 64;
const WIDE_SLOGAN = 960;

/** Width of its box: that of its own lines, because a wider box leaves an empty side and pushes the logo off the middle. The title table is a little wider than the slogan's weight, so the lines stay the same. */
export function wideSloganWidth(face: TypeFace, slogan: string): number {
  const lines = slogan.split('\n').flatMap((part) => balanced(WIDE_SLOGAN, (room) => placeWords(face, part.split(' '), WIDE_SLOGAN_SIZE, room)));
  return Math.min(WIDE_SLOGAN, Math.ceil(Math.max(...lines.map(({ width }) => width))));
}

/** Size in px; the ratio is the file's, so the logo is never distorted. */
export function logoBox(logo: BrandLogo, variant: 'primary' | 'symbol', horizontal = false): { width: number; height: number } {
  const ratio = logo.width / logo.height;
  if (horizontal) {
    const height = variant === 'symbol' ? WIDE.symbol : ratio > 2.5 ? WIDE.horizontal : WIDE.vertical;
    return { width: height * ratio, height };
  }
  const height = variant === 'symbol' ? SYMBOL : ratio > 2.5 ? HORIZONTAL : VERTICAL;
  return { width: height * ratio, height };
}
