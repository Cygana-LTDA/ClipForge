/** Reading of the parts of an animated value (track.ts): what is asked of every field, with the codes both languages give. */
import type { TrackErrorCode } from './track.ts';

export type Fields = Record<string, unknown>;
export type Report = (code: TrackErrorCode, path: string, message: string) => void;

/** Frames, words, passes and seeds are Int32 in C#. */
export const MAX_INDEX = 2147483647;

export const isObject = (value: unknown): value is Fields => typeof value === 'object' && value !== null && !Array.isArray(value);
export const has = (fields: Fields, key: string) => Object.hasOwn(fields, key);
export const isIndex = (value: unknown): value is number => Number.isInteger(value) && (value as number) >= 0 && (value as number) <= MAX_INDEX;
export const isNotFinite = (value: unknown) => typeof value === 'number' && !Number.isFinite(value);

/** A literal such as 1e400, where a number is read: the code every other field of a document gives. */
export function reportNotFinite(path: string, report: Report): void {
  report('number.not_finite', path, 'O número não cabe num double finito.');
}

export function unknownKeys(fields: Fields, allowed: readonly string[], path: string, report: Report): void {
  for (const key of Object.keys(fields)) {
    if (allowed.includes(key)) continue;
    const pointer = key.replaceAll('~', '~0').replaceAll('/', '~1');
    report('track.unknown_key', `${path}/${pointer}`, `A propriedade «${key}» não existe aqui. Use ${allowed.join(', ')}.`);
  }
}

/** A required number that passes `good`; undefined after reporting `code` with what the field takes. */
export function readNumber(fields: Fields, key: string, path: string, good: (value: number) => boolean, code: TrackErrorCode, message: string, report: Report): number | undefined {
  const value = fields[key];
  if (isNotFinite(value)) reportNotFinite(`${path}/${key}`, report);
  else if (typeof value === 'number' && good(value)) return value;
  else report(code, `${path}/${key}`, message);
  return undefined;
}
