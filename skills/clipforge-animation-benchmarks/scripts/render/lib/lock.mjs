// Exclusive lock for GPU-heavy F0 measurements, shared with the voice half.
//
// The lock is a file created with O_EXCL ("wx"): creation is atomic on NTFS, so
// two measurements can never both believe they own it. Content is JSON
// {owner, pid, startedAt} for humans and for the stale check. A lock older than
// `staleMs` is reported, never deleted automatically: the other half may still
// be running a long measurement and only a person should break it. The lock of a
// process that no longer exists (shutdown, kill) does not block and is removed.
import { mkdir, readFile, rm, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const STALE_MS = 3 * 60 * 60 * 1000;
// Set by `scheduler.py --measure` for the command it runs: the pid that holds the lock for it.
export const HELD_ENV = 'CLIPFORGE_HEAVY_MEASURE_HELD';
// Set by scheduler.py for whoever runs inside a turn of the machine.
export const TURN_ENV = 'CLIPFORGE_SCHEDULER_HELD';

export async function tryAcquire(lockPath, owner, now = Date.now()) {
  await mkdir(path.dirname(lockPath), { recursive: true });
  const record = { owner, pid: process.pid, startedAt: new Date(now).toISOString() };
  try {
    await writeFile(lockPath, JSON.stringify(record) + '\n', { flag: 'wx' });
    return { acquired: true, record };
  } catch (error) {
    if (error.code !== 'EEXIST') throw error;
    return { acquired: false, holder: await readHolder(lockPath) };
  }
}

export async function readHolder(lockPath) {
  try {
    return JSON.parse(await readFile(lockPath, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    // A half-written or foreign lock still blocks; it is dated by the file, so it is reported as stale in time.
    const file = await stat(lockPath).catch(() => null);
    return { owner: 'unknown', unreadable: true, ...(file && { startedAt: file.mtime.toISOString() }) };
  }
}

export function isStale(holder, now = Date.now(), staleMs = STALE_MS) {
  const started = Date.parse(holder?.startedAt ?? '');
  return Number.isFinite(started) && now - started > staleMs;
}

// The measurement this process runs inside holds the lock: waiting for it would never end.
export function heldByCaller(holder, env = process.env) {
  return Boolean(holder) && /^\d+$/.test(env[HELD_ENV] ?? '') && holder.pid === Number(env[HELD_ENV]);
}

// The owner's process is gone. A pid the system gave to another process reads as alive (then the 3 h rule
// applies). Signal 0 only asks; in doubt, alive.
export function holderGone(holder) {
  if (!Number.isInteger(holder?.pid) || holder.pid <= 0) return false;
  try {
    process.kill(holder.pid, 0);
    return false;
  } catch (error) {
    return error.code === 'ESRCH';
  }
}

// Removes the lock of a gone owner: one reclaimer at a time (a guard file) and only while the lock is still
// that owner's, so a lock someone just took stays.
export async function reclaim(lockPath, holder) {
  if (!holderGone(holder)) return false;
  const guard = lockPath + '.reclaim-js';
  try {
    await writeFile(guard, String(process.pid), { flag: 'wx' });
  } catch (error) {
    if (error.code !== 'EEXIST') throw error;
    const file = await stat(guard).catch(() => null);           // a reclaimer that died with the guard
    if (file && Date.now() - file.mtimeMs > 60_000) await rm(guard, { force: true });
    return false;
  }
  try {
    const current = await readHolder(lockPath);
    if (current?.pid !== holder.pid || current.startedAt !== holder.startedAt) return false;
    await rm(lockPath, { force: true });
    return true;
  } finally {
    await rm(guard, { force: true });
  }
}

// Releases only a lock this process owns, so a cleanup path can never delete
// the other agent's lock.
export async function release(lockPath, owner, pid = process.pid) {
  const holder = await readHolder(lockPath);
  if (!holder || holder.owner !== owner || holder.pid !== pid) return false;
  await rm(lockPath, { force: true });
  return true;
}

// Waits until the lock is free. `sleep`, `log`, `now` and `env` are injectable for tests. Inside a turn of the
// machine it refuses instead: who has the lock waits for that very turn to end (scheduler/measure_lock.py).
export async function acquire(lockPath, owner, {
  pollMs = 30_000, timeoutMs = Infinity, staleMs = STALE_MS,
  sleep = ms => new Promise(resolve => setTimeout(resolve, ms)),
  log = () => {}, now = () => Date.now(), env = process.env,
} = {}) {
  const deadline = now() + timeoutMs;
  let reportedStale = false;
  for (;;) {
    const attempt = await tryAcquire(lockPath, owner, now());
    if (attempt.acquired) return attempt.record;
    const holder = attempt.holder;
    if (heldByCaller(holder, env)) {                 // release() leaves it: owner and pid are not ours
      log({ event: 'covered', holder });
      return holder;
    }
    if (await reclaim(lockPath, holder)) {
      log({ event: 'reclaimed', holder });
      continue;
    }
    if (holder && isStale(holder, now(), staleMs) && !reportedStale) {
      reportedStale = true;
      log({ event: 'stale', holder });
    } else {
      log({ event: 'waiting', holder });
    }
    if (now() >= deadline) throw Object.assign(new Error('Lock ocupado: ' + JSON.stringify(holder)), { code: 'LOCK_TIMEOUT', holder });
    if (env[TURN_ENV]) throw Object.assign(new Error('A trava de medição está com ' + JSON.stringify(holder)
      + ' e este processo já tem uma vez da máquina: um esperaria o outro. Rode por scheduler.py --measure -- <comando>.'), { code: 'LOCK_INSIDE_TURN', holder });
    await sleep(pollMs);
  }
}
