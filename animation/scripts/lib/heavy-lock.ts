// Cross-process lock of the shared machine's heavy renders (GPU, headless browser). The golden harness
// (tests/golden/run.ts) keeps its own copy of this protocol: same file, same JSON, same staleness rule, so the two
// serialize against each other and against the API and the other agents.
import { closeSync, openSync, readFileSync, unlinkSync, writeSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

export const HEAVY_LOCK_PATH = join(homedir(), '.cache', 'clipforge', 'animation-f0', 'heavy-measure.lock');
/** A lock older than this belongs to a crashed holder (the protocol of the shared machine). */
const STALE_MS = 3 * 60 * 60 * 1000;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function heldSince(held: { startedAt?: string; timestamp?: string }): number | null {
  const stamp = held.startedAt ?? held.timestamp;
  const time = stamp ? Date.parse(stamp) : Number.NaN;
  return Number.isNaN(time) ? null : time;
}

/** Waits for the lock (exclusive create, polling every 2 s) and returns the function that releases it. */
export async function acquireHeavyLock(owner: string, log: (message: string) => void = console.log): Promise<() => void> {
  let announced = false;
  for (;;) {
    try {
      const fd = openSync(HEAVY_LOCK_PATH, 'wx');
      const now = new Date().toISOString();
      writeSync(fd, JSON.stringify({ owner, pid: process.pid, timestamp: now, startedAt: now }));
      closeSync(fd);
      break;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
    }
    try {
      const held = JSON.parse(readFileSync(HEAVY_LOCK_PATH, 'utf8')) as { owner?: string; startedAt?: string; timestamp?: string };
      const since = heldSince(held);
      if (since !== null && Date.now() - since > STALE_MS) {
        log(`lock velho de ${held.owner} (${new Date(since).toISOString()}); removendo`);
        unlinkSync(HEAVY_LOCK_PATH);
        continue;
      }
      if (!announced) log(`aguardando o lock da GPU (${held.owner})…`);
    } catch {
      // The holder is writing or removing it right now: poll again.
    }
    announced = true;
    await sleep(2000);
  }
  return () => {
    try {
      const held = JSON.parse(readFileSync(HEAVY_LOCK_PATH, 'utf8')) as { owner?: string; pid?: number };
      // Never remove a lock another process took after ours was declared stale.
      if (held.owner === owner && held.pid === process.pid) unlinkSync(HEAVY_LOCK_PATH);
    } catch {
      // Already gone.
    }
  };
}
