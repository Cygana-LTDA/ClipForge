// Pattern (src/time/pattern.ts): the shared fixture, and what the approved plan promises about a rule: the same seed is the
// same drawing, and one more copy changes no other.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { copyFrame, resolvePattern, type MotionPattern } from '../src/time/pattern.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

const fixture = JSON.parse(readFileSync(join(fixturesRoot, 'patterns', 'patterns.json'), 'utf8'));
const read = (rule: unknown): MotionPattern => {
  const { pattern, issues } = resolvePattern(rule);
  assert.ok(pattern, JSON.stringify(issues));
  return pattern;
};
const SCATTER = { kind: 'scatter', area: { x: 0, y: 0, width: 1000, height: 1000 }, jitter: 0.05 };

describe('shared fixture', () => {
  test('where, how and when each copy is drawn', () => {
    for (const { name, rule, copies, frames, clock } of fixture.valid) {
      const pattern = read(rule);
      assert.equal(pattern.copies.length, copies.length, name);
      pattern.copies.forEach((copy, i) => {
        const [x, y, scale, rotation, delay, hidden] = copies[i];
        [[copy.x, x], [copy.y, y], [copy.scale, scale], [copy.rotation, rotation]].forEach(([got, wanted], k) => assert.ok(Math.abs(got - wanted) < 1e-6, `${name}, cópia ${i}, ${fixture.columns[k]}: ${got} ≠ ${wanted}`));
        assert.deepEqual([copy.index, copy.delay, copy.hidden], [i, delay, hidden], `${name}, cópia ${i}`);
        frames.forEach((frame: number, k: number) => assert.equal(copyFrame(pattern, copy, frame), clock[k][i], `${name}, cópia ${i}, quadro ${frame}`));
      });
    }
  });

  test('every mistake is refused, with its reason and its place', () => {
    for (const { name, rule, issues } of fixture.invalid) {
      const { pattern, issues: found } = resolvePattern(rule);
      assert.equal(pattern, null, name);
      assert.deepEqual(found.map(({ code, path }) => `${code} ${path}`).sort(), issues, name);
      for (const { message } of found) assert.ok(message.length > 20, name);
    }
  });
});

test('one more copy moves no other, in any seed', () => {
  for (let seed = 0; seed < 20; seed++) {
    const rule = (count: number) => ({ count, seed, place: SCATTER, time: { kind: 'together' }, vary: { x: 9, scale: 0.4, rotation: 90, delay: 12 } });
    assert.deepEqual(read(rule(40)).copies, read(rule(41)).copies.slice(0, 40));
  }
});

test('scattered copies keep a distance from each other, which a plain draw does not', () => {
  for (let seed = 0; seed < 50; seed++) {
    const { copies } = read({ count: 30, seed, place: SCATTER, time: { kind: 'together' } });
    const nearest = Math.min(...copies.flatMap((a, i) => copies.slice(i + 1).map((b) => Math.hypot(a.x - b.x, a.y - b.y))));
    assert.ok(nearest > 50, `semente ${seed}: ${nearest.toFixed(1)} px`);
  }
});

test('before the drawing starts there is no copy, not even in a phase', () => {
  const phase = read({ count: 3, seed: 1, place: SCATTER, time: { kind: 'phase', cycle: 30, frames: 30, order: 'forward' } });
  assert.deepEqual(phase.copies.map((copy) => copyFrame(phase, copy, -1)), [null, null, null]);
});
