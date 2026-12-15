// Builds the renderer bundle: dist/runtime/{index.html, runtime.js, build-info.json}.
//
// Usage: npm run build:runtime
//
// - IIFE, not an ES module: Chromium refuses module scripts over file://, and
//   the renderer loads the page from disk with the network blocked.
// - React is bundled in; nothing is fetched from a CDN.
// - Deterministic: same sources and esbuild version give the same bytes (no
//   timestamps, no absolute paths, minified, LF line endings), so the API can
//   pin the bundle by SHA-256 (runtime.bundleSha256 in the render input).
import { createHash } from 'node:crypto';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build, version as esbuildVersion } from 'esbuild';
import { RUNTIME_CONTRACT_VERSION } from '../src/runtime/contract.ts';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');

/** Host page. The renderer injects window.__clipforgeBoot before it loads. */
export const HOST_PAGE = `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=1080, height=1920, initial-scale=1">
<title>ClipForge animation runtime</title>
<style>
html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #000; }
#root { width: 1080px; height: 1920px; }
</style>
</head>
<body>
<div id="root"></div>
<script src="./runtime.js"></script>
</body>
</html>
`;

export interface RuntimeBuildOutput {
  runtimeJs: string;
  indexHtml: string;
}

/** Bundles in memory (used by the build and by the determinism test). */
export async function bundleRuntime(): Promise<RuntimeBuildOutput> {
  const result = await build({
    absWorkingDir: packageRoot,
    entryPoints: ['src/entry/runtime.tsx'],
    bundle: true,
    write: false,
    format: 'iife',
    platform: 'browser',
    target: ['chrome120'],
    minify: true,
    sourcemap: false,
    // Keep the MIT notices of bundled dependencies (React) at the end of the file.
    legalComments: 'eof',
    charset: 'utf8',
    jsx: 'automatic',
    define: { 'process.env.NODE_ENV': '"production"' },
    logLevel: 'silent',
  });
  if (result.outputFiles.length !== 1) throw new Error(`esbuild produced ${result.outputFiles.length} files, expected 1`);
  return { runtimeJs: result.outputFiles[0].text, indexHtml: HOST_PAGE };
}

function sha256(text: string): string {
  return createHash('sha256').update(text).digest('hex');
}

async function main(): Promise<void> {
  const pkg = (await import('../package.json', { with: { type: 'json' } })).default as { name: string; version: string };
  const { runtimeJs, indexHtml } = await bundleRuntime();
  const outDir = join(packageRoot, 'dist', 'runtime');
  rmSync(outDir, { recursive: true, force: true });
  mkdirSync(outDir, { recursive: true });
  writeFileSync(join(outDir, 'runtime.js'), runtimeJs);
  writeFileSync(join(outDir, 'index.html'), indexHtml);
  const info = {
    package: { name: pkg.name, version: pkg.version },
    runtimeContractVersion: RUNTIME_CONTRACT_VERSION,
    esbuild: esbuildVersion,
    entry: 'index.html',
    files: {
      'index.html': sha256(indexHtml),
      'runtime.js': sha256(runtimeJs),
    },
  };
  writeFileSync(join(outDir, 'build-info.json'), `${JSON.stringify(info, null, 2)}\n`);
  console.log(`dist/runtime/runtime.js  ${Buffer.byteLength(runtimeJs)} bytes  sha256 ${info.files['runtime.js']}`);
  console.log(`dist/runtime/index.html  sha256 ${info.files['index.html']}`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error: unknown) => {
    console.error(error instanceof Error ? error.message : error);
    process.exitCode = 1;
  });
}
