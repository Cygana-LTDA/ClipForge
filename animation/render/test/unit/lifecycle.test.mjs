import assert from 'node:assert/strict';
import { EventEmitter } from 'node:events';
import { test } from 'node:test';
import { Cleanup, installCancellation } from '../../lib/lifecycle.mjs';

// A ChildProcess stand-in: kill() records the call and emits 'close' later.
function fakeChild(log, name, { exitCode = null } = {}) {
  const child = new EventEmitter();
  child.exitCode = exitCode;
  child.signalCode = null;
  child.kill = () => {
    log.push('kill ' + name);
    setTimeout(() => { child.signalCode = 'SIGTERM'; child.emit('close', null, 'SIGTERM'); }, 5);
    return true;
  };
  return child;
}

function fakeBrowser(log, name, { hangs = false } = {}) {
  const processHandle = { kill: signal => log.push('kill-browser ' + name + ' ' + signal) };
  return {
    close: () => {
      log.push('close ' + name);
      return hangs ? new Promise(() => {}) : Promise.resolve();
    },
    process: () => processHandle,
  };
}

test('cleanup mata FFmpeg, fecha navegadores e só então apaga os parciais', async () => {
  const log = [];
  const cleanup = new Cleanup({ remove: async target => log.push('rm ' + target) });
  cleanup.trackChild(fakeChild(log, 'ffmpeg-0'));
  cleanup.trackChild(fakeChild(log, 'ffmpeg-done', { exitCode: 0 }));
  cleanup.trackBrowser(fakeBrowser(log, 'b0'));
  cleanup.trackPath('W/chunks');
  cleanup.trackPath('W/partial.mp4');
  const failures = await cleanup.run();
  assert.deepEqual(failures, []);
  assert.deepEqual(log, ['kill ffmpeg-0', 'close b0', 'rm W/chunks', 'rm W/partial.mp4']);
});

test('navegador travado é morto pelo pid', async () => {
  const log = [];
  const cleanup = new Cleanup({ remove: async () => {}, browserCloseMs: 20 });
  cleanup.trackBrowser(fakeBrowser(log, 'b1', { hangs: true }));
  await cleanup.run();
  assert.deepEqual(log, ['close b1', 'kill-browser b1 SIGKILL']);
});

test('cleanup é idempotente e não apaga o que foi entregue', async () => {
  const removed = [];
  const cleanup = new Cleanup({ remove: async target => removed.push(target) });
  cleanup.trackPath('W/partial.mp4');
  cleanup.trackPath('W/frame-hashes.json');
  cleanup.trackPath('W/chunks');
  cleanup.forgetPath('W/partial.mp4');
  cleanup.forgetPath('W/frame-hashes.json');
  await Promise.all([cleanup.run(), cleanup.run()]);
  await cleanup.run();
  assert.deepEqual(removed, ['W/chunks']);
});

test('stopProcesses não apaga arquivos e pode repetir', async () => {
  const log = [];
  const cleanup = new Cleanup({ remove: async target => log.push('rm ' + target) });
  cleanup.trackChild(fakeChild(log, 'ffmpeg'));
  cleanup.trackPath('W/chunks');
  await cleanup.stopProcesses();
  await cleanup.stopProcesses();
  assert.deepEqual(log, ['kill ffmpeg']);
});

test('falha ao apagar é devolvida, não lançada', async () => {
  const cleanup = new Cleanup({ remove: async () => { throw new Error('EBUSY'); } });
  cleanup.trackPath('W/x');
  const failures = await cleanup.run();
  assert.equal(failures[0].message, 'EBUSY');
});

function fakeProcess() {
  const proc = new EventEmitter();
  proc.stdin = new EventEmitter();
  proc.stdin.resume = () => {};
  proc.stdin.pause = () => {};
  return proc;
}

test('SIGINT, SIGTERM e SIGBREAK cancelam uma vez só', () => {
  for (const signal of ['SIGINT', 'SIGTERM', 'SIGBREAK']) {
    const proc = fakeProcess();
    const reasons = [];
    const remove = installCancellation({ proc, onCancel: reason => reasons.push(reason) });
    proc.emit(signal);
    proc.emit(signal);
    assert.deepEqual(reasons, [signal]);
    remove();
    assert.equal(proc.listenerCount(signal), 0);
  }
});

test('stdin fechado só cancela com watchStdin', () => {
  const quiet = fakeProcess();
  const reasons = [];
  installCancellation({ proc: quiet, onCancel: reason => reasons.push(reason) });
  quiet.stdin.emit('end');
  assert.deepEqual(reasons, []);
  const watching = fakeProcess();
  const remove = installCancellation({ proc: watching, watchStdin: true, onCancel: reason => reasons.push(reason) });
  watching.stdin.emit('end');
  watching.stdin.emit('close');
  assert.deepEqual(reasons, ['stdin']);
  remove();
  assert.equal(watching.stdin.listenerCount('end'), 0);
});
