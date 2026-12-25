// The line of an SVG as nodes of a path (docs/index.html#animacao-caminho). Only the text of `d` is read, once, from left
// to right, and what comes out is numbers: no SVG goes into a document, so the API never has to read one. The text is
// not trusted: anything out of the grammar refuses the whole line, with the place, and nothing is guessed.
import { MAX_PATH_NODES, type PathPoint } from '../../src/time/path.ts';
import { ExampleError } from './example-error.ts';

export interface PathNode {
  x: number;
  y: number;
  in?: [number, number];
  out?: [number, number];
  corner?: true;
}
export interface PathNodes {
  closed?: true;
  nodes: PathNode[];
}

export const MAX_D_LENGTH = 64 * 1024;
export const MAX_COMMANDS = 512;
export const MAX_NUMBER = 100_000;
const MAX_SVG_LENGTH = 1024 * 1024;

/** Numbers each command takes at a time. */
const TAKES: Record<string, number> = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7, Z: 0 };

const refuse = (message: string): never => {
  throw new ExampleError(`o caminho do SVG foi recusado: ${message}`);
};

const isSpace = (c: string | undefined) => c === ' ' || c === '\t' || c === '\n' || c === '\r' || c === '\f';
const isDigit = (c: string | undefined) => c !== undefined && c >= '0' && c <= '9';

class Reader {
  at = 0;
  private readonly text: string;

  constructor(text: string) {
    this.text = text;
  }

  /** The next character that is not a space, without taking it. */
  peek(): string | undefined {
    while (isSpace(this.text[this.at])) this.at++;
    return this.text[this.at];
  }

  /** Whether another group of numbers follows; `,` counts only between numbers. */
  more(): boolean {
    const c = this.peek();
    return c === ',' || c === '+' || c === '-' || c === '.' || isDigit(c);
  }

  private separate(first: boolean): void {
    if (this.peek() !== ',') return;
    if (first) this.fail('vírgula sem número antes');
    this.at++;
    this.peek();
  }

  number(first: boolean): number {
    this.separate(first);
    const { text } = this;
    const start = this.at;
    if (text[this.at] === '+' || text[this.at] === '-') this.at++;
    const digits = () => {
      const from = this.at;
      while (isDigit(text[this.at])) this.at++;
      return this.at - from;
    };
    let count = digits();
    if (text[this.at] === '.') {
      this.at++;
      count += digits();
    }
    if (count === 0) this.fail('esperava um número');
    if (text[this.at] === 'e' || text[this.at] === 'E') {
      this.at++;
      if (text[this.at] === '+' || text[this.at] === '-') this.at++;
      if (digits() === 0) this.fail('expoente sem número');
    }
    const value = Number(text.slice(start, this.at));
    if (!(Math.abs(value) <= MAX_NUMBER)) this.fail(`número fora de ±${MAX_NUMBER}`);
    return value;
  }

  /** The flags of an arc are one digit each and may come glued to what follows. */
  flag(): number {
    this.separate(false);
    const c = this.text[this.at];
    if (c !== '0' && c !== '1') this.fail('a marca de um arco é 0 ou 1');
    this.at++;
    return Number(c);
  }

  fail(why: string): never {
    return refuse(`${why}, na posição ${this.at + 1}.`);
  }
}

/** A cubic from the last point. `line`: straight, so its handles are not worth writing. */
interface Stretch {
  from: PathPoint;
  c1: PathPoint;
  c2: PathPoint;
  to: PathPoint;
  line: boolean;
}

const mix = (a: PathPoint, b: PathPoint, share: number): PathPoint => ({ x: a.x + (b.x - a.x) * share, y: a.y + (b.y - a.y) * share });
const same = (a: PathPoint, b: PathPoint) => Math.abs(a.x - b.x) < 0.005 && Math.abs(a.y - b.y) < 0.005;
const straight = (from: PathPoint, to: PathPoint): Stretch => ({ from, c1: mix(from, to, 1 / 3), c2: mix(from, to, 2 / 3), to, line: true });
const quadratic = (from: PathPoint, q: PathPoint, to: PathPoint): Stretch => ({ from, c1: mix(from, q, 2 / 3), c2: mix(to, q, 2 / 3), to, line: false });

