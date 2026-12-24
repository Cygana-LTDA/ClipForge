// Motion curves and animated values (src/time/curve.ts, track.ts): the shared fixture, by equality; the numbers of the
// approved plan; and what a fixture cannot say (numbers JSON does not write, messages, the engine's own easing).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fitCurve, parseCurve, type MotionCurve } from '../src/time/curve.ts';
import { Easing } from '../src/time/easing.ts';
import { resolveTrack, roundHalfUp, trackAt, trackExtent, trackRangeIssues, trackTurns, trackWarnings, type Track, type TrackTiming } from '../src/time/track.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

const fixture = JSON.parse(readFileSync(join(fixturesRoot, 'curves', 'curves.json'), 'utf8'));

function curveOf(text: string): MotionCurve {
  const parsed = parseCurve(text);
  assert.ok(parsed.ok, `${text}: ${parsed.ok ? '' : parsed.error.message}`);
  return parsed.curve;
}

const timing = (durationFrames: number, words: Record<string, number> = {}): TrackTiming => ({ durationFrames, wordFrame: (word) => words[word] });

function trackOf(input: unknown, at: TrackTiming): Track {
  const { track, issues } = resolveTrack(input, at);
  assert.ok(track, JSON.stringify(issues));
  return track;
}

const issueKeys = (issues: readonly { code: string; path: string }[]) => issues.map(({ code, path }) => `${code} ${path}`).sort();

/** Same number to the last bit (0 and -0 count as the same). */
function same(actual: number, expected: number, what: string): void {
  assert.ok(actual === expected, `${what}: ${actual} ≠ ${expected}`);
}

describe('shared fixture', () => {
  test('curves give exactly the expected numbers', () => {
    for (const { curve, frames, at, values } of fixture.curves) {
      const { at: progress } = curveOf(curve);
      at.forEach((k: number, i: number) => same(progress(k / frames), values[i], `${curve} ${k}/${frames}`));
    }
  });

  test('extremes and turns of a curve', () => {
    for (const { curve, min, max, turns } of fixture.extents) {
      const read = curveOf(curve);
      same(read.min, min, `${curve} min`);
      same(read.max, max, `${curve} max`);
      assert.deepEqual(read.turns, turns, curve);
    }
  });

  test('elastic and bounce fitted to a segment', () => {
    for (const { curve, frames, stretches, values } of fixture.fits) {
      const read = fitCurve(curveOf(curve), frames);
      assert.deepEqual(read.stretches, stretches, `${curve} em ${frames}`);
      values.forEach((value: number, k: number) => same(read.at(k / frames), value, `${curve} ${k}/${frames}`));
    }
  });

  test('invalid texts are refused with the expected reason and a message', () => {
    for (const { curve, code } of fixture.invalidCurves) {
      const parsed = parseCurve(curve);
      assert.ok(!parsed.ok, `aceitou ${JSON.stringify(curve)}`);
      assert.equal(parsed.error.code, code, JSON.stringify(curve));
      assert.ok(parsed.error.message.length > 20 && parsed.error.message.length < 400, parsed.error.message);
    }
  });

  test('tracks: values, extremes and turns', () => {
    for (const { name, track, durationFrames, words, at, values, min, max, turns } of fixture.tracks) {
      const read = trackOf(track, timing(durationFrames, words));
      at.forEach((frame: number, i: number) => same(trackAt(read, frame), values[i], `${name}, quadro ${frame}`));
      assert.deepEqual(trackExtent(read), { min, max }, name);
      assert.deepEqual(trackTurns(read), turns, name);
    }
  });

  test('invalid tracks report every problem, each in its place', () => {
    const { durationFrames, words, cases } = fixture.invalidTracks;
    for (const { name, track, issues } of cases) {
      const result = resolveTrack(track, timing(durationFrames, words));
      assert.equal(result.track, null, name);
      assert.deepEqual(issueKeys(result.issues), issueKeys(issues), name);
    }
  });

  test('what depends on a timing nobody knows is not reported', () => {
    for (const { name, track, durationFrames, words, issues } of fixture.partialTiming) {
      const wordFrame = words === 'none' ? undefined : words && ((word: number) => words[word]);
      assert.deepEqual(issueKeys(resolveTrack(track, { durationFrames, wordFrame }).issues), issueKeys(issues), name);
    }
    assert.equal(resolveTrack({ points: [{ frame: 0, from: 'end', value: 0 }] }, { durationFrames: null }).track, null);
  });

  test('warnings', () => {
    for (const { name, track, durationFrames, issues } of fixture.warnings) {
      const warnings = trackWarnings(trackOf(track, timing(durationFrames)));
      assert.deepEqual(issueKeys(warnings), issueKeys(issues), name);
    }
  });

  test('range of a property', () => {
    for (const { name, track, durationFrames, min, max, paths } of fixture.ranges) {
      const issues = trackRangeIssues(trackOf(track, timing(durationFrames)), min, max);
      assert.deepEqual(issues.map(({ code, path }) => [code, path]), paths.map((path: string) => ['track.range', path]), name);
    }
  });

  test('rounding to a pixel', () => {
    for (const { value, pixel } of fixture.rounding) same(roundHalfUp(value), pixel, `${value}`);
  });
});

