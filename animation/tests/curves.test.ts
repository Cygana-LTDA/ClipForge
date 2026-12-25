// Motion curves and animated values (src/time/curve.ts, track.ts): the shared fixture, by equality; the numbers of the
// approved plan; and what a fixture cannot say (numbers JSON does not write, messages, the engine's own easing).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fitCurve, parseCurve, type MotionCurve } from '../src/time/curve.ts';
import { Easing } from '../src/time/easing.ts';
import { resolveTrack, roundHalfUp, sameWobbles, trackAt, trackFrames, trackExtent, trackRangeIssues, trackTurns, trackWarnings, type PlacedWobble, type Track, type TrackTiming } from '../src/time/track.ts';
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
    for (const { name, track, durationFrames, words, at, values, min, max, turns, prop } of fixture.tracks) {
      const read = trackOf(track, { ...timing(durationFrames, words), prop });
      at.forEach((frame: number, i: number) => same(trackAt(read, frame), values[i], `${name}, quadro ${frame}`));
      assert.deepEqual(trackExtent(read), { min, max }, name);
      assert.deepEqual(trackTurns(read), turns, name);
    }
  });

  test('links to a clock: values, extremes and the frames to look at', () => {
    for (const { name, track, durationFrames, clocks, at, values, min, max, frames } of fixture.links) {
      const read = trackOf(track, { durationFrames, link: { clock: (clock) => clocks[clock] } });
      at.forEach((frame: number, i: number) => same(trackAt(read, frame), values[i], `${name}, quadro ${frame}`));
      assert.deepEqual(trackExtent(read), { min, max }, name);
      assert.deepEqual(trackFrames(read, durationFrames), frames, name);
      assert.deepEqual(trackWarnings(read), [], name);
    }
  });

  test('a validator checks the shape and the range of a link, and what it follows is refused where nothing can be followed', () => {
    for (const { name, track, issues } of fixture.invalidLinks) {
      const result = resolveTrack(track, { durationFrames: 60, link: {} });
      assert.deepEqual(issueKeys(result.issues), issueKeys(issues), name);
      assert.equal(result.track === null, issues.length > 0, name);
      assert.ok(resolveTrack(track, { durationFrames: 60 }).issues.some(({ code, path }) => code === 'track.reserved' && path === '/link'), name);
    }
    for (const { name, track, min, max, paths } of fixture.linkRanges) {
      assert.deepEqual(trackRangeIssues(trackOf(track, { durationFrames: 60, link: {} }), min, max).map(({ path }) => path), paths, name);
    }
  });

  test('a link to another layer reads it at its own frame, late when asked, and holds the ends', () => {
    const track = { link: 'other.value', of: 'a', prop: 'x', from: [10, 20], to: [1, 0], offsetFrames: 5 };
    const read = trackOf(track, { durationFrames: 60, link: { other: () => ({ at: (frame) => frame, way: () => 1 }) } });
    assert.deepEqual([0, 15, 20, 25, 59].map((frame) => trackAt(read, frame)), [1, 1, 0.5, 0, 0]);
    assert.deepEqual(trackFrames(read, 60), []);
    assert.throws(() => trackAt(trackOf(track, { durationFrames: 60, link: {} }), 0), RangeError);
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

describe('repetition and wobble', () => {
  const wobble = { amount: 1, hz: 3, smooth: 1, seed: 7 };
  const values = (track: Track, frames: number[]) => frames.map((frame) => trackAt(track, frame));

  test('numbers of the approved plan (section 5): the draw and its first swings, a fade away from the start', () => {
    // The plan has no stop at the ends; a loop as long as the 20 minutes has none either, and the same first points.
    const free = (seed: number, prop: string, smooth: number) => trackOf({ value: 0, wobble: { ...wobble, smooth, seed, loopFrames: 36000 } }, { ...timing(36000), prop });
    assert.deepEqual([free(7, 'x', 1), free(7, 'y', 1), free(7, 'rotation', 1), free(8, 'x', 1)].map((track) => trackAt(track, 0)),
      [0.5694076594765728, -0.29302798407981673, 0.011073470940699529, 0.5874957730990479]);
    assert.deepEqual(values(free(7, 'x', 0), [0, 1]), [0.6318983459396919, 0.7009456809867681]);
    const faded = trackOf({ value: 0, wobble }, timing(40000));
    assert.deepEqual(values(faded, [17, 300, 35999]), [-0.41496900916365353, 0.4224084582732463, 0.04889566110290544]);
  });

  test('a frame does not depend on the frames asked before it', () => {
    const track = trackOf({ points: [{ frame: 0, value: 0, curve: 'ease-in-out' }, { frame: 20, value: 9 }], repeat: { mode: 'ping-pong', finish: 'brake' }, wobble }, timing(300));
    const frames = Array.from({ length: 300 }, (_, frame) => frame);
    const inOrder = values(track, frames);
    const jumping = frames.map((frame) => (frame * 97) % 300);
    values(track, jumping).forEach((value, i) => same(value, inOrder[jumping[i]], `quadro ${jumping[i]}`));
  });

  test('a wobble never passes its amount, starts and ends at rest and uses most of its room', () => {
    for (const seed of [0, 1, 7, 2147483647]) {
      for (const smooth of [0, 0.5, 1]) {
        const drawn = values(trackOf({ value: 0, wobble: { amount: 6, hz: 1, smooth, seed } }, timing(900)), Array.from({ length: 900 }, (_, frame) => frame));
        const most = Math.max(...drawn.map(Math.abs));
        assert.ok(most <= 6 && most > 2.5, `semente ${seed}, ${smooth}: ${most}`);
        assert.deepEqual([drawn[0], drawn[899]], [0, 0]);
        assert.ok(Math.abs(drawn[1]) < 0.5);
      }
    }
  });

  test('a loop of the wobble has the same frames every time around', () => {
    const track = trackOf({ value: 0, wobble: { ...wobble, loopFrames: 45 } }, timing(180));
    for (let frame = 0; frame < 45; frame++) for (const lap of [1, 2, 3]) same(trackAt(track, frame + 45 * lap), trackAt(track, frame), `quadro ${frame}`);
  });

  test('brake: never faster than the steady part, slower at every frame, and stops on the end of a pass', () => {
    const track = trackOf({ points: [{ frame: 0, value: 0 }, { frame: 10, value: 10 }], repeat: { mode: 'add', finish: 'brake' } }, timing(100));
    const steps = Array.from({ length: 99 }, (_, frame) => trackAt(track, frame + 1) - trackAt(track, frame));
    steps.slice(1).forEach((step, i) => assert.ok(step <= steps[i] + 1e-9 && step >= 0, `quadro ${i + 1}`));
    assert.ok(steps[98] < 0.05);
    assert.equal(trackAt(track, 99) % 10, 0);
  });

  test('the frames a check has to look at are the lowest and the highest', () => {
    const track = trackOf({ value: 0, wobble }, timing(200));
    const [low, high] = trackFrames(track, 200);
    const drawn = values(track, Array.from({ length: 200 }, (_, frame) => frame));
    assert.deepEqual([drawn[low], drawn[high]], [Math.min(...drawn), Math.max(...drawn)]);
    const once = trackOf({ points: [{ frame: 0, value: 0 }, { frame: 30, value: 9 }] }, timing(200));
    assert.deepEqual(trackFrames(once, 200), [0, 30]);
  });

  test('two layers that wobble alike at the same time are told apart by the seed', () => {
    const place = (path: string, seed: number, start: number, end: number, prop = 'x', owner = path): PlacedWobble =>
      ({ path, owner, prop, start, end, wobble: trackOf({ value: 0, wobble: { ...wobble, seed } }, timing(90)).wobble! });
    const paths = (list: PlacedWobble[]) => sameWobbles(list).map((issue) => issue.path);
    assert.deepEqual(paths([place('/a', 7, 0, 60), place('/b', 7, 59, 90)]), ['/b/wobble/seed']);
    assert.deepEqual(paths([place('/a', 7, 0, 60), place('/b', 7, 60, 90)]), []);
    assert.deepEqual(paths([place('/a', 7, 0, 60), place('/b', 8, 0, 60)]), []);
    assert.deepEqual(paths([place('/a/x', 7, 0, 60, 'x', '/a'), place('/a/y', 7, 0, 60, 'y', '/a'), place('/b/y', 7, 0, 60, 'y', '/b')]), ['/b/y/wobble/seed']);
  });
});
