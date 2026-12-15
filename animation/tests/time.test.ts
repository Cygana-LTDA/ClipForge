import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import {
  Easing,
  activeSlot,
  createRandom,
  cubicBezier,
  interpolate,
  interpolateColor,
  progress,
  random,
  randomInt,
  sequence,
  spring,
  springSettleFrame,
  stagger,
} from '../src/time/index.ts';

const close = (actual: number, expected: number, epsilon = 1e-6) =>
  assert.ok(Math.abs(actual - expected) <= epsilon, `${actual} ≈ ${expected}`);

describe('interpolate', () => {
  test('maps linearly inside the range', () => {
    assert.equal(interpolate(5, [0, 10], [0, 100]), 50);
    assert.equal(interpolate(15, [10, 20, 30], [0, 1, 0]), 0.5);
    assert.equal(interpolate(25, [10, 20, 30], [0, 1, 0]), 0.5);
  });

  test('clamps by default on both sides', () => {
    assert.equal(interpolate(-5, [0, 10], [0, 100]), 0);
    assert.equal(interpolate(50, [0, 10], [0, 100]), 100);
  });

  test('extend and identity extrapolation', () => {
    assert.equal(interpolate(20, [0, 10], [0, 100], { extrapolateRight: 'extend' }), 200);
    assert.equal(interpolate(-10, [0, 10], [0, 100], { clamp: false }), -100);
    assert.equal(interpolate(42, [0, 10], [0, 100], { extrapolateRight: 'identity' }), 42);
  });

  test('applies easing per segment', () => {
    assert.equal(interpolate(5, [0, 10], [0, 100], { easing: Easing.quad }), 25);
  });

  test('rejects bad ranges and values', () => {
    assert.throws(() => interpolate(1, [0], [0]), RangeError);
    assert.throws(() => interpolate(1, [0, 0], [0, 1]), RangeError);
    assert.throws(() => interpolate(1, [0, 1], [0, 1, 2]), RangeError);
    assert.throws(() => interpolate(Number.NaN, [0, 1], [0, 1]), RangeError);
  });

  test('progress and colors', () => {
    assert.equal(progress(15, 10, 10), 0.5);
    assert.equal(progress(30, 10, 10), 1);
    assert.equal(interpolateColor(0.5, '#000000', '#FFFFFF'), '#808080');
  });
});

describe('easing', () => {
  test('cubicBezier matches the curve end points and is monotonic for CSS ease', () => {
    const ease = Easing.css.ease;
    assert.equal(ease(0), 0);
    assert.equal(ease(1), 1);
    let previous = 0;
    for (let i = 1; i <= 100; i++) {
      const value = ease(i / 100);
      assert.ok(value >= previous - 1e-9, `monotonic at ${i}`);
      previous = value;
    }
    // Reference value of CSS `ease` at 0.5 (solved independently): ~0.8024.
    close(ease(0.5), 0.8024033877399112, 1e-4);
  });

  test('linear control points give the identity', () => {
    const linear = cubicBezier(0.3, 0.3, 0.7, 0.7);
    close(linear(0.37), 0.37);
  });

  test('cubicBezier is deterministic call after call', () => {
    const curve = cubicBezier(0.16, 1, 0.3, 1);
    const first = [0.1, 0.5, 0.9].map(curve);
    const second = [0.9, 0.5, 0.1].map(curve).reverse();
    assert.deepEqual(first, second);
  });

  test('rejects x outside [0, 1]', () => {
    assert.throws(() => cubicBezier(-0.1, 0, 1, 1), RangeError);
  });

  test('in/out/inOut', () => {
    close(Easing.out(Easing.quad)(0.5), 0.75);
    close(Easing.inOut(Easing.cubic)(0.5), 0.5);
    close(Easing.inOut(Easing.cubic)(0.25), 0.0625);
  });
});