/**
 * An arc as cubics of at most a quarter of a turn, by the endpoint form of the SVG specification. The only trigonometry
 * of a path: it runs here, once, and the document gets the numbers.
 */
function arc(from: PathPoint, [rx, ry, degrees, large, sweep]: readonly number[], to: PathPoint): Stretch[] {
  if (same(from, to)) return [];
  let [a, b] = [Math.abs(rx), Math.abs(ry)];
  if (a === 0 || b === 0) return [straight(from, to)];
  const turn = (degrees * Math.PI) / 180;
  const [cos, sin] = [Math.cos(turn), Math.sin(turn)];
  const [hx, hy] = [(from.x - to.x) / 2, (from.y - to.y) / 2];
  const [x, y] = [cos * hx + sin * hy, cos * hy - sin * hx];
  // Too small to reach the other end: it grows until it does.
  const reach = (x / a) ** 2 + (y / b) ** 2;
  if (reach > 1) [a, b] = [a * Math.sqrt(reach), b * Math.sqrt(reach)];
  const over = (a * y) ** 2 + (b * x) ** 2;
  const share = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, (a * b) ** 2 - over) / over);
  const [cx, cy] = [(share * a * y) / b, (-share * b * x) / a];
  const start = Math.atan2((y - cy) / b, (x - cx) / a);
  let sweepAngle = Math.atan2((-y - cy) / b, (-x - cx) / a) - start;
  if (sweep === 1 && sweepAngle < 0) sweepAngle += 2 * Math.PI;
  if (sweep === 0 && sweepAngle > 0) sweepAngle -= 2 * Math.PI;
  const pieces = Math.max(1, Math.ceil(Math.abs(sweepAngle) / (Math.PI / 2) - 1e-9));
  const step = sweepAngle / pieces;
  const pull = (4 / 3) * Math.tan(step / 4);
  const place = (u: number, v: number): PathPoint => ({ x: cos * a * u - sin * b * v + cos * cx - sin * cy + (from.x + to.x) / 2, y: sin * a * u + cos * b * v + sin * cx + cos * cy + (from.y + to.y) / 2 });
  return Array.from({ length: pieces }, (_, i) => {
    const [t0, t1] = [start + i * step, start + (i + 1) * step];
    const [c0, s0, c1, s1] = [Math.cos(t0), Math.sin(t0), Math.cos(t1), Math.sin(t1)];
    return {
      from: i === 0 ? from : place(c0, s0),
      c1: place(c0 - pull * s0, s0 + pull * c0),
      c2: place(c1 + pull * s1, s1 - pull * c1),
      to: i === pieces - 1 ? to : place(c1, s1),
      line: false,
    };
  });
}

/** Two halves of a stretch that comes back to where it began: two nodes in a row cannot be in one place. */
function halves({ from, c1, c2, to }: Stretch): Stretch[] {
  const [a, b, c] = [mix(from, c1, 0.5), mix(c1, c2, 0.5), mix(c2, to, 0.5)];
  const [d, e] = [mix(a, b, 0.5), mix(b, c, 0.5)];
  const middle = mix(d, e, 0.5);
  return [{ from, c1: a, c2: d, to: middle, line: false }, { from: middle, c1: e, c2: c, to, line: false }];
}

