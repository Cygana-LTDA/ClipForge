// Closed TeX grammar (src/validate/tex.ts): the shared cases, the proof that KaTeX draws everything it accepts, and
// the spacing of a formula split in terms.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import katex from 'katex';
import { generateKatexCss, KATEX_CSS_FILE } from '../scripts/build-katex-css.ts';
import { joinTerms } from '../src/elements/text/formula-block/logic.ts';
import { createRandom } from '../src/time/random.ts';
import * as tex from '../src/validate/tex.ts';
import { fixturesRoot } from './helpers/fixtures.ts';

const cases = JSON.parse(readFileSync(join(fixturesRoot, 'tex', 'cases.json'), 'utf8'));

/** The element's options. A glyph without metrics is only a console.warn in KaTeX: here it is a failure. */
function draw(source: string): string {
  const warn = console.warn;
  const warnings: string[] = [];
  console.warn = (...args: unknown[]) => void warnings.push(args.join(' '));
  try {
    const html = katex.renderToString(`\\displaystyle ${source}`, { output: 'html', throwOnError: true, strict: 'error', trust: false });
    assert.deepEqual(warnings, [], source);
    return html;
  } finally {
    console.warn = warn;
  }
}

describe('closed TeX grammar', () => {
  test('the shared fixture has the same tables as the code (the C# twin checks them too)', () => {
    assert.equal(cases.maxDepth, tex.TEX_MAX_DEPTH);
    assert.equal(cases.textCharacters, tex.TEX_TEXT_CHARACTERS);
    assert.deepEqual(cases.symbols, tex.TEX_SYMBOLS);
    assert.deepEqual(cases.spaces, tex.TEX_SPACES);
    assert.deepEqual(cases.oneArgument, tex.TEX_ONE_ARGUMENT);
    assert.deepEqual(cases.uppercaseArgument, tex.TEX_UPPERCASE_ARGUMENT);
    assert.deepEqual(cases.textArgument, tex.TEX_TEXT_ARGUMENT);
    assert.deepEqual(cases.twoArguments, tex.TEX_TWO_ARGUMENTS);
    assert.deepEqual(cases.delimiters, tex.TEX_DELIMITERS);
  });

  test('accepted cases are drawn by KaTeX; refused ones report the offset', () => {
    for (const source of cases.accepted) {
      assert.equal(tex.parseTex(source).error, undefined, source);
      draw(source);
    }
    for (const { tex: source, at } of cases.refused) assert.equal(tex.parseTex(source).error?.at, at, source);
  });

  test('every command, character and delimiter of the tables is drawn by KaTeX', () => {
    for (const name of Object.values(tex.TEX_SYMBOLS).flat()) draw(`a \\${name} b^{\\${name}}`);
    for (const name of tex.TEX_SPACES) draw(`a\\${name} b`);
    for (const c of tex.TEX_TEXT_CHARACTERS) draw(`\\text{a${c}}`);
    for (const c of './|+-*=<>:([)]!?,;') draw(`a ${c} b`);
    for (const open of tex.TEX_DELIMITERS) for (const close of tex.TEX_DELIMITERS) draw(`\\left${open} \\frac{a}{b} \\right${close}`);
    for (const name of tex.TEX_UPPERCASE_ARGUMENT) draw(`\\${name}{ABCDEFGHIJKLMNOPQRSTUVWXYZ}`);
  });

  test('random formulas of the grammar are accepted by both the validator and KaTeX', () => {
    const random = createRandom('tex-grammar');
    const pick = <T,>(list: readonly T[]): T => list[Math.floor(random.next() * list.length)];
    const symbols = Object.values(tex.TEX_SYMBOLS).flat();
    const scriptSymbols = [...tex.TEX_SYMBOLS.ord, ...tex.TEX_SYMBOLS.bin];
    const expression = (depth: number): string => {
      const count = 1 + Math.floor(random.next() * 3);
      return Array.from({ length: count }, () => atom(depth)).join(pick(['', ' ', '\\, ', '\\quad ']));
    };
    const group = (depth: number) => `{${expression(depth + 1)}}`;
    const script = (depth: number) => (depth > 4 || random.next() < 0.5 ? pick([...'aZ09+-*', ...scriptSymbols.map((s) => `\\${s} `)]) : group(depth));
    const nucleus = (depth: number): string => {
      const roll = depth >= 4 ? random.next() * 0.6 : random.next();
      if (roll < 0.3) return pick([...'axYZ019.,;:!?()[]+-*/=<>|']);
      if (roll < 0.6) return `\\${pick(symbols)} `;
      if (roll < 0.66) return group(depth);
      if (roll < 0.72) return `\\text{${pick(['ação', 'é', 'se x', 'm/s'])}}`;
      if (roll < 0.76) return `\\${pick(tex.TEX_UPPERCASE_ARGUMENT)}{${pick(['R', 'LX'])}}`;
      if (roll < 0.86) return `\\${pick(tex.TEX_TWO_ARGUMENTS)}${group(depth)}${group(depth)}`;
      if (roll < 0.9) return `\\sqrt[${pick(['3', 'n', '\\pi'])}]${group(depth)}`;
      if (roll < 0.96) return `\\${pick(tex.TEX_ONE_ARGUMENT)}${group(depth)}`;
      return `\\left${pick(tex.TEX_DELIMITERS)} ${expression(depth + 1)} \\right${pick(tex.TEX_DELIMITERS)} `;
    };
    const atom = (depth: number): string => {
      let out = nucleus(depth);
      const roll = random.next();
      if (roll < 0.1) out += "'";
      else if (roll < 0.3) out += `^${script(depth)}`;
      if (random.next() < 0.2) out += `_${script(depth)}`;
      return out;
    };
    for (let i = 0; i < 4000; i++) {
      const source = expression(0);
      assert.equal(tex.parseTex(source).error, undefined, `${source}: ${tex.parseTex(source).error?.message}`);
      draw(source);
    }
  });
});

