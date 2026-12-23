import { constants, copyFileSync, existsSync, mkdirSync, renameSync, rmSync } from 'node:fs';
import { basename, dirname, extname, join } from 'node:path';
import { ExampleError } from './example-error.ts';

/** `video.mp4` → `video.anterior-1.mp4`, or the next number that is free. */
export function previousPath(path: string): string {
  const extension = extname(path);
  for (let n = 1; ; n++) {
    const candidate = join(dirname(path), `${basename(path, extension)}.anterior-${n}${extension}`);
    if (!existsSync(candidate)) return candidate;
  }
}

/** Refuses a path already taken before any work starts. */
export function checkFree(path: string, replace: boolean): void {
  if (!replace && existsSync(path)) throw new ExampleError(`já existe: ${path} (--replace guarda o anterior com outro nome)`);
}

/**
 * Puts a finished file in its place. Without `replace` a file that is there is never touched, not even one that
 * appeared while this run waited in the queue. With it, the old file is renamed only after the new one is whole and
 * next to it, and comes back if the last step fails. Returns where the old file went.
 */
export function placeResult(from: string, to: string, replace: boolean): string | null {
  mkdirSync(dirname(to), { recursive: true });
  if (!replace) {
    try {
      copyFileSync(from, to, constants.COPYFILE_EXCL);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'EEXIST') checkFree(to, false);
      throw error;
    }
    return null;
  }
  const incoming = `${to}.${process.pid}.novo`;
  let previous: string | null = null;
  try {
    copyFileSync(from, incoming);
    if (existsSync(to)) {
      const kept = previousPath(to);
      renameSync(to, kept);
      previous = kept;
    }
    renameSync(incoming, to);
    return previous;
  } catch (error) {
    rmSync(incoming, { force: true });
    if (previous !== null && !existsSync(to)) renameSync(previous, to);
    throw error;
  }
}
