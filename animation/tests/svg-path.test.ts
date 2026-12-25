// An SVG as input of a path (scripts/lib/svg-path.ts): what the grammar takes, what is refused whole and that hostile text
// neither passes nor takes long; and the ready shapes.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { ExampleError } from '../scripts/lib/example-error.ts';
import { fitNodes, nodesText, PATH_SHAPES, shapeNodes } from '../scripts/lib/path-shapes.ts';
import { dOfSvg, MAX_COMMANDS, MAX_D_LENGTH, nodesFromD } from '../scripts/lib/svg-path.ts';
import { pathAt, resolvePath, type MotionPath } from '../src/time/path.ts';

const lineOf = (d: string): MotionPath => {
  const { path, issues } = resolvePath(nodesFromD(d));
  assert.deepEqual(issues, [], d);
  return path!;
};
const places = (d: string) => nodesFromD(d).nodes.map(({ x, y }) => [x, y]);
const refused = (run: () => unknown, says: RegExp = /recusado/) => assert.throws(run, (error: Error) => error instanceof ExampleError && says.test(error.message));

describe('the d of an SVG', () => {
  test('numbers glued to each other, as editors write them', () => {
    assert.deepEqual(places('M100-200L1.5.5'), [[100, -200], [1.5, 0.5]]);
    assert.deepEqual(places('M1e2 2E-1l+5-.5'), [[100, 0.2], [105, -0.3]]);
    assert.deepEqual(places('\n M 0 , 0 \t L 5 , 5 '), [[0, 0], [5, 5]]);
  });

  test('every command, absolute and relative; pairs after M are lines and lines are corners', () => {
    assert.deepEqual(nodesFromD('M0 0 10 0 10 10'), { nodes: [{ x: 0, y: 0, corner: true }, { x: 10, y: 0, corner: true }, { x: 10, y: 10, corner: true }] });
    assert.deepEqual(places('m10 10 10 0H50h5V0v5l-5-5'), [[10, 10], [20, 10], [50, 10], [55, 10], [55, 0], [55, 5], [50, 0]]);
    assert.deepEqual(nodesFromD('M0 0C10 0 20 10 20 20s10 20 20 20'), { nodes: [
      { x: 0, y: 0, out: [10, 0] }, { x: 20, y: 20, in: [0, -10], out: [0, 10] }, { x: 40, y: 40, in: [-10, 0] },
    ] });
    // S after a line has nothing to mirror.
    assert.deepEqual(nodesFromD('M0 0L10 0S20 10 20 20').nodes[1].out, [0, 0]);
  });

  test('a quadratic is the same curve as a cubic', () => {
    const path = lineOf('M0 0Q300 600 600 0T1200 0');
    for (const { x, y } of path.points.filter((point) => point.x <= 600)) {
      const t = x / 600;
      assert.ok(Math.abs(y - 1200 * t * (1 - t)) < 0.01, `${x}, ${y}`);
    }
    assert.ok(Math.abs(Math.min(...path.points.map(({ y }) => y)) + 300) < 0.05);
  });

  test('an arc is the circle, with the flags glued, by each of the four ways', () => {
    const glued = nodesFromD('M0 0a50 50 0 01100 0');
    assert.deepEqual(glued, nodesFromD('M0 0a50 50 0 0 1 100 0'));
    for (const [flags, side] of [['0 1', -1], ['0 0', 1], ['1 1', -1], ['1 0', 1]] as const) {
      const large = flags[0] === '1';
      const path = lineOf(`M0 0A60 60 0 ${flags} 100 0`);
      const cy = (large ? 1 : -1) * side * Math.sqrt(60 * 60 - 50 * 50);
      for (const { x, y } of path.points) assert.ok(Math.abs(Math.hypot(x - 50, y - cy) - 60) < 0.03, `${flags}: ${x}, ${y}`);
      assert.ok(Math.sign(pathAt(path, path.total / 2).y) === side, flags);
    }
    // Turned ellipse: both ends are where the text says.
    assert.deepEqual(places('M10 10A80 40 30 1 0 90 50').at(-1), [90, 50]);
  });

  test('an arc of no radius is a line, of no distance is nothing, and a small one grows', () => {
    assert.deepEqual(places('M0 0A0 50 0 0 1 10 0'), [[0, 0], [10, 0]]);
    assert.deepEqual(places('M0 0A5 5 0 0 1 0 0L10 0'), [[0, 0], [10, 0]]);
    const grown = lineOf('M0 0A1 1 0 0 1 100 0');
    for (const { x, y } of grown.points) assert.ok(Math.abs(Math.hypot(x - 50, y) - 50) < 0.03);
  });

  test('Z closes, with a line when there is a gap and without a repeated node when there is none', () => {
    const triangle = { closed: true, nodes: [{ x: 0, y: 0, corner: true }, { x: 10, y: 0, corner: true }, { x: 10, y: 10, corner: true }] };
    assert.deepEqual(nodesFromD('M0 0H10V10Z'), triangle);
    assert.deepEqual(nodesFromD('M0 0H10V10L0 0z'), triangle);
    // A circle of two arcs, and a loop of one curve, still have the nodes the contract asks for.
    assert.equal(nodesFromD('M0 50A50 50 0 1 1 100 50A50 50 0 1 1 0 50Z').nodes.length, 4);
    assert.ok(lineOf('M0 0C100 0 0 100 0 0Z').closed);
  });

  test('anything wrong refuses the whole line, with the place', () => {
    for (const d of ['', '  ', 'L10 10', 'M', 'M10', 'M10 10', 'M0 0L10', 'M0 0L10 10 5', 'M0 0X10 10', 'M0,,0L5 5', 'M0 0L,5 5', 'M0 0L5 5,', 'M0 0L1e 5', 'M0 0L- 5', 'M0 0L. 5',
      'M0 0A5 5 0 2 1 9 9', 'M0 0L5 5Z L9 9', 'M0 0L5 5M9 9L1 1', 'M0 0L5 5 5Z', 'M0 0L100001 0', 'M0 0L1e999 0', 'M0 0LNaN 5', 'M0 0LInfinity 5', 'M0 0L٣ ٤', 'M0 0L0x10 5', 'M0 0L5 5Z5', 'M0 0L0 0', 'M0 0Z',
      'M0 0L&#49; 5', 'M0 0L5 5;alert(1)', 'M0 0L5 5"/><script>', 'M0 0L5\u00a05']) refused(() => nodesFromD(d));
    refused(() => nodesFromD('M0 0L10 10 5'), /posição 13/);
  });

  test('the limits: size of the text, commands and nodes after the conversion', () => {
    refused(() => nodesFromD(`M0 0${' '.repeat(MAX_D_LENGTH)}L5 5`), /caracteres/);
    refused(() => nodesFromD(`M0 0${'h1h-1'.repeat(MAX_COMMANDS)}`), /comandos/);
    refused(() => nodesFromD(`M0 0${'h9v9'.repeat(16)}`), /33 nós/);
    assert.equal(nodesFromD(`M0 0${'h9v9'.repeat(15)}h9`).nodes.length, 32);
    // Three arcs of a whole turn, almost: few commands, many nodes.
    refused(() => nodesFromD(`M0 0${'a50 50 0 1 1 1 0'.repeat(9)}`), /nós/);
  });

  test('64 KB of hostile text is refused at once', () => {
    const fill = (piece: string) => piece.repeat(Math.floor((MAX_D_LENGTH - 4) / piece.length));
    const texts = ['1', '.', '-', ' ', ',', 'e', '1e', '1.', ' ,', 'M', 'Z', 'a', '0 ', '1 1', 'c1 1 1 1 1 1', '\u0000'].flatMap((piece) => [`M0 0${fill(piece)}`, fill(piece)]);
    const start = performance.now();
    for (const text of texts) refused(() => nodesFromD(text));
    const took = performance.now() - start;
    assert.ok(took < 700, `${took.toFixed(0)} ms`);
  });
});

