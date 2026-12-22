import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { acquire, HELD_ENV, release } from '../integration/lock.mjs';

test('the lock of the measurement around this process is not waited for, nor removed', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-heavy-'));
  const lockPath = path.join(dir, 'heavy-measure.lock');
  const before = process.env[HELD_ENV];
  try {
    const held = JSON.stringify({ owner: 'scheduler-measure', pid: 333, startedAt: new Date().toISOString() });
    await writeFile(lockPath, held);
    process.env[HELD_ENV] = '333';
    const record = await acquire('render-integration', { lockPath, pollMs: 10 });
    assert.equal(record.pid, 333);
    assert.equal(await release('render-integration', { lockPath }), false);
    assert.equal(await readFile(lockPath, 'utf8'), held);
  } finally {
    if (before === undefined) delete process.env[HELD_ENV];
    else process.env[HELD_ENV] = before;
    await rm(dir, { recursive: true, force: true });
  }
});


test('the lock of an owner that is gone is replaced', async () => {
  const dir = await mkdtemp(path.join(os.tmpdir(), 'cf-heavy-'));
  const lockPath = path.join(dir, 'heavy-measure.lock');
  try {
    const gone = spawnSync(process.execPath, ['-e', '']).pid;
    await writeFile(lockPath, JSON.stringify({ owner: 'voice', pid: gone, startedAt: new Date().toISOString() }));
    const record = await acquire('render-integration', { lockPath, pollMs: 10 });
    assert.equal(record.pid, process.pid);
    assert.equal(await release('render-integration', { lockPath }), true);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
