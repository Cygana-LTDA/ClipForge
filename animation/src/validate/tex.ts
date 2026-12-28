/**
 * Closed TeX grammar of the formula props (`text.formula-block`): the validator accepts only what is listed here and
 * refuses everything else, so a formula that KaTeX cannot draw is a validation error, never red text in a video.
 *
 * Why not just call KaTeX: the C# validator cannot run it, and both validators must give the same answer. The grammar
 * is a subset of what KaTeX 0.19.1 parses with `strict: 'error'` and `trust: false`; tests/tex.test.ts generates
 * formulas from these tables and proves the subset. It has no macro definitions, no environments, no colors, no links
 * and no HTML commands.
 *
 * Twin: `AnimationTex` (backend/src/ClipForge.Core/Animation/AnimationTex.cs). The shared fixture
 * animation/fixtures/tex/cases.json holds the command tables and the accepted and refused cases of both.
 */

import type { CatalogEntry } from '../manifest/types.ts';

export const TEX_INVALID = 'props.tex.invalid';

/** Props that hold TeX, per element version (pattern like SCENE_FRAME_PROPS). Mirrored in `AnimationTex.Props`. */
export const TEX_PROPS: Readonly<Record<string, readonly string[]>> = {
  'text.formula-block@1': ['terms/*/tex'],
  'text.formula-block@2': ['terms/*/tex'],
};

/** TeX atom class: decides the space between two neighbours (TeXbook, chapter 18). */
export type TexClass = 'ord' | 'op' | 'bin' | 'rel' | 'open' | 'close' | 'punct' | 'inner';

const words = (text: string) => text.trim().split(/\s+/);

/** Commands without argument, by class. */
export const TEX_SYMBOLS: Readonly<Record<TexClass, readonly string[]>> = {
  ord: words(`alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi varpi rho varrho
    sigma varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
    infty partial nabla hbar ell forall exists neg emptyset degree prime angle triangle Re Im % $ #`),
  op: words(`sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh ln log exp lim max min det gcd sup inf
    sum prod int iint oint bigcup bigcap`),
  bin: words('times div cdot pm mp ast circ bullet cup cap setminus wedge vee oplus otimes'),
  rel: words(`neq ne leq le geq ge leqslant geqslant approx equiv sim simeq cong propto ll gg in notin ni subset subseteq
    supset supseteq to rightarrow leftarrow leftrightarrow Rightarrow Leftarrow Leftrightarrow implies iff mapsto
    rightleftharpoons mid parallel perp therefore because`),
  open: words('{ langle lfloor lceil lvert'),
  close: words('} rangle rfloor rceil rvert'),
  punct: [],
  inner: words('ldots cdots'),
};

/** Horizontal spaces; they draw nothing and have no class. */
export const TEX_SPACES: readonly string[] = [',', ':', ';', '!', ' ', 'quad', 'qquad'];

/** Commands with one math argument in braces. `sqrt` also takes an optional index in brackets. */
export const TEX_ONE_ARGUMENT: readonly string[] = words('sqrt mathrm mathbf vec hat bar dot ddot tilde overline underline');

/** Commands whose only argument is made of uppercase letters: the bundled fonts have no other glyph in these styles. */
export const TEX_UPPERCASE_ARGUMENT: readonly string[] = ['mathbb', 'mathcal'];

/** Commands whose only argument is plain text. */
export const TEX_TEXT_ARGUMENT: readonly string[] = ['text', 'operatorname'];

/** Commands with two math arguments in braces. */
export const TEX_TWO_ARGUMENTS: readonly string[] = words('frac dfrac tfrac binom');

/** What may follow `\left` and `\right` (`.` draws nothing). */
export const TEX_DELIMITERS: readonly string[] = words('( ) [ ] | . / \\{ \\} \\| \\langle \\rangle \\lfloor \\rfloor \\lceil \\rceil \\lvert \\rvert');

/** Characters of math mode other than letters and digits. */
const LITERALS: Readonly<Record<string, TexClass>> = {
  '.': 'ord', '/': 'ord', '|': 'ord',
  '+': 'bin', '-': 'bin', '*': 'bin',
  '=': 'rel', '<': 'rel', '>': 'rel', ':': 'rel',
  '(': 'open', '[': 'open',
  ')': 'close', ']': 'close', '!': 'close', '?': 'close',
  ',': 'punct', ';': 'punct',
};

/** Characters of `\text{}` other than ASCII letters, digits and space. */
export const TEX_TEXT_CHARACTERS = '.,:;!?()+-=/\'áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ';

/** Nested groups accepted; it also bounds the recursion of the parsers. */
export const TEX_MAX_DEPTH = 8;

const SYMBOL_CLASS = new Map<string, TexClass>(
  (Object.keys(TEX_SYMBOLS) as TexClass[]).flatMap((kind) => TEX_SYMBOLS[kind].map((name) => [name, kind] as const)),
);

export interface TexError {
  /** Offset, in UTF-16 code units, of the first character that cannot be accepted. */
  at: number;
  message: string;
}

