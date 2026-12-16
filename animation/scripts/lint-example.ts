// Layout lint of an example document through the real renderer (profile `lint`), without the API.
//
//   npm run lint:example -- examples/<name>.json [--software] [--out <dir>]
//
// Why it exists: a new template or element is authored in the repository, not through the API, and the layout lint
// (safe area, text overflow, contrast, stills; references/lint.md) needs a real browser. This builds the same
// `clipforge.animation-render-input` the API builds for `POST .../lint`, runs `render/cli.mjs` and prints the issues.
// It is a dev tool: the API stays the only authority for projects, revisions and the delivery gate.
//
// Heavy: one headless browser on the GPU, serialized on the shared lock (scripts/lib/heavy-lock.ts). `--software`
// skips the GPU and the lock (slower, and only the determinism of layout is comparable, not the pixels).
// Exit code: 0 without lint errors, 1 with errors (the delivery would be blocked), 2 for a setup problem.
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildExampleVideo, exampleAssets, exampleImagePath } from '../tests/helpers/example-assets.ts';
import { exampleContext } from '../tests/helpers/example-context.ts';
import { generateManifestText } from './build-manifest.ts';
import { acquireHeavyLock } from './lib/heavy-lock.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { validateDocument } from '../src/validate/document.ts';

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repoRoot = resolve(packageRoot, '..');

/**
 * Sample frames of the layout pass. MIRRORS `AnimationLint.SampleFrames` (backend Core): frame 0 and every 10th, the
 * last, start/middle/last of each scene and the edges of each layer. If the C# rule changes, change this too: a
 * different sample would make this tool disagree with what the API lints.
 */
export function sampleFrames(composition: ResolvedComposition): number[] {
  const last = composition.durationFrames - 1;
  const frames = new Set<number>();
  for (let frame = 0; frame <= last; frame += 10) frames.add(frame);
  frames.add(last);
  for (const scene of composition.scenes) {
    frames.add(scene.startFrame);
    frames.add(scene.startFrame + Math.trunc((scene.durationFrames - 1) / 2));
    frames.add(scene.endFrame - 1);
    if (scene.kind === 'layers') {
      for (const layer of scene.layers) {
        frames.add(scene.startFrame + layer.startFrame);
        frames.add(scene.startFrame + Math.min(layer.endFrame, scene.durationFrames) - 1);
      }
    }
  }
  return [...frames].filter((frame) => frame >= 0 && frame <= last).sort((a, b) => a - b);
}

const sha256 = (bytes: Uint8Array | string) => createHash('sha256').update(bytes).digest('hex');

function fail(message: string): never {
  console.error(message);
  process.exit(2);
}