/** The nodes of the text of a `d` attribute: one line, open or closed by Z, with at most 32 nodes after the conversion. */
export function nodesFromD(d: string): PathNodes {
  if (d.length > MAX_D_LENGTH) refuse(`o texto tem ${d.length} caracteres; o aceito é até ${MAX_D_LENGTH}.`);
  const reader = new Reader(d);
  const stretches: Stretch[] = [];
  let closed = false;
  let begin: PathPoint | null = null;
  let here: PathPoint = { x: 0, y: 0 };
  /** Handle that S or T mirrors, and the command it came from. */
  let mirror: { of: 'C' | 'Q'; at: PathPoint } | null = null;
  let commands = 0;

  const add = (stretch: Stretch) => {
    if (!same(stretch.from, stretch.to)) stretches.push(stretch);
    else if (!same(stretch.from, stretch.c1) || !same(stretch.to, stretch.c2)) stretches.push(...halves(stretch));
  };

  for (let letter = reader.peek(); letter !== undefined; letter = reader.peek()) {
    const command = letter.toUpperCase();
    const takes = TAKES[command];
    if (takes === undefined || !/^[A-Z]$/i.test(letter)) reader.fail(`«${letter}» não é um comando de caminho`);
    if (!begin && command !== 'M') reader.fail('o caminho começa por M');
    if (begin && command === 'M') reader.fail('há mais de uma linha no mesmo d; separe-as no editor de desenho');
    if (closed) reader.fail('há mais desenho depois do Z');
    reader.at++;
    const relative = letter !== command;
    let first = true;
    do {
      if (++commands > MAX_COMMANDS) reader.fail(`há mais de ${MAX_COMMANDS} comandos`);
      if (command === 'Z') {
        closed = true;
        break;
      }
      const values: number[] = [];
      for (let i = 0; i < takes; i++) values.push(command === 'A' && (i === 3 || i === 4) ? reader.flag() : reader.number(first && i === 0));
      const point = (i: number): PathPoint => ({ x: values[i] + (relative ? here.x : 0), y: values[i + 1] + (relative ? here.y : 0) });
      const from = here;
      let next: typeof mirror = null;
      const mirrored = (of: 'C' | 'Q') => (mirror?.of === of ? { x: 2 * from.x - mirror.at.x, y: 2 * from.y - mirror.at.y } : from);
      if (command === 'M') {
        here = point(0);
        // Pairs after the first are lines.
        if (first) begin = here;
        else add(straight(from, here));
      } else if (command === 'L') add(straight(from, (here = point(0))));
      else if (command === 'H') add(straight(from, (here = { x: values[0] + (relative ? from.x : 0), y: from.y })));
      else if (command === 'V') add(straight(from, (here = { x: from.x, y: values[0] + (relative ? from.y : 0) })));
      else if (command === 'C' || command === 'S') {
        const c1 = command === 'C' ? point(0) : mirrored('C');
        const c2 = point(takes - 4);
        const to = point(takes - 2);
        add({ from, c1, c2, to, line: false });
        [here, next] = [to, { of: 'C', at: c2 }];
      } else if (command === 'Q' || command === 'T') {
        const q = command === 'Q' ? point(0) : mirrored('Q');
        const to = point(takes - 2);
        add(quadratic(from, q, to));
        [here, next] = [to, { of: 'Q', at: q }];
      } else {
        const to = point(5);
        arc(from, values, to).forEach(add);
        here = to;
      }
      mirror = next;
      first = false;
    } while (reader.more());
  }
  if (!begin) refuse('ele está vazio.');
  if (closed && !same(here, begin!)) add(straight(here, begin!));
  return toNodes(stretches, closed);
}

function toNodes(stretches: readonly Stretch[], closed: boolean): PathNodes {
  const count = closed ? stretches.length : stretches.length + 1;
  const least = closed ? 3 : 2;
  if (stretches.length === 0 || (closed && count < 2)) refuse('ele não sai do lugar.');
  if (count > MAX_PATH_NODES) refuse(`ele vira ${count} nós; o aceito é até ${MAX_PATH_NODES}. Simplifique a linha no editor de desenho.`);
  // Two curves that close are a line too; the contract asks for a third node.
  if (count < least) return toNodes([...halves(stretches[0]), ...stretches.slice(1)], closed);
  const handle = (at: PathPoint, to: PathPoint): [number, number] => [round(to.x - at.x), round(to.y - at.y)];
  const nodes = Array.from({ length: count }, (_, i): PathNode => {
    const after = stretches[i] as Stretch | undefined;
    const before = i > 0 ? stretches[i - 1] : closed ? stretches[stretches.length - 1] : undefined;
    const at = after?.from ?? before!.to;
    const place = { x: round(at.x), y: round(at.y) };
    // A straight side needs its handle only when the other one curves: a corner says the two.
    if ((!after || after.line) && (!before || before.line)) return { ...place, corner: true };
    return { ...place, ...(before && { in: handle(at, before.c2) }), ...(after && { out: handle(at, after.c1) }) };
  });
  return { ...(closed && { closed: true as const }), nodes };
}

