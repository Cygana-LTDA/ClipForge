// What dist/ was built from: one hash of every file under src/, written by the two builds to dist/animation.sources.json.
// The API makes the same hash (AnimationTools.StaleBuild) and says when dist/ is behind the code; without it, an element
// that exists in the code is refused as unknown and nobody knows why.
//
// Line by line, so that both sides agree on every machine: files in ordinal order of their path with `/`, and for each
// one `<path>\n<sha256 of its bytes without \r>\n` (Git may check the same text out with CRLF).
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';

const sha256 = (data: Buffer | string) => createHash('sha256').update(data).digest('hex');

export function sourceStamp(folder: string): string {
  const files = readdirSync(folder, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map((entry) => join(entry.parentPath, entry.name).slice(folder.length + 1).replaceAll('\\', '/'))
    .sort((a, b) => (a < b ? -1 : 1));
  return sha256(files.map((file) => `${file}\n${sha256(Buffer.from(readFileSync(join(folder, file)).filter((byte) => byte !== 13)))}\n`).join(''));
}

/** Records what one of the two builds read; the other one keeps what it recorded. */
export function writeSourceStamp(packageRoot: string, build: 'manifest' | 'runtime'): void {
  const path = join(packageRoot, 'dist', 'animation.sources.json');
  let stamps: Record<string, string> = {};
  try {
    stamps = JSON.parse(readFileSync(path, 'utf8')) as Record<string, string>;
  } catch {
    // The first build, or a file cut in half: the build that is missing counts as old.
  }
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, `${JSON.stringify({ manifest: stamps.manifest, runtime: stamps.runtime, [build]: sourceStamp(join(packageRoot, 'src')) }, null, 2)}\n`);
}
