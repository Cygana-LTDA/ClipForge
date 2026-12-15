import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { chunkFileName, chunksForWorker, expectedPlan, videoPlanIssues } from '../../lib/plan.mjs';

const FIXTURES = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'fixtures', 'render-input');
const load = name => JSON.parse(readFileSync(path.join(FIXTURES, name + '.json'), 'utf8'));

test('a fórmula da API reproduz os planos das fixtures', () => {
  assert.deepEqual(expectedPlan(3000), load('draft').plan);
  assert.deepEqual(expectedPlan(270), load('delivery').plan);
});

test('último chunk é parcial e workers = min(5, chunks)', () => {
  const plan = expectedPlan(1801);
  assert.equal(plan.workers, 5);
  assert.equal(plan.chunks.length, 7);
  assert.deepEqual(plan.chunks.at(-1), { index: 6, startFrame: 1800, endFrame: 1801, worker: 1 });
  assert.equal(expectedPlan(600).workers, 2);
  assert.equal(expectedPlan(1).chunks.length, 1);
});

test('chunks cobrem [0, duração) sem lacuna nem sobreposição', () => {
  for (const duration of [1, 299, 300, 301, 5399, 9000]) {
    const { chunks } = expectedPlan(duration);
    let next = 0;
    for (const chunk of chunks) {
      assert.equal(chunk.startFrame, next);
      assert.ok(chunk.endFrame > chunk.startFrame);
      next = chunk.endFrame;
    }
    assert.equal(next, duration);
  }
});

test('cada worker recebe os seus chunks em ordem crescente', () => {
  const plan = expectedPlan(3000);
  const shuffled = { ...plan, chunks: [...plan.chunks].reverse() };
  assert.deepEqual(chunksForWorker(shuffled, 0).map(chunk => chunk.index), [0, 5]);
  assert.deepEqual(chunksForWorker(shuffled, 4).map(chunk => chunk.index), [4, 9]);
});

test('plano coerente não tem issues; incoerências apontam o campo', () => {
  assert.deepEqual(videoPlanIssues(expectedPlan(3000), 3000), []);
  assert.deepEqual(videoPlanIssues(expectedPlan(900, { chunkFrames: 90, maxWorkers: 4 }), 900), []);
  const shifted = expectedPlan(900);
  shifted.chunks[1].startFrame = 299;
  assert.equal(videoPlanIssues(shifted, 900)[0].path, '$.plan.chunks[1].startFrame');
  assert.equal(videoPlanIssues({ ...expectedPlan(900), chunkFrames: 0 }, 900)[0].path, '$.plan.chunkFrames');
  assert.equal(videoPlanIssues({ ...expectedPlan(900), workers: 4 }, 900)[0].path, '$.plan.workers');
  assert.equal(videoPlanIssues({ ...expectedPlan(900), chunks: [] }, 900)[0].path, '$.plan.chunks');
  assert.equal(videoPlanIssues(expectedPlan(900), 1200)[0].path, '$.plan.chunks');
});

test('nome do arquivo de chunk', () => {
  assert.equal(chunkFileName(7), 'chunk-0007.mp4');
});

// Overlay (render-input v3): the same geometry shifted to the range [s, e).
test('plano do overlay desloca os chunks para o trecho', () => {
  assert.deepEqual(expectedPlan(120, { startFrame: 30 }), load('overlay').plan);
  const plan = expectedPlan(1000, { startFrame: 100 });
  assert.equal(plan.workers, 3);
  assert.deepEqual(plan.chunks.map(chunk => [chunk.startFrame, chunk.endFrame, chunk.worker]), [[100, 400, 0], [400, 700, 1], [700, 1000, 2]]);
  assert.deepEqual(videoPlanIssues(plan, 1000, '$.plan', 100), []);
  assert.ok(videoPlanIssues(expectedPlan(1000), 1000, '$.plan', 100).length > 0);
});
