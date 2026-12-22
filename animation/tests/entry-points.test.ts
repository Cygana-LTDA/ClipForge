// `npm test` never runs the golden harness (it needs the browser) nor most scripts, so a broken file there used to
// reach a commit unseen. Bundling in memory finds a syntax error, a missing file and a missing export in all of them.
import { readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { build } from 'esbuild';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const scripts = readdirSync(join(packageRoot, 'scripts')).filter((name) => name.endsWith('.ts')).map((name) => `scripts/${name}`);

const golden = readdirSync(join(packageRoot, 'tests', 'golden')).filter((name) => name.endsWith('.ts')).map((name) => `tests/golden/${name}`);

const compile = (entry: string, platform: 'node' | 'browser') =>
  build({
    absWorkingDir: packageRoot,
    entryPoints: [entry],
    bundle: true,
    write: false,
    format: 'esm',
    platform,
    jsx: 'automatic',
    logLevel: 'silent',
    ...(platform === 'node' ? { packages: 'external' as const } : {}),
  });

test('the page of the golden harness compiles', () => compile('tests/golden/page-entry.tsx', 'browser'));

for (const entry of [...golden, ...scripts]) {
  test(`${entry} compiles`, () => compile(entry, 'node'));
}