describe('numbers of the approved plan (plano-tecnico, sections 2 and 11)', () => {
  const pixels = (curve: string, distance: number, frames: number) => {
    const track = trackOf({ points: [{ frame: 0, value: 0, curve }, { frame: frames, value: distance }] }, timing(frames + 1));
    return Array.from({ length: frames + 1 }, (_, frame) => roundHalfUp(trackAt(track, frame))).join(' ');
  };

  test('300 px in 12 frames', () => {
    assert.equal(pixels('linear', 300, 12), '0 25 50 75 100 125 150 175 200 225 250 275 300');
    assert.equal(pixels('ease-out', 300, 12), '0 69 126 173 211 240 263 278 289 295 299 300 300');
    assert.equal(pixels('speed(0.1,0.3)', 300, 12), '0 17 58 100 142 182 218 248 271 287 296 299 300');
    assert.equal(pixels('speed(0.2,0.4)', 300, 12), '0 6 34 75 117 158 199 234 263 283 294 299 300');
  });

  test('40 px in 6 drawings', () => {
    assert.equal(pixels('linear', 40, 6), '0 7 13 20 27 33 40');
    assert.equal(pixels('bezier(.16,1,.3,1)', 40, 6), '0 27 36 39 40 40 40');
    assert.equal(pixels('speed(0.1,0.3)', 40, 6), '0 8 19 29 36 39 40');
    assert.equal(pixels('elastic(2,0.1)', 40, 6), '0 31 42 44 38 39 40');
  });

  test('a stamp that falls 40 px, and an arrow that passes the point by 8%', () => {
    assert.equal(pixels('bounce(3,0.25)', 40, 6), '0 10 40 30 40 40 40');
    assert.equal(pixels('bounce(2,0.25)', 40, 9), '0 3 10 23 40 31 31 40 38 40');
    assert.equal(pixels('bounce(2,0.25)', 40, 12), '0 2 6 14 26 40 34 30 30 34 40 38 40');
    assert.equal(pixels('elastic(1,0.08)', 300, 18), '0 81 147 199 241 271 294 308 317 322 324 324 323 319 315 309 305 301 300');
  });
});

