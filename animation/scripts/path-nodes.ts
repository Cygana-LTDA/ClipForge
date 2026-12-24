// The nodes of a line, to paste in the `path` of a document: a ready shape, or the drawing of an SVG.
//
//   npm run path:nodes -- --shape <circle|arc|wave|eight|zigzag|spiral> --box <x,y,largura,altura> [--times <n>]
//   npm run path:nodes -- --svg <desenho.svg> [--path <id|número>] [--box <x,y,largura,altura>] [--stretch]
//   npm run path:nodes -- --d "<texto do d>" [--box <x,y,largura,altura>] [--stretch]
//
// A shape fills the box; an SVG keeps its proportion inside it, unless --stretch. Of an SVG only the text of `d` is read,
// and nothing of the file is kept. It writes the JSON on the screen and touches no file.
import { readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { resolvePath } from '../src/time/path.ts';
import { ExampleError, runTool } from './lib/example-error.ts';
import { fitNodes, nodesText, PATH_SHAPES, shapeNodes, type Box } from './lib/path-shapes.ts';
import { dOfSvg, nodesFromD } from './lib/svg-path.ts';

const SHAPES = Object.entries(PATH_SHAPES).map(([name, { about, times }]) => `  ${name.padEnd(8)}${about}${times ? ` (--times de ${times[0]} a ${times[1]}; sem ele, ${times[2]})` : ''}`).join('\n');
const USAGE = `uso: npm run path:nodes -- (--shape <forma> | --svg <arquivo> [--path <id|número>] | --d "<texto>") [--box <x,y,largura,altura>] [--times <n>] [--stretch]\nformas:\n${SHAPES}`;
const MAX_FILE = 1024 * 1024;

function boxOf(text: string): Box {
  const values = text.split(',').map((part) => (part.trim() === '' ? NaN : Number(part)));
  const [x, y, width, height] = values;
  if (values.length !== 4 || !values.every(Number.isFinite) || width <= 0 || height <= 0) throw new ExampleError('--box são quatro números: x,y,largura,altura, em pixels da tela.');
  return { x, y, width, height };
}

function svgText(file: string): string {
  const path = resolve(file);
  const size = statSync(path, { throwIfNoEntry: false })?.size;
  if (size === undefined) throw new ExampleError(`arquivo não encontrado: ${path}`);
  if (size > MAX_FILE) throw new ExampleError(`o SVG tem ${size} bytes; o aceito é até ${MAX_FILE}.`);
  return readFileSync(path, 'utf8');
}

runTool(async () => {
  const { values } = parseArgs({
    options: {
      shape: { type: 'string' }, svg: { type: 'string' }, d: { type: 'string' }, path: { type: 'string' }, box: { type: 'string' },
      times: { type: 'string' }, stretch: { type: 'boolean', default: false }, help: { type: 'boolean' },
    },
  });
  if (values.help) {
    console.log(USAGE);
    return 0;
  }
  const { shape, svg, d } = values;
  if ([shape, svg, d].filter((source) => source !== undefined).length !== 1) throw new ExampleError(USAGE);
  if (shape !== undefined && !values.box) throw new ExampleError('uma forma pronta precisa de --box <x,y,largura,altura>.');
  if (values.times !== undefined && shape === undefined) throw new ExampleError('--times só vale com --shape.');
  if (values.path !== undefined && svg === undefined) throw new ExampleError('--path só vale com --svg.');
  const drawn = shape !== undefined ? shapeNodes(shape, values.times === undefined ? undefined : Number(values.times)) : nodesFromD(d ?? dOfSvg(svgText(svg!), values.path));
  const nodes = values.box ? fitNodes(drawn, boxOf(values.box), values.stretch || shape !== undefined) : drawn;
  const { issues } = resolvePath(nodes);
  if (issues.length > 0) throw new ExampleError(`${issues.map(({ message }) => message).join(' ')} Use --box para pôr a linha na tela.`);
  console.log(nodesText(nodes));
  return 0;
});
