// Renders an example document to MP4 through the real renderer and the machine queue, without the API.
//
//   npm run render:example -- examples/<name>.json --out <file.mp4> [--brand <id>] [--full] [--software] [--hashes <file.json>]
//                             [--repeat <n>] [--replace]
//
// For looking at a new element or gesture, not for deliveries: profile `draft` (720 x 1280, JPEG capture), no audio,
// no delivery gate. `--full` draws at the size of the document, still without audio and gate. `--brand` renders the same document in another kit; the acceptance test of the brand gestures
// (docs/identidade-animacao-lotus.md) is examples/gesture-demo.json once per brand. `--hashes` keeps the hash of
// every captured frame: two renders of a document with the same hashes prove that its frames repeat
// (`npm run compare:hashes` compares only the frames of two of those files). `--repeat` does it in one go: it renders
// n times and lists the frames that changed, with the PSNR between the two videos; a repetition that changed is kept
// next to the first. `--replace` keeps the video that is already there under another name, once the new one is done.
//
// Each render takes a turn of the machine scheduler (docs/index.html#fila-recursos, kind `animation-render`) through
// the Python module that owns the protocol. CLIPFORGE_PYTHON chooses the interpreter.
import { spawnSync } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { basename, extname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { ExampleError, runTool } from './lib/example-error.ts';
import { packageRoot, prepareExample, repoRoot } from './lib/example-input.ts';
import { compareFrameHashes, formatPsnr, parsePsnr, readFrameHashes } from './lib/frame-hashes.ts';
import { checkFree, placeResult } from './lib/place-result.ts';

const USAGE = 'uso: npm run render:example -- <documento.json> --out <arquivo.mp4> [--brand <id>] [--full] [--software] [--hashes <arquivo.json>] [--repeat <n>] [--replace]';

/** Holds the machine turn while the renderer runs; the renderer's exit code is the program's. */
const QUEUED = `
import subprocess, sys
sys.path.insert(0, sys.argv[1])
import scheduler
with scheduler.machine_turn("animation-render", sys.argv[2], priority=scheduler.SHORT, label="render-example"):
    code = subprocess.run(sys.argv[3:]).returncode
sys.exit(code)
`;

/** PSNR of every frame between two videos of the same render. */
function psnrBetween(first: string, second: string, folder: string): Map<number, number> {
  // A bare name inside the working folder: the filter would read the colon of a drive path as an option separator.
  const run = spawnSync('ffmpeg', ['-v', 'error', '-i', first, '-i', second, '-lavfi', 'psnr=stats_file=psnr.log', '-f', 'null', '-'], { cwd: folder, encoding: 'utf8' });
  if (run.status !== 0) throw new ExampleError(`o FFmpeg não comparou os vídeos: ${run.stderr ?? run.error}`);
  return parsePsnr(readFileSync(join(folder, 'psnr.log'), 'utf8'));
}

runTool(async () => {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      out: { type: 'string' }, brand: { type: 'string' }, full: { type: 'boolean', default: false }, software: { type: 'boolean', default: false }, hashes: { type: 'string' },
      repeat: { type: 'string', default: '1' }, replace: { type: 'boolean', default: false }, help: { type: 'boolean' },
    },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  if (positionals.length !== 1 || !values.out) throw new ExampleError(USAGE);
  const repeat = Number(values.repeat);
  if (!Number.isInteger(repeat) || repeat < 1 || repeat > 20) throw new ExampleError('--repeat precisa ser um inteiro de 1 a 20.');
  const { brand, replace } = values;
  const target = resolve(positionals[0]);
  const outPath = resolve(values.out);
  const hashesPath = values.hashes === undefined ? undefined : resolve(values.hashes);
  checkFree(outPath, replace);
  if (hashesPath) checkFree(hashesPath, replace);

  const { composition, scratch, base, perspectiveScenes } = prepareExample(target, { software: values.software, brand });
  const report = (previous: string | null) => {
    if (previous) console.log(`o anterior ficou em ${previous}`);
  };
  try {
    const { expectedPlan, perspectiveCuts } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'plan.mjs')).href);
    const { captureSize } = await import(pathToFileURL(join(packageRoot, 'render', 'lib', 'format.mjs')).href);
    const deviceScaleFactor = values.full ? 1 : 0.6666667;
    const description = `exemplo ${basename(target, '.json')}${brand ? ` (${brand})` : ''}`;
    const videoOf = (turn: number) => join(scratch, `animation-${turn}.mp4`);
    const hashesOf = (turn: number) => join(scratch, `render-${turn}`, 'frame-hashes.json');
    const renderOnce = (turn: number) => {
      const workDir = join(scratch, `render-${turn}`);
      mkdirSync(workDir);
      const input = {
        ...base,
        workDir,
        profile: values.full ? 'delivery' : 'draft',
        jobId: 'f6000000-0000-4000-8000-0000000000e2',
        capture: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'jpeg', quality: 92, deviceScaleFactor, ...captureSize(composition, deviceScaleFactor) },
        plan: expectedPlan(composition.durationFrames, { cuts: perspectiveCuts(perspectiveScenes, composition.durationFrames) }),
        encoder: { preference: ['h264_amf', 'libx264'] },
        audio: null,
        output: { partialPath: join(workDir, 'partial.mp4'), finalPath: videoOf(turn), frameHashesPath: hashesOf(turn) },
      };
      const inputPath = join(scratch, 'render-input.json');
      writeFileSync(inputPath, JSON.stringify(input, null, 2));
      const run = spawnSync(
        process.env.CLIPFORGE_PYTHON ?? 'python',
        ['-c', QUEUED, join(repoRoot, 'scheduler'), description, process.execPath, join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath, '--promote'],
        { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024, env: { ...process.env, PYTHONUTF8: '1' } },
      );
      if (run.status !== 0) throw new ExampleError(`o render falhou (saída ${run.status}):\n${(run.stdout ?? '').trim().split('\n').pop()}\n${run.stderr ?? run.error}`);
      const result = run.stdout.split('\n').filter((line) => line.includes('"elapsedMs"')).map((line) => JSON.parse(line))[0];
      return result ? ` em ${(result.elapsedMs / 1000).toFixed(1)} s (sem a espera da fila)` : '';
    };

    const seconds = renderOnce(1);
    report(placeResult(videoOf(1), outPath, replace));
    if (hashesPath) report(placeResult(hashesOf(1), hashesPath, replace));
    console.log(`${composition.durationFrames} quadros${seconds}: ${outPath}`);

    let changed = 0;
    for (let turn = 2; turn <= repeat; turn++) {
      renderOnce(turn);
      const { different } = compareFrameHashes(readFrameHashes(hashesOf(1)), readFrameHashes(hashesOf(turn)));
      if (different.length === 0) {
        console.log(`repetição ${turn}: todos os quadros iguais`);
        continue;
      }
      changed++;
      const psnr = psnrBetween(videoOf(1), videoOf(turn), scratch);
      const kept = `${outPath.slice(0, -extname(outPath).length || undefined)}.repeticao-${turn}${extname(outPath)}`;
      report(placeResult(videoOf(turn), kept, true));
      console.log(`repetição ${turn}: ${different.length} quadro(s) diferente(s), com o PSNR entre os dois vídeos: ${different.map((frame) => `${frame} (${formatPsnr(psnr.get(frame))})`).join(', ')}\n  guardada em ${kept}`);
    }
    return changed === 0 ? 0 : 1;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
});
