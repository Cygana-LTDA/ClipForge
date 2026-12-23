// What a sheet shows, decided from the document alone (no browser).
import { ExampleError } from './example-error.ts';

/** Up to nine frames spread over the piece, with the first and the last. */
export function spreadFrames(durationFrames: number, count = 9): number[] {
  const last = durationFrames - 1;
  const steps = Math.min(count, durationFrames) - 1;
  return steps <= 0 ? [0] : Array.from({ length: steps + 1 }, (_, i) => Math.round((i * last) / steps));
}

export function parseFrames(text: string): number[] {
  const frames = text.split(',').map((item) => Number(item.trim() === '' ? Number.NaN : item));
  if (!frames.every((frame) => Number.isInteger(frame) && frame >= 0)) throw new ExampleError(`--frames precisa de quadros inteiros separados por vírgula, como 0,30,60 (recebi "${text}").`);
  return [...new Set(frames)].sort((a, b) => a - b);
}

export function checkFrames(frames: readonly number[], durationFrames: number): void {
  const outside = frames.filter((frame) => frame >= durationFrames);
  if (outside.length > 0) throw new ExampleError(`quadro(s) ${outside.join(', ')} fora do documento, que vai do 0 ao ${durationFrames - 1}.`);
}
