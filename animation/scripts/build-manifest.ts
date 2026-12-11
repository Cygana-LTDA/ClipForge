// Generates dist/animation.manifest.json from the declarations in src/.
//
// Usage: npm run build:manifest
// Fails (exit 1) when a brand font file is missing or its SHA-256 differs from
// the one declared in code, or when the generated manifest does not pass the
// manifest validator. Output is byte-for-byte deterministic.
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brands } from '../src/brand/index.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { buildManifest, serializeManifest } from '../src/manifest/build.ts';
import { validateManifestText } from '../src/manifest/validate-manifest.ts';
import { RUNTIME_CONTRACT_VERSION } from '../src/runtime/contract.ts';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = resolve(packageRoot, '..');

export function generateManifestText(): string {
  const pkg = JSON.parse(readFileSync(join(packageRoot, 'package.json'), 'utf8'));
  const problems: string[] = [];
  for (const brand of brands) {
    for (const font of brand.fonts) {
      let actual: string;
      try {
        actual = createHash('sha256').update(readFileSync(join(repoRoot, font.file))).digest('hex');
      } catch {
        problems.push(`${brand.id}/${font.token}: arquivo de fonte ausente: ${font.file}`);
        continue;
      }
      if (actual !== font.sha256.toLowerCase()) {
        problems.push(`${brand.id}/${font.token}: sha256 de ${font.file} é ${actual}, o código declara ${font.sha256}`);
      }
    }
  }
  if (problems.length > 0) throw new Error(`Fontes das marcas inválidas:\n  ${problems.join('\n  ')}`);

  const manifest = buildManifest({
    packageName: pkg.name,
    packageVersion: pkg.version,
    runtimeContractVersion: RUNTIME_CONTRACT_VERSION,
    brands,
    templates: templateEntries,
    elements: elementEntries,
  });
  const text = serializeManifest(manifest);
  const result = validateManifestText(text);
  if (!result.valid) {
    const lines = result.issues.map((i) => `${i.code} ${i.path}: ${i.message}`);
    throw new Error(`O manifesto gerado é inválido:\n  ${lines.join('\n  ')}`);
  }
  return text;
}

function main(): void {
  const text = generateManifestText();
  const out = join(packageRoot, 'dist', 'animation.manifest.json');
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, text);
  const sha = createHash('sha256').update(text).digest('hex');
  console.log(`dist/animation.manifest.json  sha256 ${sha}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch (error) {
    console.error((error as Error).message);
    process.exitCode = 1;
  }
}
