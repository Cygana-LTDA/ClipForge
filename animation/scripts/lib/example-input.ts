// `clipforge.animation-render-input` of an example document, built the way the API builds it, for the dev tools that
// run the real renderer without the API (lint-example.ts, render-example.ts). The API stays the only authority for
// projects, revisions and the delivery gate.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildExampleVideo, exampleAssets, exampleImagePath } from '../../tests/helpers/example-assets.ts';
import { exampleContext } from '../../tests/helpers/example-context.ts';
import { generateManifestText } from '../build-manifest.ts';
import { bundleRuntimeSync, writeRuntime, type RuntimeBuildOutput } from '../build-runtime.ts';
import { ExampleError } from './example-error.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { validateDocument } from '../../src/validate/document.ts';

export const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
export const repoRoot = resolve(packageRoot, '..');

const sha256 = (bytes: Uint8Array | string) => createHash('sha256').update(bytes).digest('hex');

function fail(message: string): never {
  throw new ExampleError(message);
}

export interface PreparedExample {
  composition: ResolvedComposition;
  /** Folder of this run in the system temp; the caller removes it. */
  scratch: string;
  workDir: string;
  gpuMode: 'gpu' | 'software';
  browserPath: string;
  /** The scenes as the chunk plan reads them (`perspectiveCuts` in render/lib/plan.mjs). */
  perspectiveScenes: { startFrame: number; endFrame: number; perspective: boolean }[];
  /** Fields every profile shares; the caller adds profile, capture, plan, encoder, audio and output. */
  base: Record<string, unknown>;
}

interface PrepareOptions {
  software: boolean;
  /** The same document in another kit: the acceptance test of the gestures renders one piece in every brand. */
  brand?: string;
  /** A change made to the parsed document before it is validated. */
  edit?: (document: any) => any;
}

function editedText(text: string, { brand, edit }: PrepareOptions): string {
  if (brand === undefined && !edit) return text;
  let document;
  try {
    document = JSON.parse(text);
  } catch {
    return text; // the validator says what is wrong with it
  }
  if (brand !== undefined) document = { ...document, brand };
  return JSON.stringify(edit ? edit(document) : document);
}

/** `capture` of a whole frame as PNG, in the size of the document. */
export function frameCapture({ width, height }: { width: number; height: number }, method: 'beginFrame' | 'captureScreenshot' = 'beginFrame') {
  return { method, fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: width, outputHeight: height };
}

let bundled: RuntimeBuildOutput | undefined;

/**
 * The runtime of this run: bundled from the sources as they are now, into the folder of the run. `dist/` is shared by
 * everyone who works in the tree, so reading it could draw with an old build, or fail with `render.bundle_mismatch`
 * when someone builds it again while this run waits in the queue.
 */
function ownRuntime(scratch: string): { runtimeDir: string; bundleSha256: string } {
  try {
    bundled ??= bundleRuntimeSync();
  } catch (error) {
    fail(`o runtime não compila: ${(error as Error).message}`);
  }
  const runtimeDir = join(scratch, 'runtime');
  return { runtimeDir, bundleSha256: writeRuntime(runtimeDir, bundled)['runtime.js'] };
}

let warnedDist = false;

/** The API and the end-to-end tests do read `dist/`: say when what they would draw is not what this tool draws. */
function warnStaleDist(bundleSha256: string): void {
  if (warnedDist) return;
  warnedDist = true;
  const buildInfo = join(packageRoot, 'dist', 'runtime', 'build-info.json');
  let built: string | undefined;
  try {
    built = (JSON.parse(readFileSync(buildInfo, 'utf8')) as { files: Record<string, string> }).files['runtime.js'];
  } catch {
    // Missing or half written: the same warning.
  }
  if (built !== bundleSha256) console.warn('aviso: animation/dist está velho ou ausente. Este comando usa os fontes de agora; a API usa dist/, então rode `npm run build` antes de conferir por ela.');
}

