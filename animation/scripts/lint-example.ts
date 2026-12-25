// Layout lint of an example document through the real renderer (profile `lint`), without the API.
//
//   npm run lint:example -- examples/<name>.json [--software] [--out <dir>]
//
// Why it exists: a new template or element is authored in the repository, not through the API, and the layout lint
// (safe area, text overflow, contrast, stills; references/lint.md) needs a real browser. This builds the same
// `clipforge.animation-render-input` the API builds for `POST .../lint`, runs `render/cli.mjs` and prints the issues.
// It is a dev tool: the API stays the only authority for projects, revisions and the delivery gate.
//
// Heavy: one headless browser on the GPU, in a turn of the machine scheduler (lib/machine-turn.ts, kind
// `animation-lint`). `--software` skips both (slower, and only the determinism of layout is comparable, not the pixels).
// Exit code: 0 without lint errors, 1 with errors (the delivery would be blocked), 2 for a setup problem.
import { spawnSync } from 'node:child_process';
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ExampleError, runTool } from './lib/example-error.ts';
import { frameCapture, packageRoot, prepareExample } from './lib/example-input.ts';
import { runInMachineTurn } from './lib/machine-turn.ts';
import type { ResolvedComposition, ResolvedLayer, ResolvedScene } from '../src/composition/types.ts';
import { scenePlace, timingIn } from '../src/elements/shared/scene-tracks.ts';
import { nodeShare, resolvePath } from '../src/time/path.ts';
import { resolveTrack, trackFrames, type TrackTiming } from '../src/time/track.ts';

/**
 * Sample frames of the layout pass. MIRRORS `AnimationLint.SampleFrames` (backend Core): frame 0 and every 10th, the
 * last, start/middle/last of each scene, the end of its transition, the edges of each layer and the points and turns of
 * each animated value (of one that repeats or wobbles, the frames where it is lowest and highest; of a link to a clock, its ends). If the C# rule changes, change this too: a
 * different sample would make this tool disagree with what the API lints.
 */
export function sampleFrames(composition: ResolvedComposition): number[] {
  const last = composition.durationFrames - 1;
  const frames = new Set<number>();
  for (let frame = 0; frame <= last; frame += 10) frames.add(frame);
  frames.add(last);
  const addTracks = (props: unknown, scene: ResolvedScene, layer: ResolvedLayer | null, prop = '', nodeAt?: TrackTiming['nodeAt']): void => {
    if (typeof props !== 'object' || props === null) return;
    // The composition does not say which props are tracks: what counts is an object that reads as one that moves.
    if ('points' in props || 'wobble' in props || 'link' in props) {
      const timing = timingIn(scenePlace(composition, scene), layer, prop);
      const { track } = resolveTrack(props, { ...timing, nodeAt });
      if (track) return trackFrames(track, timing.durationFrames!).forEach((frame) => frames.add(scene.startFrame + (layer?.startFrame ?? 0) + frame));
    }
    // A point by node is of the path beside it.
    const path = Object.values(props).find((value) => Array.isArray(value?.nodes));
    const nodes = path && resolvePath(path).path;
    Object.entries(props).forEach(([name, value]) => addTracks(value, scene, layer, name, nodes ? (id) => nodeShare(nodes, id) : undefined));
  };
  for (const scene of composition.scenes) {
    frames.add(scene.startFrame);
    frames.add(scene.startFrame + Math.trunc((scene.durationFrames - 1) / 2));
    frames.add(scene.endFrame - 1);
    // First frame of the scene alone: nothing is measured while it enters.
    if (scene.transition.kind !== 'cut') frames.add(scene.startFrame + scene.transition.durationFrames);
    if (scene.kind === 'template') addTracks(scene.props, scene, null);
    else {
      for (const layer of scene.layers) {
        addTracks(layer.props, scene, layer);
        frames.add(scene.startFrame + layer.startFrame);
        frames.add(scene.startFrame + Math.min(layer.endFrame, scene.durationFrames) - 1);
      }
    }
  }
  return [...frames].filter((frame) => frame >= 0 && frame <= last).sort((a, b) => a - b);
}

async function main(): Promise<number> {
  const args = process.argv.slice(2);
  const software = args.includes('--software');
  const outIndex = args.indexOf('--out');
  const outDir = outIndex >= 0 ? args[outIndex + 1] : undefined;
  const target = args.find((arg, index) => !arg.startsWith('--') && args[index - 1] !== '--out');
  if (!target) throw new ExampleError('uso: npm run lint:example -- <documento.json> [--software] [--out <pasta>]');
  const { composition, scratch, workDir, gpuMode, base } = prepareExample(resolve(process.cwd(), target), { software });
  const input = {
    ...base,
    profile: 'lint',
    capture: frameCapture(composition),
    plan: { workers: 1, chunkFrames: null, chunks: [] },
    frames: sampleFrames(composition),
    encoder: null,
    audio: null,
    output: { lintPath: join(workDir, 'lint.json'), frameHashesPath: join(workDir, 'frame-hashes.json') },
  };
  const inputPath = join(scratch, 'render-input.json');
  writeFileSync(inputPath, JSON.stringify(input, null, 2));

  const command = [process.execPath, join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath];
  const run = software
    ? spawnSync(command[0], command.slice(1), { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
    : runInMachineTurn('animation-lint', `lint do exemplo ${basename(target, '.json')}`, 'lint-example', command);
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
    console.log(`lint de layout de ${target}: ${lint.summary.errors} erro(s), ${lint.summary.warnings} aviso(s), ${lint.layoutFrames.length} quadros medidos + ${composition.durationFrames} no movimento (${gpuMode}), em ${(last.elapsedMs / 1000).toFixed(1)} s sem a espera da fila.`);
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

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  runTool(main);
}
