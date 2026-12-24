// Path (src/time/path.ts): the shared fixture, by equality; what the approved plan promises about walking it; and the
// direction, which has a tolerance because only the drawing needs it.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { distance, MAX_PATH_NODES, nodeShare, pathAt, pathHeading, pathThrough, pathUpTo, resolvePath, type MotionPath } from '../src/time/path.ts';
import { resolveTrack, trackAt } from '../src/time/track.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

const fixture = JSON.parse(readFileSync(join(fixturesRoot, 'paths', 'paths.json'), 'utf8'));
const issueKeys = (issues: readonly { code: string; path: string }[]) => issues.map(({ code, path }) => `${code} ${path}`).sort();

function pathOf(input: unknown): MotionPath {
  const { path, issues } = resolvePath(input);
  assert.ok(path, JSON.stringify(issues));
  return path;
}
const named = (name: string) => pathOf(fixture.paths.find((item: { name: string }) => item.name === name).path);
const degrees = ({ x, y }: { x: number; y: number }) => (Math.atan2(y, x) * 180) / Math.PI;
const turned = (a: number, b: number) => Math.abs(((((b - a + 180) % 360) + 360) % 360) - 180);

describe('shared fixture', () => {
  test('lengths and places, to the last bit', () => {
    for (const { name, path, total, nodes, shares, places } of fixture.paths) {
      const read = pathOf(path);
      assert.equal(read.total, total, name);
      assert.deepEqual(read.nodes.map((node) => node.length), nodes, name);
      shares.forEach((share: number, i: number) => {
        const { x, y } = pathAt(read, share * read.total);
        assert.ok(x === places[i][0] && y === places[i][1], `${name} em ${share}: ${x}, ${y} ≠ ${places[i]}`);
      });
    }
  });

  test('every mistake is refused, with its reason and its place', () => {
    for (const { name, path, issues } of fixture.invalid) {
      const read = resolvePath(path);
      assert.equal(read.path, null, name);
      assert.deepEqual(issueKeys(read.issues), issues, name);
      for (const { message } of read.issues) assert.ok(message.length > 20, name);
    }
  });

  test('a point of the progress may name a node', () => {
    const nodeAt = (input: unknown) => {
      if (input === null) return undefined;
      const { path } = resolvePath(input);
      return path && ((id: string) => nodeShare(path, id));
    };
    for (const { name, path, track, frames, values } of fixture.progress) {
      const read = resolveTrack(track, { durationFrames: 60, nodeAt: nodeAt(path) });
      assert.ok(read.track, name);
      frames.forEach((frame: number, i: number) => assert.equal(trackAt(read.track!, frame), values[i], `${name} no quadro ${frame}`));
    }
    for (const { name, path, track, issues } of fixture.invalidProgress) {
      const read = resolveTrack(track, { durationFrames: 60, nodeAt: nodeAt(path) });
      assert.equal(read.track, null, name);
      assert.deepEqual(issueKeys(read.issues), issues, name);
    }
  });
});

test('numbers JSON cannot write', () => {
  const nodes = [{ x: Infinity, y: 0 }, { x: NaN, y: 0 }];
  assert.deepEqual(issueKeys(resolvePath({ nodes }).issues), ['number.not_finite /nodes/0/x', 'number.not_finite /nodes/1/x']);
});

test('equal steps of progress are equal steps on the screen, whatever the handles', () => {
  for (const { name, path } of fixture.paths) {
    // Where the path itself folds back within a step, the two ends of the step are closer than the way between them.
    if (['ponta', 'laço', 'canto', 'vai e volta na mesma linha', '32 nós'].includes(name)) continue;
    const read = pathOf(path);
    const steps = Array.from({ length: 400 }, (_, i) => distance(pathAt(read, (i / 400) * read.total), pathAt(read, ((i + 1) / 400) * read.total)));
    const wanted = read.total / 400;
    for (const step of steps) assert.ok(Math.abs(step / wanted - 1) < 0.01, `${name}: passo ${step}, esperado ${wanted}`);
  }
});

test('a quarter of a circle measures what a quarter of a circle measures', () => {
  assert.ok(Math.abs(named('quarto de círculo').total / ((Math.PI * 500) / 2) - 1) < 0.001);
});

test('nodes at very uneven distances make no loop', () => {
  const { points } = named('pontos muito desiguais');
  const crosses = (a: number, b: number) => {
    const side = (p: number, q: number, r: number) => (points[q].x - points[p].x) * (points[r].y - points[p].y) - (points[q].y - points[p].y) * (points[r].x - points[p].x);
    return side(a, a + 1, b) * side(a, a + 1, b + 1) < 0 && side(b, b + 1, a) * side(b, b + 1, a + 1) < 0;
  };
  for (let a = 0; a + 1 < points.length; a += 1) for (let b = a + 2; b + 1 < points.length; b += 1) assert.ok(!crosses(a, b), `os pedaços ${a} e ${b} se cruzam`);
});

test('the line ends exactly where the walker is', () => {
  for (const { name, path } of fixture.paths) {
    const read = pathOf(path);
    for (const share of [0.013, 0.3, 0.5, 0.999]) {
      const line = pathUpTo(read, share * read.total);
      assert.deepEqual(line.at(-1), pathAt(read, share * read.total), name);
      assert.deepEqual(line[0], read.points[0], name);
    }
    assert.deepEqual(pathUpTo(read, 0), []);
    assert.equal(pathUpTo(read, read.total * 1.2).length, read.points.length);
  }
});

test('the direction turns little by little in a corner, and with no window it would jump', () => {
  const corner = named('canto');
  const widest = (reach: number) => {
    let most = 0;
    for (let s = 1; s <= corner.total; s++) most = Math.max(most, turned(degrees(pathHeading(corner, s - 1, reach)), degrees(pathHeading(corner, s, reach))));
    return most;
  };
  assert.ok(widest(30) < 2.5, `${widest(30)} graus por pixel`);
  assert.ok(widest(0.01) > 40);
  assert.ok(Math.abs(degrees(pathHeading(corner, 600, 30)) - 45) < 0.01);
});

test('the direction beyond the ends is the one of the end, and a fold keeps the way it was going', () => {
  const line = named('reta');
  for (const s of [-500, 0, 440, line.total, line.total + 500]) assert.ok(Math.abs(degrees(pathHeading(line, s, 30))) < 1e-6);
  const fold = named('vai e volta na mesma linha');
  const heading = pathHeading(fold, 600, 30);
  assert.ok(heading.x > 0 && heading.y === 0, JSON.stringify(heading));
});

test('a path over points of somebody else: repeated ones leave, the nodes keep their place', () => {
  const drawn = [{ x: 0, y: 0 }, { x: 0, y: 0 }, { x: 30, y: 40 }, { x: 30, y: 40 }, { x: 30, y: 140 }];
  const path = pathThrough(drawn, [0, 2, 4])!;
  assert.equal(path.total, 150);
  assert.deepEqual(path.nodes.map((node) => node.length), [0, 50, 150]);
  assert.deepEqual(pathAt(path, 100), { x: 30, y: 90 });
  assert.equal(pathThrough([{ x: 1, y: 1 }, { x: 1, y: 1 }], [0, 1]), null);
});

test('the longest path is read once and asked many times', () => {
  const long = named('32 nós');
  assert.equal(long.points.length, (MAX_PATH_NODES - 1) * 128 + 1);
  const started = performance.now();
  for (let frame = 0; frame < 36_000; frame++) pathAt(long, (frame / 35_999) * long.total);
  assert.ok(performance.now() - started < 500);
});
