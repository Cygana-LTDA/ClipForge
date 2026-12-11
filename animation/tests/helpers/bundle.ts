// Node's type stripping does not compile JSX, so tests that need React
// components bundle a .tsx entry with esbuild (already a dev dependency) into a
// temporary CommonJS file and import it.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { packageRoot } from './fixtures.ts';

export async function importTsx<T>(entry: string): Promise<T> {
  const result = await build({
    absWorkingDir: packageRoot,
    entryPoints: [entry],
    bundle: true,
    write: false,
    format: 'cjs',
    platform: 'node',
    target: ['node22'],
    jsx: 'automatic',
    define: { 'process.env.NODE_ENV': '"production"' },
    logLevel: 'silent',
  });
  const dir = mkdtempSync(join(tmpdir(), 'clipforge-animation-test-'));
  const file = join(dir, 'entry.cjs');
  writeFileSync(file, result.outputFiles[0].text);
  const module = await import(pathToFileURL(file).href);
  // Loaded into memory; the temporary file is no longer needed.
  rmSync(dir, { recursive: true, force: true });
  return (module.default ?? module) as T;
}
