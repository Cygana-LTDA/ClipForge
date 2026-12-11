// Golden frames of the DataSound demo (opt-in: `npm run test:golden`).
//
// Renders frames of examples/data-sound-demo.json in chrome-headless-shell
// (software mode, the renderer's own flag list) through a test page that
// mirrors the runtime (tests/golden/page-entry.tsx), and:
//   1. checks determinism: every frame is rendered twice, in opposite seek
//      orders, and both captures must have the same SHA-256;
//   2. compares the hashes with tests/golden/data-sound.hashes.json when that
//      file was recorded in the same environment (browser version, mode,
//      platform). Pixels legitimately differ across GPUs/drivers, so another
//      environment only gets the determinism check.
//
// Usage (inside animation/):
//   node tests/golden/run.ts                 check (skips when the browser is not installed)
//   node tests/golden/run.ts --update        record the hashes of this environment
//   node tests/golden/run.ts --out <dir>     also write frame-<n>.png for visual review
//   node tests/golden/run.ts --frames 0,60   other frames (with --out; not compared)
//   node tests/golden/run.ts --doc <file>    another document (with --out; not compared)
//
// Heavy renders on the shared machine serialize on a lock file (exclusive
// create; stale after 3 h), acquired just before the browser starts and
// released right after it closes.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { closeSync, existsSync, mkdirSync, mkdtempSync, openSync, readFileSync, rmSync, unlinkSync, writeFileSync, writeSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir, platform, tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { generateManifestText } from '../../scripts/build-manifest.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { validateDocument } from '../../src/validate/document.ts';
import { packageRoot, repoRoot } from '../helpers/fixtures.ts';

const GOLDEN_FRAMES = [0, 60, 119, 120, 180, 239, 300, 420, 719];
const HASHES_FILE = join(packageRoot, 'tests', 'golden', 'data-sound.hashes.json');
const DEFAULT_DOC = join(packageRoot, 'examples', 'data-sound-demo.json');
const LOCK = join(homedir(), '.cache', 'clipforge', 'animation-f0', 'heavy-measure.lock');
const LOCK_OWNER = 'f2-visual';
const STALE_MS = 3 * 60 * 60 * 1000;

const args = process.argv.slice(2);
const flag = (name: string) => args.includes(name);
const option = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function acquireLock(): Promise<void> {
  let announced = false;
  for (;;) {
    try {
      const fd = openSync(LOCK, 'wx');
      writeSync(fd, JSON.stringify({ owner: LOCK_OWNER, pid: process.pid, startedAt: new Date().toISOString() }));
      closeSync(fd);
      return;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
    }
    try {
      const held = JSON.parse(readFileSync(LOCK, 'utf8')) as { owner?: string; startedAt?: string };
      if (held.startedAt && Date.now() - Date.parse(held.startedAt) > STALE_MS) {
        console.log(`lock velho de ${held.owner} (${held.startedAt}); removendo`);
        unlinkSync(LOCK);
        continue;
      }
      if (!announced) console.log(`aguardando o lock (${held.owner}, desde ${held.startedAt})…`);
    } catch {
      // Lock being written or removed right now: poll again.
    }
    announced = true;
    await sleep(2000);
  }
}

function releaseLock(): void {
  try {
    const held = JSON.parse(readFileSync(LOCK, 'utf8')) as { owner?: string; pid?: number };
    if (held.owner === LOCK_OWNER && held.pid === process.pid) unlinkSync(LOCK);
  } catch {
    // Already gone.
  }
}

function browserInfo(): { executablePath: string; version: string } | null {
  try {
    const out = execFileSync(process.execPath, [join(packageRoot, 'render', 'tools', 'install-browser.mjs'), '--check'], { encoding: 'utf8' });
    const info = JSON.parse(out.trim().split('\n').pop() ?? '{}');
    return info.status === 'present' ? { executablePath: info.executablePath, version: info.version } : null;
  } catch {
    return null;
  }
}