async function main(): Promise<number> {
  const args = process.argv.slice(2);
  const software = args.includes('--software');
  const outIndex = args.indexOf('--out');
  const outDir = outIndex >= 0 ? args[outIndex + 1] : undefined;
  const target = args.find((arg, index) => !arg.startsWith('--') && args[index - 1] !== '--out');
  if (!target) fail('uso: npm run lint:example -- <documento.json> [--software] [--out <pasta>]');
  const documentPath = resolve(process.cwd(), target);
  if (!existsSync(documentPath)) fail(`documento não encontrado: ${documentPath}`);
  const documentText = readFileSync(documentPath, 'utf8');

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
    console.error('documento inválido (o lint só mede documentos que validam):');
    for (const issue of result.issues) console.error(`  ${issue.severity} ${issue.code} ${issue.path}: ${issue.message}`);
    return 2;
  }
  const composition = result.composition;

  const runtimeDir = join(packageRoot, 'dist', 'runtime');
  const buildInfoPath = join(runtimeDir, 'build-info.json');
  if (!existsSync(buildInfoPath)) fail('dist/runtime ausente: rode `npm run build` em animation/ antes.');
  const bundleSha256 = (JSON.parse(readFileSync(buildInfoPath, 'utf8')) as { files: Record<string, string> }).files['runtime.js'];

  const browserInfo = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' }).trim().split('\n').pop() ?? '{}');
  if (browserInfo.status !== 'present') fail('chrome-headless-shell ausente: rode scripts/setup-animation.ps1.');
  let gpu: { mode: 'gpu' | 'software'; adapterLuid: string | null; expectedAdapter: string | null } = { mode: 'software', adapterLuid: null, expectedAdapter: null };
  if (!software) {
    // The LUID changes at every boot and must be decimal (renderer-cli.md): read it right before the run.
    const adapter = JSON.parse(execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'gpu-adapter.mjs')], { encoding: 'utf8' }));
    if (!adapter.adapterLuid) fail('nenhuma GPU discreta encontrada; use --software.');
    gpu = { mode: 'gpu', adapterLuid: adapter.adapterLuid, expectedAdapter: adapter.expectedAdapter };
  }

  const brand = manifest.brands.find((b) => b.id === composition.brand)!;
  const fonts = brand.fonts.map((font) => ({ token: font.token, family: font.family, path: resolve(repoRoot, font.file), sha256: font.sha256, weight: font.weight, style: font.style }));
  const scratch = mkdtempSync(join(tmpdir(), 'clipforge-lint-example-'));
  const workDir = join(scratch, 'work');
  mkdirSync(workDir);
  const assetRoots = new Set<string>();
  const assets: { assetId: string; kind: string; path: string; sha256: string }[] = [];
  for (const asset of exampleAssets()) {
    if (!documentText.toLowerCase().includes(asset.assetId.toLowerCase())) continue;
    let path: string;
    if (asset.kind === 'image') path = exampleImagePath(asset);
    else {
      const built = buildExampleVideo(join(scratch, 'video-src'));
      if (!built) fail('o exemplo usa o vídeo placeholder e o FFmpeg não gerou o arquivo (FFmpeg no PATH?).');
      path = built;
    }
    assetRoots.add(dirname(path));
    assets.push({ assetId: asset.assetId, kind: asset.kind, path, sha256: sha256(readFileSync(path)) });
  }

  const input = {
    contract: 'clipforge.animation-render-input',
    version: 2,
    jobId: null,
    projectId: 'f6000000-0000-4000-8000-0000000000e0',
    revisionId,
    profile: 'lint',
    composition,
    runtime: { contractVersion: 1, entry: join(runtimeDir, 'index.html'), bundleSha256 },
    browser: { executablePath: browserInfo.executablePath, version: browserInfo.version, sha256: browserInfo.sha256, gpu },
    ffmpeg: { executablePath: findFfmpeg() },
    fonts,
    assets,
    allowedRoots: [runtimeDir, ...new Set(fonts.map((font) => dirname(font.path))), ...assetRoots],
    workDir,
    capture: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
    plan: { workers: 1, chunkFrames: null, chunks: [] },
    frames: sampleFrames(composition),
    encoder: null,
    audio: null,
    output: { lintPath: join(workDir, 'lint.json'), frameHashesPath: join(workDir, 'frame-hashes.json') },
  };
  const inputPath = join(scratch, 'render-input.json');
  writeFileSync(inputPath, JSON.stringify(input, null, 2));

  const release = software ? () => {} : await acquireHeavyLock(process.env.CLIPFORGE_LOCK_OWNER ?? 'lint-example');
  let run;
  try {
    run = spawnSync(process.execPath, [join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  } finally {
    release();
  }
  try {
    const lines = (run.stdout ?? '').split('\n').filter((line) => line.startsWith('{'));
    const last = lines.length > 0 ? JSON.parse(lines[lines.length - 1]) : null;
    if (run.status !== 0 || !last || last.event === 'error') {
      console.error(`o renderer falhou (saída ${run.status}):`);
      console.error(JSON.stringify(last, null, 2) ?? run.stderr);
      return 2;
    }
    const lint = JSON.parse(readFileSync(join(workDir, 'lint.json'), 'utf8')) as {
      summary: { errors: number; warnings: number };
      layoutFrames: number[];
      issues: { severity: string; code: string; path: string; message: string; frame?: number; hint?: string }[];
    };
    for (const issue of lint.issues) {
      console.log(`${issue.severity.toUpperCase().padEnd(7)} ${issue.code}  ${issue.path}${issue.frame === undefined ? '' : `  (quadro ${issue.frame})`}\n         ${issue.message}`);
    }
    console.log(`lint de layout de ${target}: ${lint.summary.errors} erro(s), ${lint.summary.warnings} aviso(s), ${lint.layoutFrames.length} quadros medidos + ${composition.durationFrames} no movimento (${gpu.mode}).`);
    if (outDir) {
      mkdirSync(outDir, { recursive: true });
      copyFileSync(join(workDir, 'lint.json'), join(outDir, 'lint.json'));
      copyFileSync(inputPath, join(outDir, 'render-input.json'));
      console.log(`lint.json e render-input.json em ${resolve(outDir)}`);
    }
    return lint.summary.errors > 0 ? 1 : 0;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}

/** Absolute path of FFmpeg from PATH (the renderer wants an absolute path even though the lint never encodes). */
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

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().then(
    (code) => {
      process.exitCode = code;
    },
    (error) => {
      console.error(error);
      process.exitCode = 2;
    },
  );
}
