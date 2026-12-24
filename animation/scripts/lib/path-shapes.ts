// Ready lines, as nodes, and the fit of any line in a box of the screen. A shape is a starting point: what goes into the
// document is its nodes, which may be changed one by one.
import { resolvePath } from '../../src/time/path.ts';
import { ExampleError } from './example-error.ts';
import { round, type PathNode, type PathNodes } from './svg-path.ts';

/** Handle of a quarter of a circle of radius 1. */
const QUARTER = 0.5522847498;
/** Handle of half a period of a sine, in half periods. */
const SINE = 0.3642;

export interface PathShape {
  about: string;
  /** Takes how many times the figure repeats: from, to and the usual. */
  times?: readonly [number, number, number];
  make(times: number): PathNodes;
}

/** A node per quarter of a turn, clockwise from the top, each one farther. The handles are written, so the fit in a box is exact. */
const spiral = (turns: number): PathNode[] =>
  Array.from({ length: turns * 4 + 1 }, (_, i) => {
    const r = i + 0.5;
    const [sin, cos] = [[0, 1], [1, 0], [0, -1], [-1, 0]][i % 4];
    const pull = QUARTER * r;
    return { x: sin * r, y: -cos * r, ...(i > 0 && { in: [-cos * pull, -sin * pull] as [number, number] }), ...(i < turns * 4 && { out: [cos * pull, sin * pull] as [number, number] }) };
  });

export const PATH_SHAPES: Record<string, PathShape> = {
  circle: {
    about: 'volta fechada, do alto e no sentido do relógio',
    make: () => ({ closed: true, nodes: [
      { x: 0, y: -1, in: [-QUARTER, 0], out: [QUARTER, 0] }, { x: 1, y: 0, in: [0, -QUARTER], out: [0, QUARTER] },
      { x: 0, y: 1, in: [QUARTER, 0], out: [-QUARTER, 0] }, { x: -1, y: 0, in: [0, QUARTER], out: [0, -QUARTER] },
    ] }),
  },
  arc: {
    about: 'meia volta por cima, da esquerda para a direita',
    make: () => ({ nodes: [{ x: -1, y: 0, out: [0, -QUARTER] }, { x: 0, y: -1, in: [-QUARTER, 0], out: [QUARTER, 0] }, { x: 1, y: 0, in: [0, -QUARTER] }] }),
  },
  wave: {
    about: 'onda, da esquerda para a direita',
    times: [1, 12, 2],
    make: (times) => ({ nodes: Array.from({ length: times * 2 + 1 }, (_, i) => ({ x: i, y: i % 2 === 0 ? 1 : -1, ...(i > 0 && { in: [-SINE, 0] as [number, number] }), ...(i < times * 2 && { out: [SINE, 0] as [number, number] }) })) }),
  },
  eight: {
    about: 'oito deitado, fechado, a partir do meio',
    make: () => ({ closed: true, nodes: [
      { x: 0, y: 0, in: [-0.4, 0.55], out: [0.4, -0.55] }, { x: 1, y: 0, in: [0, -0.45], out: [0, 0.45] },
      { x: 0, y: 0, in: [0.4, 0.55], out: [-0.4, -0.55] }, { x: -1, y: 0, in: [0, -0.45], out: [0, 0.45] },
    ] }),
  },
  zigzag: {
    about: 'pontas para cima e para baixo, da esquerda para a direita',
    times: [1, 15, 3],
    make: (times) => ({ nodes: Array.from({ length: times * 2 + 1 }, (_, i) => ({ x: i, y: i % 2 === 0 ? 1 : -1, corner: true as const })) }),
  },
  spiral: {
    about: 'caracol, do meio para fora',
    times: [1, 7, 2],
    make: (times) => ({ nodes: spiral(times) }),
  },
};

export function shapeNodes(name: string, times?: number): PathNodes {
  const shape = Object.hasOwn(PATH_SHAPES, name) ? PATH_SHAPES[name] : undefined;
  if (!shape) throw new ExampleError(`não há a forma «${name}». Há: ${Object.keys(PATH_SHAPES).join(', ')}.`);
  if (times !== undefined && !shape.times) throw new ExampleError(`a forma ${name} não repete: tire --times.`);
  const [least, most, usual] = shape.times ?? [1, 1, 1];
  const count = times ?? usual;
  if (!Number.isInteger(count) || count < least || count > most) throw new ExampleError(`--times de ${name} vai de ${least} a ${most}.`);
  return shape.make(count);
}

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** The line inside a box, by what it draws and not by its nodes. `stretch` fills the box; without it the proportion stays and the line is in the middle. */
export function fitNodes(path: PathNodes, box: Box, stretch: boolean): PathNodes {
  const { path: line, issues } = resolvePath(path);
  if (!line) throw new ExampleError(issues.map(({ message }) => message).join(' '));
  let [left, top, right, bottom] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const { x, y } of line.points) [left, top, right, bottom] = [Math.min(left, x), Math.min(top, y), Math.max(right, x), Math.max(bottom, y)];
  // A line with no width, or no height, is not stretched that way.
  const scales = [box.width / (right - left), box.height / (bottom - top)].map((scale) => (Number.isFinite(scale) ? scale : null));
  const both = Math.min(...scales.filter((scale) => scale !== null));
  const [sx, sy] = stretch ? scales.map((scale) => scale ?? 1) : [both, both];
  const [dx, dy] = [box.x + (box.width - (right - left) * sx) / 2 - left * sx, box.y + (box.height - (bottom - top) * sy) / 2 - top * sy];
  const pull = ([x, y]: [number, number]): [number, number] => [round(x * sx), round(y * sy)];
  return { ...path, nodes: path.nodes.map((node) => ({ x: round(node.x * sx + dx), y: round(node.y * sy + dy), ...(node.in && { in: pull(node.in) }), ...(node.out && { out: pull(node.out) }), ...(node.corner && { corner: true as const }) })) };
}

/** `{ "nodes": … }` to paste in a document, a node per line. */
export const nodesText = ({ closed, nodes }: PathNodes) => `{ ${closed ? '"closed": true, ' : ''}"nodes": [\n${nodes.map((node) => `  ${JSON.stringify(node)}`).join(',\n')}\n] }`;
