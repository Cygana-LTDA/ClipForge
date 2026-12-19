// Determinism lint (docs/index.html#animacao-pacote): blocks clock, randomness,
// timers and network inside the code that draws frames. A frame must be a pure
// function of (composition, frame); any of these makes two renders of the same
// revision differ, or hangs the renderer (timers and rAF do not fire under
// HeadlessExperimental.beginFrame).
//
// Own script, no dependency: a small tokenizer blanks comments and string
// contents, then each rule is a regular expression over the remaining code.
// CSS rules (free-running transitions) look inside strings and template
// literals too, because inline styles are written there.

import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative, sep } from 'node:path';

export interface Rule {
  id: string;
  pattern: RegExp;
  message: string;
  /** Match against code with string contents kept (for CSS in strings). */
  inStrings?: boolean;
  /** Folder prefixes (relative to src/, with /) the rule applies to; all when absent. */
  only?: string[];
}

export interface Finding {
  file: string;
  line: number;
  column: number;
  rule: string;
  message: string;
  text: string;
}

const FRAME_CODE = ['elements/', 'templates/'];

export const RULES: Rule[] = [
  { id: 'no-date', pattern: /\bDate\b/g, message: 'Date lê o relógio; use o quadro (useFrame) ou dados do documento.' },
  { id: 'no-math-random', pattern: /\bMath\s*\.\s*random\b/g, message: 'Math.random não é reproduzível; use random(seed) de time/.' },
  { id: 'no-performance-now', pattern: /\bperformance\s*\.\s*now\b/g, message: 'performance.now lê o relógio; use o quadro.' },
  { id: 'no-set-timeout', pattern: /\bsetTimeout\b/g, message: 'setTimeout não dispara sob beginFrame; derive tudo do quadro.' },
  { id: 'no-set-interval', pattern: /\bsetInterval\b/g, message: 'setInterval não dispara sob beginFrame; derive tudo do quadro.' },
  { id: 'no-set-immediate', pattern: /\bsetImmediate\b/g, message: 'setImmediate depende de agendamento; derive tudo do quadro.' },
  {
    id: 'no-request-animation-frame',
    pattern: /\b(?:requestAnimationFrame|cancelAnimationFrame|requestIdleCallback)\b/g,
    message: 'rAF/idle callbacks não disparam sob beginFrame; o seek usa só promises.',
  },
  { id: 'no-fetch', pattern: /\bfetch\b/g, message: 'fetch acessa a rede, bloqueada no render; dados entram pelo documento.' },
  {
    id: 'no-network-api',
    pattern: /\b(?:XMLHttpRequest|WebSocket|EventSource|sendBeacon)\b/g,
    message: 'API de rede proibida no código de quadro.',
  },
  {
    id: 'no-css-transition',
    pattern: /\btransition(?:Property|Duration|Delay|TimingFunction)?\s*:/g,
    inStrings: true,
    only: FRAME_CODE,
    message: 'Transição CSS depende do quadro anterior e não é seekable; anime pelo quadro (interpolate/spring).',
  },
];

/** Inline escape hatch: `// determinism-allow <rule-id>: <reason>` on the same or previous line. */
const ALLOW_PATTERN = /determinism-allow\s+([a-z-]+)\s*:\s*\S/g;

type Masked = { code: string; codeWithStrings: string; comments: string };

/**
 * Splits source into three same-length views: code with comments and string
 * contents blanked, code with only comments blanked, and the comments. Line
 * and column positions are preserved (newlines are kept everywhere).
 */
