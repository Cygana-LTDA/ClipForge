/**
 * audio.narration.captionFixes (v2): what the caption writes for one word of the transcript, by its index
 * (docs/index.html#animacao-legendas). The transcript, the index and the time of the word never change. Twin of
 * AnimationDocumentValidation.CaptionFixes.cs; both run animation/fixtures/documents.
 */

import type { JsonNode, JsonObjectNode } from './json.ts';
import type { IssueList } from './issues.ts';
import { INT32_MAX, type Reader } from './reader.ts';

export interface CaptionFix {
  /** Pointer of the entry, for the issues that need the transcript. */
  path: string;
  word: number;
  /** null: the word is not written. */
  text: string | null;
}

/** Every word of a 20 min narration, with room. */
export const MAX_CAPTION_FIXES = 6000;
export const MAX_CAPTION_FIX_TEXT = 80;
const FIX_KEYS = ['word', 'text', 'hide'] as const;
// The control characters of .NET's char.IsControl.
const CONTROL = /[\u0000-\u001f\u007f-\u009f]/u;

export function readCaptionFixes(read: Reader, narration: JsonObjectNode, narrationPath: string): CaptionFix[] {
  const path = `${narrationPath}/captionFixes`;
  const list = read.array(narration.map.get('captionFixes'), path);
  if (!list || !read.arrayLength(list, path, 0, MAX_CAPTION_FIXES)) return [];
  const seen = new Set<number>();
  return list.items.flatMap((item, i) => {
    const fix = readFix(read, item, `${path}/${i}`);
    if (!fix) return [];
    if (seen.has(fix.word)) read.issues.error('schema.duplicate', `${fix.path}/word`, `A palavra ${fix.word} já tem uma correção.`, { actual: fix.word });
    seen.add(fix.word);
    return [fix];
  });
}

function readFix(read: Reader, node: JsonNode, path: string): CaptionFix | null {
  const item = read.object(node, path);
  if (!item) return null;
  const errors = read.issues.errorCount;
  read.closed(item, path, FIX_KEYS);
  const word = read.integer(item, 'word', path, { required: true, min: 0, max: INT32_MAX });
  // One line of visible text: a caption word made of spaces or with a line break would break the block it is in.
  const text = read.string(item, 'text', path, { minLength: 1, maxLength: MAX_CAPTION_FIX_TEXT, format: (value) => !CONTROL.test(value) && value === value.trim(), formatName: 'uma linha, sem espaço nas pontas' });
  const hide = read.boolean(item, 'hide', path);
  if (item.map.has('text') === item.map.has('hide') || hide === false) {
    read.issues.error('audio.narration.caption_fix_ambiguous', path, 'Uma correção traz text ou hide: true, um dos dois.');
  }
  return read.issues.errorCount === errors && word !== undefined ? { path, word, text: text ?? null } : null;
}

/** The words of the transcript exist only after the lookups, so the range is checked last. */
export function checkCaptionFixRange(issues: IssueList, fixes: readonly CaptionFix[], words: number): void {
  for (const { path, word } of fixes) {
    if (word >= words) {
      issues.error('audio.narration.caption_fix_out_of_range', `${path}/word`, `A transcrição não tem a palavra ${word}.`, {
        expected: { min: 0, max: words - 1 },
        actual: word,
      });
    }
  }
}
