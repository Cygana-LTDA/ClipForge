// Renders an example document to MP4 through the real renderer and the machine queue, without the API.
//
//   npm run render:example -- examples/<name>.json --out <file.mp4> [--brand <id>] [--software] [--hashes <file.json>]
//
// For looking at a new element or gesture, not for deliveries: profile `draft` (720 x 1280, JPEG capture), no audio,
// no delivery gate. `--brand` renders the same document in another kit; the acceptance test of the brand gestures
// (docs/identidade-animacao-lotus.md) is examples/gesture-demo.json once per brand. `--hashes` keeps the hash of
// every captured frame: two renders of a document with the same file prove that its frames repeat.
//
// The render takes a turn of the machine scheduler (docs/index.html#fila-recursos, kind `animation-render`) through
// the Python module that owns the protocol. CLIPFORGE_PYTHON chooses the interpreter.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { ExampleError, packageRoot, prepareExample, repoRoot } from './lib/example-input.ts';

/** Holds the machine turn while the renderer runs; the renderer's exit code is the program's. */
const QUEUED = `
import subprocess, sys
sys.path.insert(0, sys.argv[1])
import scheduler
with scheduler.machine_turn("animation-render", sys.argv[2], priority=scheduler.SHORT, label="render-example"):
    code = subprocess.run(sys.argv[3:]).returncode
sys.exit(code)
`;

async function main(): Promise<number> {
  const args = process.argv.slice(2);
  const option = (name: string) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined);
  const target = args.find((arg, index) => !arg.startsWith('--') && !['--out', '--brand', '--hashes'].includes(args[index - 1]));
  const out = option('--out');
  if (!target || !out) throw new ExampleError('uso: npm run render:example -- <documento.json> --out <arquivo.mp4> [--brand <id>] [--software] [--hashes <arquivo.json>]');
  const outPath = resolve(process.cwd(), out);
  // Deliveries and reviews never overwrite: a new render gets a new name.
  if (existsSync(outPath)) throw new ExampleError(`já existe: ${outPath}`);
  const brand = option('--brand');
  const { composition, scratch, workDir, base, perspectiveScenes } = prepareExample(resolve(process.cwd(), target), { software: args.includes('--software'), brand });
  try {
    const { expectedPlan, perspectiveCuts } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'plan.mjs')).href);
    const finalPath = join(scratch, 'animation.mp4');
    const input = {
      ...base,
      profile: 'draft',
      jobId: 'f6000000-0000-4000-8000-0000000000e2',
      allowedRoots: base.allowedRoots,
      capture: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'jpeg', quality: 92, deviceScaleFactor: 0.6666667, outputWidth: 720, outputHeight: 1280 },
      plan: expectedPlan(composition.durationFrames, { cuts: perspectiveCuts(perspectiveScenes, composition.durationFrames) }),
      encoder: { preference: ['h264_amf', 'libx264'] },
      audio: null,
      output: { partialPath: join(workDir, 'partial.mp4'), finalPath, frameHashesPath: join(workDir, 'frame-hashes.json') },
    };
    const inputPath = join(scratch, 'render-input.json');
    writeFileSync(inputPath, JSON.stringify(input, null, 2));
    const description = `exemplo ${basename(target, '.json')}${brand ? ` (${brand})` : ''}`;
    const run = spawnSync(
      process.env.CLIPFORGE_PYTHON ?? 'python',
      ['-c', QUEUED, join(repoRoot, 'skills', 'clipforge-vertical-ad', 'scripts'), description, process.execPath, join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath, '--promote'],
      { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, env: { ...process.env, PYTHONUTF8: '1' } },
    );
    if (run.status !== 0 || !existsSync(finalPath)) {
      console.error(`o render falhou (saída ${run.status}):\n${(run.stdout ?? '').trim().split('\n').pop()}\n${run.stderr ?? run.error}`);
      return 2;
    }
    mkdirSync(dirname(outPath), { recursive: true });
    copyFileSync(finalPath, outPath);
    const hashes = option('--hashes');
    if (hashes) copyFileSync(input.output.frameHashesPath, resolve(process.cwd(), hashes));
    const result = run.stdout.split('\n').filter((line) => line.includes('"elapsedMs"')).map((line) => JSON.parse(line))[0];
    const seconds = result ? ` em ${(result.elapsedMs / 1000).toFixed(1)} s (sem a espera da fila)` : '';
    console.log(`${composition.durationFrames} quadros${seconds}: ${outPath}`);
    return 0;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error) => {
    console.error(error instanceof ExampleError ? error.message : error);
    process.exitCode = 2;
  },
);
