import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { acquireHeavyLock, HELD_ENV } from '../scripts/lib/heavy-lock.ts';

test('the lock of the measurement around this process is not waited for, nor removed', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'cf-heavy-'));
  const lock = join(dir, 'heavy-measure.lock');
  const before = process.env[HELD_ENV];
  try {
    const held = JSON.stringify({ owner: 'scheduler-measure', pid: process.pid, startedAt: new Date().toISOString() });
    writeFileSync(lock, held);
    process.env[HELD_ENV] = String(process.pid);
    const release = await acquireHeavyLock('golden', () => {}, lock);
    release();
    assert.equal(readFileSync(lock, 'utf8'), held);
    // Without it the same file is someone else's: the caller takes the lock only after it goes away.
    delete process.env[HELD_ENV];
    let got = false;
    const waiting = acquireHeavyLock('golden', () => rmSync(lock), lock).then((own) => {
      got = true;
      return own;
    });
    const own = await waiting;
    assert.equal(got, true);
    assert.equal(JSON.parse(readFileSync(lock, 'utf8')).owner, 'golden');
    own();
    assert.equal(existsSync(lock), false);
  } finally {
    if (before === undefined) delete process.env[HELD_ENV];
    else process.env[HELD_ENV] = before;
    rmSync(dir, { recursive: true, force: true });
  }
});


test('the lock of an owner that is gone does not block', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'cf-heavy-'));
  const lock = join(dir, 'heavy-measure.lock');
  try {
    const gone = spawnSync(process.execPath, ['-e', '']).pid;
    writeFileSync(lock, JSON.stringify({ owner: 'voice', pid: gone, startedAt: new Date().toISOString() }));
    const release = await acquireHeavyLock('golden', () => assert.fail('waited'), lock);
    assert.equal(JSON.parse(readFileSync(lock, 'utf8')).owner, 'golden');
    release();
    assert.equal(existsSync(lock), false);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