/** Validates the document and gathers everything the renderer checks (fonts, assets, bundle, browser, GPU). */
export function prepareExample(documentPath: string, options: PrepareOptions): PreparedExample {
  if (!existsSync(documentPath)) fail(`documento não encontrado: ${documentPath}`);
  const documentText = editedText(readFileSync(documentPath, 'utf8'), options);

  const manifestText = generateManifestText();
  const manifest = JSON.parse(manifestText) as AnimationManifest;
  const revisionId = 'f6000000-0000-4000-8000-0000000000e1';
  const result = validateDocument(documentText, {
    ...exampleContext(manifest),
    revisionId,
    documentSha256: sha256(Buffer.from(documentText, 'utf8')),
    manifestSha256: sha256(manifestText),
  });
  if (!result.composition) {
    fail(['documento inválido:', ...result.issues.map((issue) => `  ${issue.severity} ${issue.code} ${issue.path}: ${issue.message}`)].join('\n'));
  }
  const composition = result.composition;

  const browserInfo = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' }).trim().split('\n').pop() ?? '{}');
  if (browserInfo.status !== 'present') fail('chrome-headless-shell ausente: rode scripts/setup-animation.ps1.');
  let gpu: { mode: 'gpu' | 'software'; adapterLuid: string | null; expectedAdapter: string | null } = { mode: 'software', adapterLuid: null, expectedAdapter: null };
  if (!options.software) {
    // The LUID changes at every boot and must be decimal (renderer-cli.md): read it right before the run.
    const adapter = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'gpu-adapter.mjs')], { encoding: 'utf8' }));
    if (!adapter.adapterLuid) fail('nenhuma GPU discreta encontrada; use --software.');
    gpu = { mode: 'gpu', adapterLuid: adapter.adapterLuid, expectedAdapter: adapter.expectedAdapter };
  }

  const brand = manifest.brands.find((b) => b.id === composition.brand)!;
  const fonts = brand.fonts.map((font) => ({ token: font.token, family: font.family, path: resolve(repoRoot, font.file), sha256: font.sha256, weight: font.weight, style: font.style }));
  const scratch = mkdtempSync(join(tmpdir(), 'clipforge-example-'));
  const workDir = join(scratch, 'work');
  mkdirSync(workDir);
  const { runtimeDir, bundleSha256 } = ownRuntime(scratch);
  warnStaleDist(bundleSha256);
  const assetRoots = new Set<string>();
  const assets: { assetId: string; kind: string; path: string; sha256: string }[] = [];
  for (const asset of exampleAssets()) {
    if (!documentText.toLowerCase().includes(asset.assetId.toLowerCase())) continue;
    let path: string;
    if (asset.kind !== 'video') path = exampleImagePath(asset);
    else {
      const built = buildExampleVideo(join(scratch, 'video-src'));
      if (!built) fail('o exemplo usa o vídeo placeholder e o FFmpeg não gerou o arquivo (FFmpeg no PATH?).');
      path = built;
    }
    assetRoots.add(dirname(path));
    assets.push({ assetId: asset.assetId, kind: asset.kind, path, sha256: sha256(readFileSync(path)) });
  }

  const inPerspective = new Set([...manifest.templates, ...manifest.elements].filter((entry) => entry.constraints.perspective).map((entry) => `${entry.id}@${entry.version}`));
  const perspectiveScenes = composition.scenes.map((scene) => ({
    startFrame: scene.startFrame,
    endFrame: scene.endFrame,
    perspective: [...(scene.kind === 'template' ? [scene.template] : []), ...(scene.layers ?? []).map((layer) => layer.element)].some((entry) => inPerspective.has(`${entry.id}@${entry.version}`)),
  }));

  return {
    composition,
    perspectiveScenes,
    scratch,
    workDir,
    gpuMode: gpu.mode,
    browserPath: browserInfo.executablePath,
    base: {
      contract: 'clipforge.animation-render-input',
      version: 2,
      jobId: null,
      projectId: 'f6000000-0000-4000-8000-0000000000e0',
      revisionId,
      composition,
      runtime: { contractVersion: 1, entry: join(runtimeDir, 'index.html'), bundleSha256 },
      browser: { executablePath: browserInfo.executablePath, version: browserInfo.version, sha256: browserInfo.sha256, gpu },
      ffmpeg: { executablePath: findFfmpeg() },
      fonts,
      assets,
      allowedRoots: [runtimeDir, ...new Set(fonts.map((font) => dirname(font.path))), ...assetRoots],
      workDir,
    },
  };
}

/** Absolute path of FFmpeg from PATH (the renderer wants an absolute path even though only the video profiles encode). */
function findFfmpeg(): string {
  try {
    const out = execFileSync(process.platform === 'win32' ? 'where.exe' : 'which', ['ffmpeg'], { encoding: 'utf8' });
    const first = out.split(/\r?\n/).find((line) => line.trim().length > 0);
    if (first) return first.trim();
  } catch {
    // Handled below.
  }
  return fail('FFmpeg não encontrado no PATH (scripts/setup-animation.ps1 confere).');
}