async function main(): Promise<number> {
  const browser = browserInfo();
  if (!browser) {
    console.log('golden: chrome-headless-shell ausente (scripts/setup-animation.ps1); teste pulado.');
    return 0;
  }
  const require = createRequire(join(packageRoot, 'render', 'package.json'));
  let puppeteer: any;
  try {
    puppeteer = require('puppeteer-core');
  } catch {
    console.log('golden: puppeteer-core ausente em animation/render (npm ci lá); teste pulado.');
    return 0;
  }
  const { chromiumArgs } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'flags.mjs')).href);

  const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
  const pixel = manifest.brands.find((b) => b.id === 'pixel')!;
  const docPath = option('--doc');
  const result = validateDocument(readFileSync(docPath ?? DEFAULT_DOC, 'utf8'), {
    manifest,
    transcripts: [],
    narrations: [],
    assets: [],
    fonts: pixel.fonts.map((f) => ({ file: f.file, sha256: f.sha256 })),
  });
  if (!result.composition) throw new Error(`demo inválido: ${JSON.stringify(result.issues)}`);
  const display = pixel.fonts.find((f) => f.token === 'display')!;

  const outDir = option('--out');
  // Custom frames or document: review renders only, never compared or recorded.
  const custom = option('--frames') ?? docPath;
  const framesOption = option('--frames');
  const frames = framesOption ? framesOption.split(',').map(Number) : GOLDEN_FRAMES;

  const bundle = await build({
    absWorkingDir: packageRoot,
    entryPoints: ['tests/golden/page-entry.tsx'],
    bundle: true,
    write: false,
    format: 'iife',
    platform: 'browser',
    jsx: 'automatic',
    define: { 'process.env.NODE_ENV': '"production"' },
    logLevel: 'silent',
  });
  const work = mkdtempSync(join(tmpdir(), 'clipforge-golden-'));
  const boot = { composition: result.composition, family: display.family, fontUrl: pathToFileURL(join(repoRoot, display.file)).href };
  writeFileSync(join(work, 'page.js'), bundle.outputFiles[0].text);
  writeFileSync(
    join(work, 'index.html'),
    `<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#000;overflow:hidden}#root{width:1080px;height:1920px}</style></head>` +
      `<body><div id="root"></div><script>window.__reviewBoot=${JSON.stringify(boot).replace(/</g, '\\u003c')};</script><script src="page.js"></script></body></html>`,
  );

  const environment = { browser: browser.version, mode: 'software', platform: platform() };
  const hashes: Record<number, string[]> = {};
  await acquireLock();
  let instance: any;
  try {
    instance = await puppeteer.launch({
      executablePath: browser.executablePath,
      headless: 'shell',
      pipe: true,
      args: chromiumArgs({ gpuMode: 'software', beginFrame: false }),
      defaultViewport: { width: 1080, height: 1920, deviceScaleFactor: 1 },
    });
    const page = await instance.newPage();
    await page.goto(pathToFileURL(join(work, 'index.html')).href);
    await page.evaluate(() => (window as any).__review.ready);
    const capture = async (frame: number) => {
      await page.evaluate((f: number) => (window as any).__review.seek(f), frame);
      const png: Uint8Array = await page.screenshot({ type: 'png' });
      hashes[frame] ??= [];
      hashes[frame].push(createHash('sha256').update(png).digest('hex'));
      return png;
    };
    for (const frame of frames) {
      const png = await capture(frame);
      if (outDir) {
        mkdirSync(outDir, { recursive: true });
        writeFileSync(join(outDir, `frame-${frame}.png`), png);
      }
    }
    for (const frame of [...frames].reverse()) await capture(frame);
  } finally {
    await instance?.close().catch(() => {});
    releaseLock();
    rmSync(work, { recursive: true, force: true });
  }

  let failures = 0;
  for (const frame of frames) {
    const [a, b] = hashes[frame];
    if (a !== b) {
      failures++;
      console.log(`FALHA determinismo: quadro ${frame} mudou com a ordem dos seeks (${a.slice(0, 12)} ≠ ${b.slice(0, 12)})`);
    }
  }
  const current = Object.fromEntries(frames.map((f) => [f, hashes[f][0]]));
  if (flag('--update')) {
    if (custom) throw new Error('--update grava só os quadros dourados padrão do demo');
    writeFileSync(HASHES_FILE, JSON.stringify({ environment, frames: current }, null, 2) + '\n');
    console.log(`golden: ${frames.length} hashes gravados em tests/golden/data-sound.hashes.json`);
  } else if (!custom && existsSync(HASHES_FILE)) {
    const stored = JSON.parse(readFileSync(HASHES_FILE, 'utf8')) as { environment: typeof environment; frames: Record<string, string> };
    if (JSON.stringify(stored.environment) !== JSON.stringify(environment)) {
      console.log(`golden: hashes gravados em outro ambiente (${JSON.stringify(stored.environment)}); só o determinismo foi conferido.`);
    } else {
      for (const frame of frames) {
        if (stored.frames[frame] !== current[frame]) {
          failures++;
          console.log(`FALHA golden: quadro ${frame} ${current[frame].slice(0, 12)} ≠ gravado ${String(stored.frames[frame]).slice(0, 12)}`);
        }
      }
    }
  }
  console.log(failures === 0 ? `golden: ok (${frames.length} quadros, ${environment.mode})` : `golden: ${failures} falha(s)`);
  return failures === 0 ? 0 : 1;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error) => {
    releaseLock();
    console.error(error);
    process.exitCode = 1;
  },
);