describe('curves', () => {
  test('the simple ones are the arithmetic the engine already has', () => {
    const engine = { linear: Easing.linear, 'ease-in': Easing.cubic, 'ease-out': Easing.out(Easing.cubic), 'ease-in-out': Easing.inOut(Easing.cubic) };
    for (const [name, easing] of Object.entries(engine)) {
      const { at } = curveOf(name);
      for (let k = 0; k <= 997; k++) same(at(k / 997), easing(k / 997), `${name} ${k}/997`);
    }
  });

  test('speed: never goes back, tops at 2 / (1 + b - a) and mirrors', () => {
    for (const [a, b] of [[0, 0], [1, 1], [0.5, 0.5], [0.1, 0.3], [0.15, 0.85]]) {
      const { at } = curveOf(`speed(${a},${b})`);
      const mirror = curveOf(`speed(${Number((1 - b).toFixed(4))},${Number((1 - a).toFixed(4))})`).at;
      let fastest = 0;
      for (let k = 1; k <= 1000; k++) {
        const step = at(k / 1000) - at((k - 1) / 1000);
        assert.ok(step >= 0, `speed(${a},${b}) volta em ${k}`);
        fastest = Math.max(fastest, step * 1000);
        assert.ok(Math.abs(at(k / 1000) + mirror(1 - k / 1000) - 1) < 1e-12, `speed(${a},${b}) ${k}`);
      }
      assert.ok(Math.abs(fastest - 2 / (1 + b - a)) < 1e-4, `speed(${a},${b}): ${fastest}`);
    }
  });

  test('every hit of a bounce and every extreme of an elastic is a drawn frame, whatever the length', () => {
    for (let frames = 8; frames <= 90; frames++) {
      const bounce = fitCurve(curveOf('bounce(2,0.25)'), frames);
      for (const end of bounce.stretches!) same(bounce.at(Math.round(end * frames) / frames), 1, `batida em ${end * frames} de ${frames}`);
      const elastic = fitCurve(curveOf('elastic(2,0.1)'), frames);
      const drawn = Array.from({ length: frames + 1 }, (_, k) => elastic.at(k / frames));
      same(Math.max(...drawn), 1.1, `pico em ${frames}`);
      assert.equal(drawn.at(-1), 1);
    }
  });

  test('the message of a CSS or comma-decimal text says what to do', () => {
    const message = (text: string) => {
      const parsed = parseCurve(text);
      return parsed.ok ? '' : parsed.error.message;
    };
    assert.match(message('elastic(7,0.1)'), /quantas vezes passa do ponto/);
    assert.match(message('cubic-bezier(0.16, 1, 0.3, 1)'), /bezier\(0\.16,1,0\.3,1\)/);
    assert.match(message('bezier(0,16,1,0,3,1)'), /casa decimal é com ponto/);
  });
});

describe('tracks', () => {
  test('numbers that JSON does not write are refused', () => {
    for (const value of [Number.NaN, Infinity, -Infinity]) {
      const points = [{ frame: value, value }];
      assert.deepEqual(issueKeys(resolveTrack({ value }, timing(30)).issues), ['number.not_finite /value']);
      assert.deepEqual(issueKeys(resolveTrack({ points }, timing(30)).issues), ['number.not_finite /points/0/frame', 'number.not_finite /points/0/value']);
    }
    assert.throws(() => trackAt({ kind: 'fixed', value: 1 }, Number.NaN), RangeError);
    assert.throws(() => resolveTrack({ value: 1 }, timing(0)), RangeError);
  });

  test('a point by word needs narration, and a collision names the words', () => {
    const silent = resolveTrack({ points: [{ word: 3, value: 0 }] }, { durationFrames: 30 });
    assert.match(silent.issues[0].message, /narração/);
    const collision = resolveTrack({ points: [{ word: 3, value: 0 }, { word: 4, value: 1 }] }, timing(30, { 3: 12, 4: 12 }));
    assert.match(collision.issues[0].message, /palavra 4 e a palavra 3 .*mesmo quadro/i);
  });

  test('the frame of a point gives its value exactly, for any pair of values', () => {
    // As u = 1 of the segment before, a + (b - a) would miss about 1 in 6 of these.
    for (let i = 0; i <= 100; i += 3) {
      for (let j = 0; j <= 100; j++) {
        const points = [{ frame: 0, value: i / 100 }, { frame: 5, value: j / 100 }, { frame: 9, value: i / 100 }];
        same(trackAt(trackOf({ points }, timing(10)), 5), j / 100, `${i} ${j}`);
      }
    }
  });

  test('a refused range tells the number reached', () => {
    const track = trackOf({ points: [{ frame: 0, value: 0, curve: 'bezier(.34,1.56,.64,1)' }, { frame: 12, value: 1 }] }, timing(13));
    assert.match(trackRangeIssues(track, 0, 1)[0].message, /1\.0978 perto do quadro 6\.9, fora de 0 a 1/);
  });
});
