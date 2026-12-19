/** Pure helpers of keyword-pill.scene (no React). */

import { interpolate } from '../../time/interpolate.ts';

export type HookToken = { kind: 'word'; text: string; keyword: boolean } | { kind: 'break' };

/**
 * Splits the hook's `[[keyword]]` markup into drawing tokens: plain text
 * becomes one token per word (so lines wrap between words), a keyword stays
 * ONE token (the pill wraps the whole phrase) and a line break stays a break.
 * The validator already guarantees the markup (parseRichText); an unbalanced
 * marker here would only mean the document skipped validation, and is drawn
 * as plain text instead of throwing.
 */
export function hookTokens(source: string): HookToken[] {
  const tokens: HookToken[] = [];
  const pushPlain = (text: string) => {
    const lines = text.split('\n');
    lines.forEach((line, index) => {
      if (index > 0) tokens.push({ kind: 'break' });
      for (const word of line.split(/\s+/)) if (word.length > 0) tokens.push({ kind: 'word', text: word, keyword: false });
    });
  };
  let rest = source;
  while (rest.length > 0) {
    const open = rest.indexOf('[[');
    const close = open === -1 ? -1 : rest.indexOf(']]', open + 2);
    if (open === -1 || close === -1) {
      pushPlain(rest);
      break;
    }
    pushPlain(rest.slice(0, open));
    const keyword = rest.slice(open + 2, close).trim();
    if (keyword.length > 0) tokens.push({ kind: 'word', text: keyword, keyword: true });
    rest = rest.slice(close + 2);
  }
  return tokens;
}

/** Hook font size by length (decided from props, no measurement). */
export function hookFontSize(visibleLength: number): number {
  if (visibleLength <= 16) return 112;
  if (visibleLength <= 32) return 96;
  if (visibleLength <= 48) return 84;
  return 72;
}

/** Brightness of the hook (0–1): full until `showFrames`, then down to `dimTo` percent over `dimFrames`. */
export function hookBrightness(frame: number, showFrames: number, dimFrames: number, dimTo: number): number {
  return interpolate(frame, [showFrames, showFrames + dimFrames], [1, dimTo / 100]);
}

/**
 * `#RRGGBB` darkened toward black by `factor` (1 = unchanged, 0 = black), as an OPAQUE color. The hook "dims" by
 * darkening its colors, never by alpha or `opacity`: translucent text (a group `opacity`, or `rgba` colors) in the
 * same page made the antialiasing of the caption's translucent text-shadow differ with the previous frame drawn
 * (seek order) in chrome-headless-shell, breaking the double-render determinism of docs/index.html#animacao-pacote.
 */
export function shade(hex: string, factor: number): string {
  const value = hex.replace('#', '');
  const k = Math.min(Math.max(factor, 0), 1);
  const channel = (offset: number) => Math.round(Number.parseInt(value.slice(offset, offset + 2), 16) * k).toString(16).padStart(2, '0');
  return `#${channel(0)}${channel(2)}${channel(4)}`.toUpperCase();
}
