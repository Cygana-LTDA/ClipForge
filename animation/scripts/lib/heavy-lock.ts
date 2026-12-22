// Cross-process lock of the shared machine's heavy renders (GPU, headless browser). The golden harness
// (tests/golden/run.ts) keeps its own copy of this protocol: same file, same JSON, same staleness rule, so the two
// serialize against each other and against the API and the other agents.
import { closeSync, openSync, readFileSync, statSync, unlinkSync, writeSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

export const HEAVY_LOCK_PATH = join(homedir(), '.cache', 'clipforge', 'animation-f0', 'heavy-measure.lock');
/** A lock older than this belongs to a crashed holder (the protocol of the shared machine). */
const STALE_MS = 3 * 60 * 60 * 1000;
/** Set by `scheduler.py --measure` for the command it runs: the pid that holds the lock for it. */
export const HELD_ENV = 'CLIPFORGE_HEAVY_MEASURE_HELD';

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function heldSince(held: { startedAt?: string; timestamp?: string }): number | null {
  const stamp = held.startedAt ?? held.timestamp;
  const time = stamp ? Date.parse(stamp) : Number.NaN;
  return Number.isNaN(time) ? null : time;
}

/** The measurement this process runs inside holds the lock: waiting for it would never end. */
function heldByCaller(pid: number | undefined): boolean {
  const value = process.env[HELD_ENV] ?? '';
  return /^\d+$/.test(value) && pid === Number(value);
}

/**
 * Removes the lock of an owner whose process is gone (shutdown, kill): one reclaimer at a time (a guard file)
 * and only while the lock is still that owner's. A pid the system gave to another process reads as alive, and
 * the 3 h rule applies. Signal 0 only asks; in doubt, alive.
 */
export function reclaimIfGone(path: string, pid: unknown): boolean {
  if (!Number.isInteger(pid) || (pid as number) <= 0) return false;
  try {
    process.kill(pid as number, 0);
    return false;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== 'ESRCH') return false;
  }
  const guard = `${path}.reclaim-js`;
  try {
    closeSync(openSync(guard, 'wx'));
  } catch {
    // another reclaimer; one that died with the guard is cleared for the next try
    try {
      if (Date.now() - statSync(guard).mtimeMs > 60_000) unlinkSync(guard);
    } catch {
      // already gone
    }
    return false;
  }
  try {
    if ((JSON.parse(readFileSync(path, 'utf8')) as { pid?: number }).pid !== pid) return false;
    unlinkSync(path);
    return true;
  } catch {
    return false;
  } finally {
    unlinkSync(guard);
  }
}

/**
 * Waits for the lock (exclusive create, polling every 2 s) and returns the function that releases it. Inside
 * `scheduler.py --measure` the lock of the measurement covers the caller, and releasing leaves it in place.
 */
export async function acquireHeavyLock(
  owner: string,
  log: (message: string) => void = console.log,
  path: string = HEAVY_LOCK_PATH,
): Promise<() => void> {
  let announced = false;
  for (;;) {
    try {
      const fd = openSync(path, 'wx');
      const now = new Date().toISOString();
      writeSync(fd, JSON.stringify({ owner, pid: process.pid, timestamp: now, startedAt: now }));
      closeSync(fd);
      break;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
    }
    try {
      const held = JSON.parse(readFileSync(path, 'utf8')) as { owner?: string; pid?: number; startedAt?: string; timestamp?: string };
      if (heldByCaller(held.pid)) return () => {};
      if (reclaimIfGone(path, held.pid)) continue;
      const since = heldSince(held);
      if (since !== null && Date.now() - since > STALE_MS) {
        log(`lock velho de ${held.owner} (${new Date(since).toISOString()}); removendo`);
        unlinkSync(path);
        continue;
      }
      if (!announced) log(`aguardando o lock da GPU (${held.owner})…`);
    } catch {
      // The holder is writing or removing it right now; one left half written for 3 h is abandoned.
      try {
        if (Date.now() - statSync(path).mtimeMs > STALE_MS) unlinkSync(path);
      } catch {
        // already gone
      }
    }
    announced = true;
    await sleep(2000);
  }
  return () => {
    try {
      const held = JSON.parse(readFileSync(path, 'utf8')) as { owner?: string; pid?: number };
      // Never remove a lock another process took after ours was declared stale.
      if (held.owner === owner && held.pid === process.pid) unlinkSync(path);
    } catch {
      // Already gone.
    }
  };
}
