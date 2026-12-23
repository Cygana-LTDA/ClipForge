// The hashes of the captured frames of two renders. The files also hold the environment of the run, which changes from
// one run to the next, so comparing them whole always finds a difference.
import { readFileSync } from 'node:fs';
import { ExampleError } from './example-error.ts';

export type FrameHashes = Map<number, string>;

/** Reads the file of `render:example --hashes` (a list) or of a golden suite (an object by frame). */
export function parseFrameHashes(text: string, name: string): FrameHashes {
  let frames: unknown;
  try {
    frames = (JSON.parse(text) as { frames?: unknown } | null)?.frames;
  } catch {
    throw new ExampleError(`${name} não é JSON válido.`);
  }
  const entries = Array.isArray(frames)
    ? frames.map((item): [unknown, unknown] => [item?.frame, item?.sha256])
    : Object.entries((frames ?? {}) as Record<string, unknown>).map(([frame, hash]): [unknown, unknown] => [Number(frame), hash]);
  if (entries.length === 0 || !entries.every(([frame, hash]) => Number.isInteger(frame) && typeof hash === 'string')) {
    throw new ExampleError(`${name} não tem os hashes dos quadros em "frames".`);
  }
  return new Map(entries as [number, string][]);
}

export const readFrameHashes = (path: string): FrameHashes => parseFrameHashes(readFileSync(path, 'utf8'), path);

export interface FrameComparison {
  /** Frames both files have. */
  compared: number;
  different: number[];
  /** Frames only one of the files has: neither equal nor different. */
  onlyFirst: number[];
  onlySecond: number[];
}

export function compareFrameHashes(first: FrameHashes, second: FrameHashes): FrameComparison {
  const ascending = (frames: Iterable<number>) => [...frames].sort((a, b) => a - b);
  const both = ascending(first.keys()).filter((frame) => second.has(frame));
  return {
    compared: both.length,
    different: both.filter((frame) => first.get(frame) !== second.get(frame)),
    onlyFirst: ascending(first.keys()).filter((frame) => !second.has(frame)),
    onlySecond: ascending(second.keys()).filter((frame) => !first.has(frame)),
  };
}

/** `psnr_avg` by frame from the `stats_file` of FFmpeg's psnr filter, whose `n` starts at 1. Infinity: equal pixels. */
export function parsePsnr(stats: string): Map<number, number> {
  const values = new Map<number, number>();
  for (const line of stats.split(/\r?\n/)) {
    const match = /^n:(\d+)\s.*\bpsnr_avg:(\S+)/.exec(line);
    if (match) values.set(Number(match[1]) - 1, match[2] === 'inf' ? Number.POSITIVE_INFINITY : Number(match[2]));
  }
  return values;
}

export const formatPsnr = (value: number | undefined): string =>
  value === undefined ? '?' : value === Number.POSITIVE_INFINITY ? 'igual no vídeo' : `${value.toFixed(1).replace('.', ',')} dB`;
