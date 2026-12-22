// Exclusive lock for GPU-heavy runs on the render desktop, shared with the F0
// voice/render benchmarks (same file and format as
// skills/clipforge-animation-benchmarks/scripts/render/lib/lock.mjs).
//
// Creation with "wx" is atomic on NTFS, so two runs can never both own it.
// Content: {"owner","pid","startedAt"}. A lock older than 3 h is treated as
// abandoned and replaced; anything younger is waited for.
import os from 'node:os';
import path from 'node:path';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';

export const LOCK_PATH = process.env.CLIPFORGE_F0_LOCK ?? path.join(os.homedir(), '.cache', 'clipforge', 'animation-f0', 'heavy-measure.lock');
export const STALE_MS = 3 * 60 * 60 * 1000;
// Set by `scheduler.py --measure` for the command it runs: the pid that holds the lock for it.
export const HELD_ENV = 'CLIPFORGE_HEAVY_MEASURE_HELD';

async function holder(lockPath) {
  try {
    return JSON.parse(await readFile(lockPath, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    return { owner: 'unknown', unreadable: true };
  }
}

export async function acquire(owner, { lockPath = LOCK_PATH, pollMs = 2000, log = () => {} } = {}) {
  await mkdir(path.dirname(lockPath), { recursive: true });
  let lastOwner = null;
  for (;;) {
    const record = { owner, pid: process.pid, startedAt: new Date().toISOString() };
    try {
      await writeFile(lockPath, JSON.stringify(record) + '\n', { flag: 'wx' });
      return record;
    } catch (error) {
      if (error.code !== 'EEXIST') throw error;
    }
    const current = await holder(lockPath);
    // The measurement this process runs inside: waiting would never end, and release() leaves it.
    if (/^\d+$/.test(process.env[HELD_ENV] ?? '') && current?.pid === Number(process.env[HELD_ENV])) return current;
    const started = Date.parse(current?.startedAt ?? '');
    if (Number.isFinite(started) && Date.now() - started > STALE_MS) {
      log('lock abandonado (' + JSON.stringify(current) + '); substituindo');
      await rm(lockPath, { force: true });
      continue;
    }
    const key = JSON.stringify(current);
    if (key !== lastOwner) {
      log('aguardando o lock de ' + key);
      lastOwner = key;
    }
    await new Promise(resolve => setTimeout(resolve, pollMs));
  }
}

// Releases only a lock this process owns.
export async function release(owner, { lockPath = LOCK_PATH } = {}) {
  const current = await holder(lockPath);
  if (!current || current.owner !== owner || current.pid !== process.pid) return false;
  await rm(lockPath, { force: true });
  return true;
}