describe('spring', () => {
  test('starts at from and settles at to', () => {
    assert.equal(spring({ frame: 0, fps: 30 }), 0);
    close(spring({ frame: 600, fps: 30 }), 1, 1e-4);
    assert.equal(spring({ frame: -3, fps: 30, from: 2, to: 5 }), 2);
  });

  test('is a pure function of the frame (seek order does not matter)', () => {
    const forward = Array.from({ length: 60 }, (_, f) => spring({ frame: f, fps: 30 }));
    const backward = Array.from({ length: 60 }, (_, i) => spring({ frame: 59 - i, fps: 30 })).reverse();
    assert.deepEqual(forward, backward);
  });

  test('underdamped overshoots, overshootClamping does not', () => {
    const peak = Math.max(...Array.from({ length: 60 }, (_, f) => spring({ frame: f, fps: 30 })));
    assert.ok(peak > 1);
    const clamped = Math.max(...Array.from({ length: 60 }, (_, f) => spring({ frame: f, fps: 30, config: { overshootClamping: true } })));
    assert.ok(clamped <= 1);
  });

  test('critically damped and overdamped never overshoot', () => {
    for (const damping of [20, 40]) {
      const values = Array.from({ length: 90 }, (_, f) => spring({ frame: f, fps: 30, config: { damping, stiffness: 100, mass: 1 } }));
      assert.ok(values.every((v) => v <= 1 + 1e-9), `damping ${damping}`);
      close(values[89], 1, 0.02);
    }
  });

  test('durationInFrames settles at the requested frame', () => {
    const value = spring({ frame: 20, fps: 30, durationInFrames: 20, config: { damping: 200 } });
    close(value, 1, 0.002);
    assert.ok(springSettleFrame(30, { damping: 200 }) > 0);
  });

  test('delay holds the start value', () => {
    assert.equal(spring({ frame: 9, fps: 30, delay: 10 }), 0);
  });
});

describe('sequence and stagger', () => {
  test('lays slots back to back with gap and offset', () => {
    const slots = sequence([30, 45, 15], { offset: 10, gap: 5 });
    assert.deepEqual(
      slots.map((s) => [s.from, s.to]),
      [
        [10, 40],
        [45, 90],
        [95, 110],
      ],
    );
    assert.equal(activeSlot(slots, 44), -1);
    assert.equal(activeSlot(slots, 45), 1);
  });

  test('stagger orders', () => {
    assert.deepEqual(stagger(4, { each: 3 }), [0, 3, 6, 9]);
    assert.deepEqual(stagger(3, { each: 2, from: 10, order: 'reverse' }), [14, 12, 10]);
    assert.deepEqual(stagger(5, { each: 1, order: 'center' }), [2, 1, 0, 1, 2]);
    assert.deepEqual(stagger(5, { each: 1, order: 'edges' }), [0, 1, 2, 1, 0]);
  });

  test('rejects non-integer durations', () => {
    assert.throws(() => sequence([1.5]), RangeError);
  });
});

describe('random', () => {
  test('same seed, same value; values in [0, 1)', () => {
    assert.equal(random('grain-12'), random('grain-12'));
    assert.notEqual(random('grain-12'), random('grain-13'));
    for (let i = 0; i < 500; i++) {
      const v = random(i);
      assert.ok(v >= 0 && v < 1);
    }
  });

  test('numbers and strings are distinct seeds', () => {
    assert.notEqual(random(1), random('1'));
  });

  test('stable reference values (guards against accidental algorithm changes)', () => {
    // If these change, every render that uses random() changes: bump template
    // versions instead of editing the generator.
    assert.deepEqual([random('a'), random(0), random('clipforge')].map((v) => v.toFixed(12)), REFERENCE_VALUES);
  });

  test('streams repeat from the same seed', () => {
    const a = createRandom('particles');
    const b = createRandom('particles');
    const first = Array.from({ length: 5 }, () => a.next());
    assert.deepEqual(first, Array.from({ length: 5 }, () => b.next()));
    assert.equal(new Set(first).size, 5);
  });

  test('randomInt is inclusive', () => {
    const values = new Set(Array.from({ length: 200 }, (_, i) => randomInt(i, 1, 3)));
    assert.deepEqual([...values].sort(), [1, 2, 3]);
  });
});

const REFERENCE_VALUES = ['0.458654225804', '0.486683664843', '0.624556919327'];