export interface TexResult {
  error?: TexError;
  /** Class of the first and last atoms, to space formulas drawn side by side (null when only spaces). */
  first: TexClass | null;
  last: TexClass | null;
}

class Refusal extends Error {
  readonly at: number;
  constructor(at: number, message: string) {
    super(message);
    this.at = at;
  }
}

const isLetter = (c: string | undefined): c is string => c !== undefined && ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'));
const isDigit = (c: string | undefined): c is string => c !== undefined && c >= '0' && c <= '9';

/** A name for a message: half of a surrogate pair cannot be written in JSON. */
const shown = (text: string) => (/[\ud800-\udfff]/.test(text) ? '…' : text);

type Stop = 'end' | '}' | ']' | '\\right';

interface Classes {
  first: TexClass | null;
  last: TexClass | null;
  atoms: number;
}

class Parser {
  private at = 0;
  private readonly tex: string;

  constructor(tex: string) {
    this.tex = tex;
  }

  run(): Classes {
    const classes = this.expression('end', 0, 0);
    if (classes.atoms === 0) throw new Refusal(0, 'a fórmula está vazia');
    return classes;
  }

  private skipSpaces(): void {
    while (this.tex[this.at] === ' ') this.at++;
  }

  /** Name after a backslash (letters, or one other character); leaves the position after it. */
  private command(): string {
    const start = this.at + 1;
    if (start >= this.tex.length) throw new Refusal(this.at, 'falta o nome do comando depois de "\\"');
    let end = start;
    while (isLetter(this.tex[end])) end++;
    if (end === start) end++;
    this.at = end;
    return this.tex.slice(start, end);
  }

  private expression(stop: Stop, depth: number, openedAt: number): Classes {
    if (depth > TEX_MAX_DEPTH) throw new Refusal(openedAt, `mais de ${TEX_MAX_DEPTH} grupos um dentro do outro`);
    const classes: Classes = { first: null, last: null, atoms: 0 };
    for (;;) {
      this.skipSpaces();
      const start = this.at;
      const c = this.tex[start];
      if (c === undefined) {
        if (stop === 'end') return classes;
        throw new Refusal(openedAt, stop === '\\right' ? '"\\left" sem "\\right"' : `"${stop === '}' ? '{' : '['}" sem "${stop}"`);
      }
      if (c === stop) {
        this.at++;
        return classes;
      }
      if (c === '}') throw new Refusal(start, '"}" sem "{"');
      let kind: TexClass | null;
      if (c === '{') {
        this.at++;
        this.expression('}', depth + 1, start);
        kind = 'ord';
      } else if (c === '\\') {
        const name = this.command();
        if (name === 'right') {
          if (stop !== '\\right') throw new Refusal(start, '"\\right" sem "\\left"');
          return classes;
        }
        kind = this.afterCommand(name, start, depth);
      } else {
        kind = isLetter(c) || isDigit(c) ? 'ord' : Object.hasOwn(LITERALS, c) ? LITERALS[c] : null;
        if (kind === null) throw new Refusal(start, c === '^' || c === '_' || c === "'" ? `"${c}" sem nada antes` : `o caractere "${shown(c)}" não é aceito em uma fórmula`);
        this.at++;
      }
      // A space command: draws nothing and takes no script.
      if (kind === null) continue;
      this.scripts(depth);
      classes.atoms++;
      classes.first ??= kind;
      classes.last = kind;
    }
  }

  /** Reads the arguments of a command already consumed; null for a space. */
  private afterCommand(name: string, start: number, depth: number): TexClass | null {
    if (TEX_SPACES.includes(name)) return null;
    const symbol = SYMBOL_CLASS.get(name);
    if (symbol !== undefined) return symbol;
    if (name === 'left') {
      this.delimiter();
      const inside = this.expression('\\right', depth + 1, start);
      if (inside.atoms === 0) throw new Refusal(start, 'nada entre "\\left" e "\\right"');
      this.delimiter();
      return 'inner';
    }
    if (TEX_TEXT_ARGUMENT.includes(name)) {
      this.textArgument(name);
      return name === 'operatorname' ? 'op' : 'ord';
    }
    if (TEX_UPPERCASE_ARGUMENT.includes(name)) {
      const open = this.openBrace(name);
      while (this.at < this.tex.length && this.tex[this.at] >= 'A' && this.tex[this.at] <= 'Z') this.at++;
      this.closeSimple(open, name, `"\\${name}" só aceita letras maiúsculas de A a Z`);
      return 'ord';
    }
    if (TEX_ONE_ARGUMENT.includes(name)) {
      if (name === 'sqrt') {
        this.skipSpaces();
        if (this.tex[this.at] === '[') {
          const open = this.at++;
          if (this.expression(']', depth + 1, open).atoms === 0) throw new Refusal(open, 'índice vazio em "\\sqrt"');
        }
      }
      this.argument(name, depth);
      return 'ord';
    }
    if (TEX_TWO_ARGUMENTS.includes(name)) {
      this.argument(name, depth);
      this.argument(name, depth);
      return 'ord';
    }
    throw new Refusal(start, `o comando "\\${shown(name)}" não está na lista aceita`);
  }

