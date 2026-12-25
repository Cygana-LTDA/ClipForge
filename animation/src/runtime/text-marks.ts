/**
 * Text marks: data attributes an element puts on the box that draws a text,
 * so the layout lint (src/lint, docs/index.html#animacao-lint) can tie what it
 * measures on the rendered frame back to the prop an agent has to change.
 *
 * They never change pixels (golden hashes stay the same) and nothing in the
 * runtime reads them while drawing. A text without a mark is still linted as
 * `critical`, with the path of its scene or layer props.
 *
 * - `data-cf-text`: JSON Pointer of the prop that holds or produces the text,
 *   relative to the props of the scene (template) or layer (element), e.g.
 *   `/title` or `/metrics/2/title`. It may name an absent optional prop: an
 *   issue path, like the validator's, is where the value should be.
 * - `data-cf-place`: pointer of the prop that decides where the text sits
 *   (e.g. `/layout`), used for safe-area issues; the text pointer otherwise.
 * - `data-cf-role`: how the safe-area and contrast rules treat the text
 *   (see TextRole).
 * - `data-cf-max-lines`: `maxLines` of the prop in the manifest; the lint
 *   compares it with the lines actually rendered after wrapping.
 * - `data-cf-moves`: the element itself carries this text in from outside the
 *   screen, or out of it; pointer of the prop that says for how long
 *   (`/scroll`). The lint then follows it frame by frame and lets it cross the
 *   margins under the rules of a passage (src/lint/passage.ts). It excuses no
 *   text that stops outside.
 */

/**
 * - `critical` (default): content the viewer must read (title, value, pill).
 *   Error outside the minimum safe area, warning outside the conservative one.
 * - `caption`: subtitles. Same as critical, but may go down to y = 1300 before
 *   the conservative warning (docs/index.html#animacao-lint).
 * - `secondary`: supporting labels (axis ticks, scale, source line). Error
 *   outside the minimum area only; no conservative warning.
 * - `decorative`: text used as texture (watermarks, ghost words). Minimum area
 *   and size still apply; contrast and the conservative area do not.
 */
export type TextRole = 'critical' | 'caption' | 'secondary' | 'decorative';

export const TEXT_ROLES: readonly TextRole[] = ['critical', 'caption', 'secondary', 'decorative'];

export const TEXT_MARK_ATTRIBUTES = {
  prop: 'data-cf-text',
  place: 'data-cf-place',
  role: 'data-cf-role',
  maxLines: 'data-cf-max-lines',
  moves: 'data-cf-moves',
} as const;

export interface TextMark {
  /** Pointer relative to the scene or layer props (`/title`). */
  prop: string;
  /** Pointer of the prop that positions the text (`/layout`). */
  place?: string;
  role?: TextRole;
  maxLines?: number;
  /** Pointer of the prop with the duration of the movement that brings the text from outside the screen (`/scroll`). */
  moves?: string;
}

export type TextMarkAttributes = { [key: `data-cf-${string}`]: string };

/** Escapes one JSON Pointer segment (RFC 6901). */
export function pointerSegment(segment: string | number): string {
  return String(segment).replace(/~/g, '~0').replace(/\//g, '~1');
}

/** `joinPointer('/metrics/2', 'title')` → `/metrics/2/title`; `joinPointer('', 'title')` → `/title`. */
export function joinPointer(base: string, ...segments: (string | number)[]): string {
  return base + segments.map((segment) => '/' + pointerSegment(segment)).join('');
}

/** Attributes to spread on the element that directly wraps the text. */
export function textMark(mark: TextMark | undefined | null): TextMarkAttributes {
  if (!mark) return {};
  const attributes: TextMarkAttributes = { [TEXT_MARK_ATTRIBUTES.prop]: mark.prop };
  if (mark.place !== undefined) attributes[TEXT_MARK_ATTRIBUTES.place] = mark.place;
  if (mark.role !== undefined && mark.role !== 'critical') attributes[TEXT_MARK_ATTRIBUTES.role] = mark.role;
  if (mark.maxLines !== undefined) attributes[TEXT_MARK_ATTRIBUTES.maxLines] = String(mark.maxLines);
  if (mark.moves !== undefined) attributes[TEXT_MARK_ATTRIBUTES.moves] = mark.moves;
  return attributes;
}
