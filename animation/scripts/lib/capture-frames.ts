// Frames of a prepared document as PNG, by the real renderer (profile `frame`).
import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { ExampleError } from './example-error.ts';
import { packageRoot, type PreparedExample } from './example-input.ts';

/** Captures the frames and returns the file of each one. */
export function captureFrames(prepared: PreparedExample, frames: readonly number[]): (frame: number) => string {
  const { base, scratch, workDir } = prepared;
  const framesDir = join(workDir, 'frames');
  const input = {
    ...base,
    profile: 'frame',
    capture: { method: 'beginFrame', fallback: 'captureScreenshot', format: 'png', quality: null, deviceScaleFactor: 1, outputWidth: 1080, outputHeight: 1920 },
    plan: { workers: 1, chunkFrames: null, chunks: [] },
    frames,
    encoder: null,
    audio: null,
    output: { framesDir, frameHashesPath: join(workDir, 'frame-hashes.json') },
  };
  const inputPath = join(scratch, 'render-input.json');
  writeFileSync(inputPath, JSON.stringify(input));
  const run = spawnSync(process.execPath, [join(packageRoot, 'render', 'cli.mjs'), '--input', inputPath], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (run.status !== 0) throw new ExampleError(`o renderer falhou (saída ${run.status}): ${(run.stdout ?? '').trim().split('\n').pop()}\n${run.stderr ?? run.error}`);
  return (frame) => join(framesDir, `frame-${frame}.png`);
}