/** Hundredths of a pixel: nobody sees less, and the document stays readable. */
export const round = (value: number) => Math.round(value * 100) / 100 + 0;

/** One start tag, or an end tag. */
interface Tag {
  name: string;
  end: boolean;
  alone: boolean;
  attributes: Map<string, string>;
}

/** Tags of an XML text, one pass. Comments, CDATA and instructions are skipped; a tag that does not close refuses it all. */
function* tagsOf(text: string): Generator<Tag> {
  const after = (mark: string, from: number) => {
    const found = text.indexOf(mark, from);
    if (found < 0) refuse('o arquivo SVG está cortado.');
    return found + mark.length;
  };
  for (let at = text.indexOf('<'); at >= 0; at = text.indexOf('<', at)) {
    if (text.startsWith('<!--', at)) at = after('-->', at + 4);
    else if (text.startsWith('<![CDATA[', at)) at = after(']]>', at);
    else if (text.startsWith('<?', at)) at = after('?>', at);
    else {
      const end = text[at + 1] === '/';
      let i = at + (end ? 2 : 1);
      const word = () => {
        const from = i;
        while (i < text.length && !isSpace(text[i]) && !'=/>"\''.includes(text[i])) i++;
        return text.slice(from, i);
      };
      const spaces = () => {
        while (isSpace(text[i])) i++;
      };
      const name = word();
      const attributes = new Map<string, string>();
      for (spaces(); i < text.length && text[i] !== '>' && text[i] !== '/'; spaces()) {
        const key = word();
        spaces();
        if (key === '' || text[i] !== '=') refuse('o arquivo SVG tem um atributo malformado.');
        i++;
        spaces();
        const quote = text[i];
        if (quote !== '"' && quote !== "'") refuse('o arquivo SVG tem um atributo sem aspas.');
        const close = after(quote, i + 1);
        attributes.set(key, text.slice(i + 1, close - 1));
        i = close;
      }
      const alone = text[i] === '/';
      if (alone) i++;
      if (text[i] !== '>') refuse('o arquivo SVG está cortado.');
      at = i + 1;
      yield { name, end, alone, attributes };
    }
  }
}

/**
 * The text of the `d` of one <path> of an SVG file. Colours, styles, classes, scripts and everything else are not read.
 * `asked`: its id, or its place counted from 1, when there is more than one.
 */
export function dOfSvg(text: string, asked?: string): string {
  if (text.length > MAX_SVG_LENGTH) refuse(`o arquivo passa de ${MAX_SVG_LENGTH / 1024 / 1024} MB.`);
  if (/<!(DOCTYPE|ENTITY)/i.test(text)) refuse('o arquivo traz DOCTYPE ou ENTITY. Salve-o de novo como SVG simples.');
  const open: { name: string; moved: boolean }[] = [];
  const found: { id?: string; d: string; moved: boolean }[] = [];
  for (const { name, end, alone, attributes } of tagsOf(text)) {
    if (end) {
      if (open.pop()?.name !== name) refuse('o arquivo SVG tem uma marca que não fecha.');
      continue;
    }
    const moved = (open[open.length - 1]?.moved ?? false) || attributes.has('transform') || /transform/i.test(attributes.get('style') ?? '');
    if (/^(\w+:)?path$/.test(name) && attributes.has('d')) found.push({ id: attributes.get('id'), d: attributes.get('d')!, moved });
    if (!alone) open.push({ name, moved });
  }
  if (found.length === 0) refuse('o arquivo não tem <path>. No editor de desenho, converta a forma em caminho.');
  const chosen = asked === undefined ? found : found.filter(({ id }, i) => id === asked || String(i + 1) === asked);
  const list = found.slice(0, 20).map(({ id }, i) => `${i + 1}${id === undefined ? '' : ` (${id.slice(0, 40)})`}`).join(', ');
  if (chosen.length === 0) refuse(`não há <path> «${asked}». Há: ${list}.`);
  if (chosen.length > 1) refuse(`o arquivo tem ${found.length} caminhos. Diga qual com --path: ${list}.`);
  if (chosen[0].moved) refuse('ele está dentro de um transform, que muda o lugar dos pontos. No editor de desenho, aplique a transformação e salve de novo.');
  return chosen[0].d;
}