describe('terms side by side', () => {
  /** Total space KaTeX put between atoms, in em. */
  const spacing = (html: string) => [...html.matchAll(/class="mspace[^"]*" style="margin-right:([\d.-]+)em;"/g)].reduce((sum, m) => sum + Number(m[1]), 0);
  const whole = (terms: string[]) => spacing(draw(terms.join(' ')));
  const split = (terms: string[]) => joinTerms(terms).reduce((sum, term) => sum + spacing(draw(term)), 0);

  // KaTeX writes each space with four decimals.
  const same = (terms: string[]) => assert.ok(Math.abs(split(terms) - whole(terms)) < 0.001, `${terms.join(' | ')}: ${split(terms)} em, inteira ${whole(terms)} em`);

  test('the space between two terms is the one of the formula in one piece', () => {
    const samples = ['x', '\\sin', '\\sum', '=', '\\leq', '(', '\\langle', ')', '\\rangle', ',', '\\ldots', '\\left( a \\right)', '\\frac{a}{b}', '\\text{se}', '{}'];
    for (const a of samples) {
      for (const b of samples) {
        // KaTeX merges two equal glyphs (`\\sum\\sum`, `,,`) in one run and drops the thin space between them.
        if (a === b) continue;
        same(['z', a, b, 'z']);
      }
    }
  });

  test('binary operators and signs', () => {
    for (const terms of [['a', '+', 'b'], ['a', '+ b'], ['a +', 'b'], ['x', '=', '-1'], ['x =', '-', '1'], ['-', 'x'], ['a', '\\times', '(', '-b', ')'], ['x^2', '+', '\\left( a \\right)', '-', 'c'], ['f(x)', '=', '\\sin', '-x']]) {
      same(terms);
    }
  });
});

test('the injected stylesheet is the one of the installed KaTeX, without external files', () => {
  assert.equal(readFileSync(KATEX_CSS_FILE, 'utf8').replaceAll('\r\n', '\n'), generateKatexCss(), 'rode npm run build:katex-css');
});