export function mask(source: string): Masked {
  let code = '';
  let codeWithStrings = '';
  let comments = '';
  const blank = (ch: string) => (ch === '\n' ? '\n' : ' ');
  const push = (ch: string, kind: 'code' | 'string' | 'comment') => {
    code += kind === 'code' ? ch : blank(ch);
    codeWithStrings += kind === 'comment' ? blank(ch) : ch;
    comments += kind === 'comment' ? ch : blank(ch);
  };
  // Template literal nesting: each `${` pushes the brace depth it must return to.
  const templateStack: number[] = [];
  let braceDepth = 0;
  let i = 0;
  while (i < source.length) {
    const ch = source[i];
    const next = source[i + 1];
    if (ch === '/' && next === '/') {
      while (i < source.length && source[i] !== '\n') push(source[i++], 'comment');
      continue;
    }
    if (ch === '/' && next === '*') {
      push(source[i++], 'comment');
      push(source[i++], 'comment');
      while (i < source.length && !(source[i] === '*' && source[i + 1] === '/')) push(source[i++], 'comment');
      if (i < source.length) {
        push(source[i++], 'comment');
        push(source[i++], 'comment');
      }
      continue;
    }
    if (ch === '"' || ch === "'") {
      push(source[i++], 'code');
      while (i < source.length && source[i] !== ch && source[i] !== '\n') {
        if (source[i] === '\\') push(source[i++], 'string');
        if (i < source.length) push(source[i++], 'string');
      }
      if (i < source.length) push(source[i++], 'code');
      continue;
    }
    if (ch === '`' || (ch === '}' && templateStack.length > 0 && templateStack[templateStack.length - 1] === braceDepth)) {
      if (ch === '}') templateStack.pop();
      push(source[i++], 'code');
      // Inside a template literal until the closing backtick or a `${`.
      while (i < source.length && source[i] !== '`') {
        if (source[i] === '\\') {
          push(source[i++], 'string');
          if (i < source.length) push(source[i++], 'string');
          continue;
        }
        if (source[i] === '$' && source[i + 1] === '{') {
          push(source[i++], 'code');
          push(source[i++], 'code');
          templateStack.push(braceDepth);
          break;
        }
        push(source[i++], 'string');
      }
      if (source[i] === '`') push(source[i++], 'code');
      continue;
    }
    if (ch === '{') braceDepth++;
    if (ch === '}') braceDepth--;
    push(source[i++], 'code');
  }
  return { code, codeWithStrings, comments };
}

function lineStarts(text: string): number[] {
  const starts = [0];
  for (let i = 0; i < text.length; i++) if (text[i] === '\n') starts.push(i + 1);
  return starts;
}

function position(starts: number[], offset: number): { line: number; column: number } {
  let lo = 0;
  let hi = starts.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (starts[mid] <= offset) lo = mid;
    else hi = mid - 1;
  }
  return { line: lo + 1, column: offset - starts[lo] + 1 };
}

/** Lints one file's text. `srcPath` is the path relative to src/ with `/` (for `only`). */
export function lintSource(source: string, file: string, srcPath: string, rules: Rule[] = RULES): Finding[] {
  const masked = mask(source);
  const starts = lineStarts(source);
  const lines = source.split('\n');
  const allowed = new Map<number, Set<string>>();
  for (const match of masked.comments.matchAll(ALLOW_PATTERN)) {
    const { line } = position(starts, match.index ?? 0);
    for (const target of [line, line + 1]) {
      if (!allowed.has(target)) allowed.set(target, new Set());
      allowed.get(target)!.add(match[1]);
    }
  }
  const findings: Finding[] = [];
  for (const rule of rules) {
    if (rule.only && !rule.only.some((prefix) => srcPath.startsWith(prefix))) continue;
    const haystack = rule.inStrings ? masked.codeWithStrings : masked.code;
    for (const match of haystack.matchAll(rule.pattern)) {
      const { line, column } = position(starts, match.index ?? 0);
      if (allowed.get(line)?.has(rule.id)) continue;
      findings.push({ file, line, column, rule: rule.id, message: rule.message, text: lines[line - 1].trim() });
    }
  }
  return findings.sort((a, b) => a.line - b.line || a.column - b.column || a.rule.localeCompare(b.rule));
}

const SOURCE_EXTENSIONS = /\.(?:ts|tsx|js|jsx|mjs|cjs)$/;

function walk(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir).sort()) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) out.push(...walk(full));
    else if (SOURCE_EXTENSIONS.test(name)) out.push(full);
  }
  return out;
}

/**
 * Lints every source file under `srcRoot`. The whole of src/ is scanned (not
 * only elements/ and templates/): time/, runtime/, brand/ and validate/ have no
 * legitimate use for these APIs either, and the boot code waits only on
 * promises (FontFace.load, HTMLImageElement.decode).
 */
export function lintTree(srcRoot: string, displayRoot: string): Finding[] {
  const findings: Finding[] = [];
  for (const file of walk(srcRoot)) {
    const srcPath = relative(srcRoot, file).split(sep).join('/');
    const display = relative(displayRoot, file).split(sep).join('/');
    findings.push(...lintSource(readFileSync(file, 'utf8'), display, srcPath));
  }
  return findings;
}

export function formatFinding(f: Finding): string {
  return `${f.file}:${f.line}:${f.column}  ${f.rule}  ${f.message}\n    ${f.text}`;
}