  private openBrace(name: string): number {
    this.skipSpaces();
    if (this.tex[this.at] !== '{') throw new Refusal(this.at, `"\\${name}" pede o argumento entre chaves`);
    return this.at++;
  }

  private argument(name: string, depth: number): void {
    const open = this.openBrace(name);
    if (this.expression('}', depth + 1, open).atoms === 0) throw new Refusal(open, `argumento vazio em "\\${name}"`);
  }

  private textArgument(name: string): void {
    const open = this.openBrace(name);
    const accepted = (c: string) => isLetter(c) || (name === 'text' && (isDigit(c) || c === ' ' || TEX_TEXT_CHARACTERS.includes(c)));
    while (this.at < this.tex.length && accepted(this.tex[this.at])) this.at++;
    this.closeSimple(open, name, name === 'text' ? 'caractere não aceito em "\\text"' : '"\\operatorname" só aceita letras sem acento');
  }

  /** Closes an argument read character by character, which must not be empty. */
  private closeSimple(open: number, name: string, refusal: string): void {
    if (this.at >= this.tex.length) throw new Refusal(open, '"{" sem "}"');
    if (this.tex[this.at] !== '}') throw new Refusal(this.at, refusal);
    if (this.at === open + 1) throw new Refusal(open, `argumento vazio em "\\${name}"`);
    this.at++;
  }

  private delimiter(): void {
    this.skipSpaces();
    const start = this.at;
    let token = this.tex[start] ?? '';
    if (token === '\\') token += this.command();
    else this.at++;
    if (!TEX_DELIMITERS.includes(token)) throw new Refusal(start, '"\\left" e "\\right" pedem um delimitador da lista aceita');
  }

  /** `'`, `^` and `_` after an atom: at most one superscript (primes count as one) and one subscript. */
  private scripts(depth: number): void {
    let above = false;
    let below = false;
    for (;;) {
      this.skipSpaces();
      const start = this.at;
      const c = this.tex[start];
      if (c === "'") {
        if (above) throw new Refusal(start, 'dois expoentes no mesmo termo');
        while (this.tex[this.at] === "'") this.at++;
        this.skipSpaces();
        // `f'^2` is one superscript for KaTeX.
        if (this.tex[this.at] === '^') this.script(depth);
        above = true;
      } else if (c === '^') {
        if (above) throw new Refusal(start, 'dois expoentes no mesmo termo');
        this.script(depth);
        above = true;
      } else if (c === '_') {
        if (below) throw new Refusal(start, 'dois índices no mesmo termo');
        this.script(depth);
        below = true;
      } else {
        return;
      }
    }
  }

  private script(depth: number): void {
    const mark = this.tex[this.at++];
    this.skipSpaces();
    const start = this.at;
    const c = this.tex[start];
    if (c === '{') {
      this.at++;
      if (this.expression('}', depth + 1, start).atoms === 0) throw new Refusal(start, `"${mark}" vazio`);
      return;
    }
    if (isLetter(c) || isDigit(c) || c === '+' || c === '-' || c === '*') {
      this.at++;
      return;
    }
    if (c === '\\') {
      const kind = SYMBOL_CLASS.get(this.command());
      if (kind === 'ord' || kind === 'bin') return;
    }
    throw new Refusal(start, `depois de "${mark}" use uma letra, um algarismo, um símbolo ou um grupo entre chaves`);
  }
}

/** Parses one formula with the closed grammar. */
export function parseTex(tex: string): TexResult {
  try {
    const { first, last } = new Parser(tex).run();
    return { first, last };
  } catch (error) {
    if (!(error instanceof Refusal)) throw error;
    return { error: { at: error.at, message: error.message }, first: null, last: null };
  }
}

export interface TexHit {
  /** Pointer relative to the props, with list indexes filled in. */
  pointer: string;
  tex: string;
  error: TexError;
}

/** Formulas of the entry's TeX props that the grammar refuses, in pattern order and then in list order. */
export function invalidTex(entry: CatalogEntry, props: Record<string, unknown>): TexHit[] {
  const hits: TexHit[] = [];
  const walk = (value: unknown, segments: readonly string[], pointer: string): void => {
    if (segments.length === 0) {
      if (typeof value !== 'string') return;
      const { error } = parseTex(value);
      if (error) hits.push({ pointer, tex: value, error });
      return;
    }
    const [segment, ...rest] = segments;
    if (segment === '*') {
      if (Array.isArray(value)) value.forEach((item, i) => walk(item, rest, `${pointer}/${i}`));
      return;
    }
    if (value === null || typeof value !== 'object' || Array.isArray(value) || !Object.hasOwn(value, segment)) return;
    walk((value as Record<string, unknown>)[segment], rest, `${pointer}/${segment}`);
  };
  for (const pattern of TEX_PROPS[`${entry.id}@${entry.version}`] ?? []) walk(props, pattern.split('/'), '');
  return hits;
}
