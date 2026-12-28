/** Pure helpers of keyword-pill.scene (no React). */

import { interpolate } from '../../time/interpolate.ts';

/** `lead` and `tail`: what the author wrote against the keyword with no space (a comma, a parenthesis), of the versions that keep it there. */
export type HookToken = { kind: 'word'; text: string; keyword: boolean; lead?: string; tail?: string } | { kind: 'break' };

/** White space that breaks a line: not the spaces that hold two words together (U+00A0, U+202F). */
const BREAKING_SPACE = /[^\S\u00A0\u202F]+/u;

/**
 * Splits the hook's `[[keyword]]` markup into drawing tokens: plain text
 * becomes one token per word (so lines wrap between words), a keyword stays
 * ONE token (the pill wraps the whole phrase) and a line break stays a break.
 * The validator already guarantees the markup (parseRichText); an unbalanced
 * marker here would only mean the document skipped validation, and is drawn
 * as plain text instead of throwing.
 *
 * `glued`: what touches the keyword stays with it instead of becoming a word of its own, and a space that does not
 * break holds its two words. The versions published before it do neither.
 */
export function hookTokens(source: string, glued = false): HookToken[] {
  const tokens: HookToken[] = [];
  let lead = '';
  const pushPlain = (text: string, last: boolean) => {
    const lines = text.split('\n');
    if (glued) {
      const previous = tokens.at(-1);
      if (previous?.kind === 'word' && previous.keyword) {
        const [tail] = lines[0].split(BREAKING_SPACE);
        if (tail !== '') previous.tail = tail;
        lines[0] = lines[0].slice(tail.length);
      }
      if (!last) {
        const end = lines.length - 1;
        lead = lines[end].split(BREAKING_SPACE).at(-1)!;
        lines[end] = lines[end].slice(0, lines[end].length - lead.length);
      }
    }
    lines.forEach((line, index) => {
      if (index > 0) tokens.push({ kind: 'break' });
      for (const word of line.split(glued ? BREAKING_SPACE : /\s+/)) if (word.length > 0) tokens.push({ kind: 'word', text: word, keyword: false });
    });
  };
  let rest = source;
  while (rest.length > 0) {
    const open = rest.indexOf('[[');
    const close = open === -1 ? -1 : rest.indexOf(']]', open + 2);
    if (open === -1 || close === -1) {
      pushPlain(rest, true);
      break;
    }
    pushPlain(rest.slice(0, open), false);
    const keyword = rest.slice(open + 2, close).trim();
    if (keyword.length > 0) tokens.push({ kind: 'word', text: keyword, keyword: true, ...(lead !== '' && { lead }) });
    lead = '';
    rest = rest.slice(close + 2);
  }
  return tokens;
}

/** The text of the tokens as it is read, for its length. */
export function hookText(tokens: readonly HookToken[]): string {
  return tokens.map((token) => (token.kind === 'word' ? `${token.lead ?? ''}${token.text}${token.tail ?? ''}` : '')).join(' ');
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