describe('the file of an SVG', () => {
  const svg = (inside: string, attributes = '') => `<?xml version="1.0"?><!-- <path d="M9 9"/> --><svg xmlns="http://www.w3.org/2000/svg" ${attributes}>${inside}</svg>`;

  test('only the d comes out; colour, style and script are not read', () => {
    assert.equal(dOfSvg(svg('<style>path{fill:red}</style><script>x("&lt;")</script><g class="a"><path id="p" style="fill:#f00" d=\'M0 0L5 5\' onclick="y()"/></g>')), 'M0 0L5 5');
    assert.equal(dOfSvg(svg('<svg:path xmlns:svg="s" d="M0 0L1 1"></svg:path>')), 'M0 0L1 1');
  });

  test('with more than one, asks which: by id or by place', () => {
    const two = svg('<path id="a" d="M0 0L1 1"/><path d="M0 0L2 2"/>');
    refused(() => dOfSvg(two), /2 caminhos.*1 \(a\), 2/);
    assert.deepEqual([dOfSvg(two, 'a'), dOfSvg(two, '2')], ['M0 0L1 1', 'M0 0L2 2']);
    refused(() => dOfSvg(two, '3'), /não há <path> «3»/);
  });

  test('a transform, of the path or around it, is refused with what to do', () => {
    for (const inside of ['<path transform="scale(2)" d="M0 0L5 5"/>', '<g transform="rotate(5)"><g><path d="M0 0L5 5"/></g></g>', '<g style="transform: scale(2)"><path d="M0 0L5 5"/></g>']) refused(() => dOfSvg(svg(inside)), /aplique a transformação/);
    assert.equal(dOfSvg(svg('<g transform="scale(2)"/><g transform="scale(2)"><rect/></g><path d="M0 0L5 5"/>')), 'M0 0L5 5');
  });

  test('entities, broken marks and files without a path are refused', () => {
    const bomb = '<!DOCTYPE svg [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><svg><path d="&b;"/></svg>';
    refused(() => dOfSvg(bomb), /DOCTYPE/);
    refused(() => dOfSvg(svg('<!entity x>')), /DOCTYPE/);
    refused(() => dOfSvg(svg('<circle r="5"/>')), /converta a forma em caminho/);
    for (const text of ['', '<', '<svg', '<svg><path d="M0 0', '<svg><path d=M0></svg>', '<svg></g></svg>', '<!--', '<svg><path d></svg>']) refused(() => dOfSvg(text));
  });

  test('a big hostile file is refused at once', () => {
    const start = performance.now();
    for (const piece of ['<', '<a', '<a b="', '<a b=""', '<!--', '<a>', ' ', '</', '<g transform="x">', '<path d="M0 0"']) refused(() => dOfSvg(piece.repeat(Math.floor(1_000_000 / piece.length))));
    refused(() => dOfSvg(' '.repeat(1024 * 1024 + 1)), /1 MB/);
    const took = performance.now() - start;
    assert.ok(took < 900, `${took.toFixed(0)} ms`);
  });
});

