// `constraints.perspective` (docs/index.html#animacao-manifesto) decides where the render opens a fresh page, so a
// component that draws in perspective without declaring it would silently lose the repeatable render.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { build } from 'esbuild';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { packageRoot } from './helpers/fixtures.ts';

/** What makes the browser project with depth. An affine `matrix(…)` and a point already projected into a path do not. */
const PERSPECTIVE = /matrix3d\(|\bperspective\(|\bperspective:(?!\s*true\b)|\brotate[XY]\(|\brotate3d\(|preserve-3d/;

/** The code a component really ships: bundled, so shared helpers count only when used and comments never do. */
async function shippedCode(contents: string): Promise<string> {
  const result = await build({
    stdin: { contents, resolveDir: join(packageRoot, 'src', 'catalog'), loader: 'ts' },
    bundle: true, write: false, format: 'esm', platform: 'node', packages: 'external', jsx: 'automatic', legalComments: 'none', logLevel: 'silent',
  });
  return result.outputFiles[0].text;
}

test('every template and element that draws in perspective declares it, and only those', async () => {
  const registry = readFileSync(join(packageRoot, 'src', 'catalog', 'components.ts'), 'utf8');
  const imports = new Map([...registry.matchAll(/^import \{([^}]+)\} from '([^']+)';/gm)].flatMap(([, names, path]) =>
    names.split(',').map((name) => name.trim()).filter(Boolean).map((name) => [name, path] as const)));
  const pairs = [...registry.matchAll(/^\s+\[(\w+), (\w+)\],/gm)];
  assert.equal(pairs.length, templateEntries.length + elementEntries.length);
  await Promise.all(pairs.map(async ([, entryName, component]) => {
    const load = (name: string) => `export { ${name} } from '${imports.get(name)}';`;
    const { [entryName]: entry } = await import(new URL(imports.get(entryName)!, new URL('../src/catalog/', import.meta.url)).href);
    const draws = PERSPECTIVE.test(await shippedCode(load(component)));
    assert.equal(entry.constraints.perspective === true, draws, `${entry.id}@${entry.version}: ${draws ? 'desenha em perspectiva sem declarar' : 'declara perspectiva e não desenha'} constraints.perspective`);
  }));
});

test('the detector sees the ways a component can project', async () => {
  assert.match(await shippedCode('export const a = (m: string) => `matrix3d(${m})`;'), PERSPECTIVE);
  assert.doesNotMatch(await shippedCode('// never matrix3d(here)\nexport const a = 1;'), PERSPECTIVE);
  for (const code of ['`matrix3d(${m})`', '{ perspective: 900 }', '"perspective(900px) rotateY(10deg)"', '{ transformStyle: "preserve-3d" }']) assert.match(code, PERSPECTIVE);
  for (const code of ['`matrix(${m})`', 'constraints: { perspective: true }', 'perspectiveCuts(x)', 'rotate(10deg)']) assert.doesNotMatch(code, PERSPECTIVE);
});
