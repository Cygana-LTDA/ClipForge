// A turn of the machine scheduler (docs/index.html#fila-recursos) around one command, for the dev tools that draw on
// the GPU without the API. The Python module owns the protocol; CLIPFORGE_PYTHON chooses the interpreter.
import { spawnSync } from 'node:child_process';
import type { SpawnSyncReturns } from 'node:child_process';
import { join } from 'node:path';
import { repoRoot } from './example-input.ts';

/** Holds the turn while the command runs; the command's exit code is the program's. */
const QUEUED = `
import subprocess, sys
sys.path.insert(0, sys.argv[1])
import scheduler
with scheduler.machine_turn(sys.argv[2], sys.argv[3], priority=scheduler.SHORT, label=sys.argv[4]):
    code = subprocess.run(sys.argv[5:]).returncode
sys.exit(code)
`;

/** Runs `command` in a turn of `kind`, a row of scheduler/job-resources.json. */
export function runInMachineTurn(
  kind: 'animation-render' | 'animation-lint',
  description: string,
  label: string,
  command: readonly string[],
): SpawnSyncReturns<string> {
  return spawnSync(process.env.CLIPFORGE_PYTHON ?? 'python', ['-c', QUEUED, join(repoRoot, 'scheduler'), kind, description, label, ...command], {
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
    env: { ...process.env, PYTHONUTF8: '1' },
  });
}
