/** Pure layout of brand.sign-off. */
import type { BrandLogo } from '../../../brand/logos.data.ts';

/** Frames after the cut in which the slogan and the site start. */
export const SLOGAN_AT = 6;
export const SITE_AT = 10;

/** Center of the frame; 680 px of text around it stay inside the conservative safe area (200 px on the right). */
export const CENTER_X = 540;

/** Height of the logo in video, px (identity document, "Logotipo e encerramento"): vertical, horizontal, symbol. */
const VERTICAL = 200;
const HORIZONTAL = 72;
const SYMBOL = 64;

/** Size in px; the ratio is the file's, so the logo is never distorted. */
export function logoBox(logo: BrandLogo, variant: 'primary' | 'symbol'): { width: number; height: number } {
  const ratio = logo.width / logo.height;
  const height = variant === 'symbol' ? SYMBOL : ratio > 2.5 ? HORIZONTAL : VERTICAL;
  return { width: height * ratio, height };
}