describe('ready shapes', () => {
  const box = { x: 100, y: 500, width: 800, height: 400 };

  test('each one is a valid line that fills the box, with any number of times', () => {
    for (const [name, { times }] of Object.entries(PATH_SHAPES)) {
      for (const count of times ? [times[0], times[1], undefined] : [undefined]) {
        const { path, issues } = resolvePath(JSON.parse(nodesText(fitNodes(shapeNodes(name, count), box, true))));
        assert.deepEqual(issues, [], name);
        const [xs, ys] = [path!.points.map(({ x }) => x), path!.points.map(({ y }) => y)];
        for (const [value, edge] of [[Math.min(...xs), 100], [Math.max(...xs), 900], [Math.min(...ys), 500], [Math.max(...ys), 900]]) assert.ok(Math.abs(value - edge) < 0.6, `${name}: ${value} ≠ ${edge}`);
      }
    }
    refused(() => shapeNodes('constructor'), /não há a forma/);
    refused(() => shapeNodes('circle', 2), /não repete/);
    refused(() => shapeNodes('wave', 13), /de 1 a 12/);
  });

  test('a drawing keeps its proportion in the box, in the middle, and a straight line is only moved', () => {
    const square = fitNodes(nodesFromD('M0 0H10V10H0Z'), box, false);
    assert.deepEqual(square.nodes.map(({ x, y }) => [x, y]), [[300, 500], [700, 500], [700, 900], [300, 900]]);
    assert.deepEqual(fitNodes(nodesFromD('M5 5H15'), box, false).nodes.map(({ x, y }) => [x, y]), [[100, 700], [900, 700]]);
  });
});
