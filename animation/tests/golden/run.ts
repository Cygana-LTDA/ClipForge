// Golden frames of the example documents (opt-in: `npm run test:golden`).
//
// Suites (`--suite <name>`, default: all of them in turn):
//   data-sound     examples/data-sound-demo.json      (F2)
//   tech-stage     examples/tech-stage-demo.json      (F4, "Palco preto tech")
//   caption-modes  examples/caption-modes-demo.json   (F4, text.caption punch/pill/minimal/progressive)
// The F4 examples are narrated by the shared test transcript of
// animation/fixtures (context/default.context.json), so their captions follow
// real word frames without the API.
//
// Renders frames of the suite's document in chrome-headless-shell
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
//   node tests/golden/run.ts --suite <name>  only one suite (needed with --update, --out, --frames, --doc)
//
// Heavy renders on the shared machine serialize on a lock file (exclusive
// create; stale after 3 h), acquired just before the browser starts and
// released right after it closes.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { closeSync, existsSync, mkdirSync, mkdtempSync, openSync, readFileSync, rmSync, unlinkSync, writeFileSync, writeSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir, platform, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { build } from 'esbuild';
import { generateManifestText } from '../../scripts/build-manifest.ts';
import type { AnimationManifest } from '../../src/manifest/types.ts';
import { validateDocument } from '../../src/validate/document.ts';
import { packageRoot, repoRoot } from '../helpers/fixtures.ts';

interface Suite {
  frames: number[];
  hashes: string;
  doc: string;
}

// Frames: hook (0), entrances, keyword moments and the first/last frame of each scene.
const SUITES: Record<string, Suite> = {
  'data-sound': { frames: [0, 60, 119, 120, 180, 239, 300, 420, 719], hashes: 'data-sound.hashes.json', doc: 'data-sound-demo.json' },
  'tech-stage': { frames: [0, 12, 30, 44, 60, 80, 100, 130, 160, 191, 215, 240, 260], hashes: 'tech-stage.hashes.json', doc: 'tech-stage-demo.json' },
  'caption-modes': { frames: [0, 10, 30, 50, 66, 75, 110, 130, 165, 185, 200, 226, 240, 255], hashes: 'caption-modes.hashes.json', doc: 'caption-modes-demo.json' },
};
const LOCK = join(homedir(), '.cache', 'clipforge', 'animation-f0', 'heavy-measure.lock');
// Who holds the shared GPU lock (agents set it to their own name).
const LOCK_OWNER = process.env.CLIPFORGE_LOCK_OWNER ?? 'golden';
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
  const only = option('--suite');
  if (only !== undefined && !SUITES[only]) throw new Error(`suite desconhecida: ${only} (${Object.keys(SUITES).join(', ')})`);
  if (only === undefined && (flag('--update') || option('--out') || option('--frames') || option('--doc'))) {
    throw new Error('--update, --out, --frames e --doc exigem --suite');
  }
  let code = 0;
  for (const name of only ? [only] : Object.keys(SUITES)) code = Math.max(code, await runSuite(name, SUITES[name]));
  return code;
}

/** Validation context: the real manifest plus the shared test transcript (narrated F4 examples). */
function goldenContext(manifest: AnimationManifest) {
  const contextFile = join(packageRoot, 'fixtures', 'context', 'default.context.json');
  const raw = JSON.parse(readFileSync(contextFile, 'utf8')) as { transcriptFiles: string[]; narrations: unknown[] };
  const pixel = manifest.brands.find((b) => b.id === 'pixel')!;
  return {
    manifest,
    transcripts: raw.transcriptFiles.map((f) => JSON.parse(readFileSync(join(dirname(contextFile), f), 'utf8'))),
    narrations: raw.narrations as never,
    assets: [],
    fonts: pixel.fonts.map((f) => ({ file: f.file, sha256: f.sha256 })),
  };
}

async function runSuite(name: string, suite: Suite): Promise<number> {
  const HASHES_FILE = join(packageRoot, 'tests', 'golden', suite.hashes);
  const DEFAULT_DOC = join(packageRoot, 'examples', suite.doc);
  const GOLDEN_FRAMES = suite.frames;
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
  const result = validateDocument(readFileSync(docPath ?? DEFAULT_DOC, 'utf8'), goldenContext(manifest));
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
    for (const frame of [...frames].reverse()) {
      const png = await capture(frame);
      // Diagnostic: keep the reverse-order capture of a frame that changed, to diff it.
      if (outDir && hashes[frame][0] !== hashes[frame][1]) writeFileSync(join(outDir, `frame-${frame}.reverse.png`), png);
    }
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
    console.log(`golden ${name}: ${frames.length} hashes gravados em tests/golden/${suite.hashes}`);
  } else if (!custom && existsSync(HASHES_FILE)) {
    const stored = JSON.parse(readFileSync(HASHES_FILE, 'utf8')) as { environment: typeof environment; frames: Record<string, string> };
    if (JSON.stringify(stored.environment) !== JSON.stringify(environment)) {
      console.log(`golden ${name}: hashes gravados em outro ambiente (${JSON.stringify(stored.environment)}); só o determinismo foi conferido.`);
    } else {
      for (const frame of frames) {
        if (stored.frames[frame] !== current[frame]) {
          failures++;
          console.log(`FALHA golden: quadro ${frame} ${current[frame].slice(0, 12)} ≠ gravado ${String(stored.frames[frame]).slice(0, 12)}`);
        }
      }
    }
  }
  console.log(failures === 0 ? `golden ${name}: ok (${frames.length} quadros, ${environment.mode})` : `golden ${name}: ${failures} falha(s)`);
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
