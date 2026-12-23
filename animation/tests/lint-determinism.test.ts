import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { join } from 'node:path';
import { readFileSync } from 'node:fs';
import { formatFinding, lintSource, lintTree, mask, PUBLISHED_TRANSFORMS, RULES } from '../scripts/lib/determinism.ts';
import { packageRoot } from './helpers/fixtures.ts';

const lint = (source: string, srcPath = 'templates/x/X.tsx') => lintSource(source, `src/${srcPath}`, srcPath);
const rules = (source: string, srcPath?: string) => lint(source, srcPath).map((f) => f.rule);

describe('determinism lint', () => {
  test('flags each forbidden API', () => {
    assert.deepEqual(rules('const t = Date.now();'), ['no-date']);
    assert.deepEqual(rules('const d = new Date();'), ['no-date']);
    assert.deepEqual(rules('const r = Math.random();'), ['no-math-random']);
    assert.deepEqual(rules('const r = Math . random ();'), ['no-math-random']);
    assert.deepEqual(rules('setTimeout(f, 10);'), ['no-set-timeout']);
    assert.deepEqual(rules('window.setInterval(f, 10);'), ['no-set-interval']);
    assert.deepEqual(rules('requestAnimationFrame(tick);'), ['no-request-animation-frame']);
    assert.deepEqual(rules('await fetch(url);'), ['no-fetch']);
    assert.deepEqual(rules('const t = performance.now();'), ['no-performance-now']);
    assert.deepEqual(rules('new XMLHttpRequest();'), ['no-network-api']);
  });

  test('reports file, line and column', () => {
    const [finding] = lint('const a = 1;\n  const b = Math.random();\n');
    assert.equal(finding.file, 'src/templates/x/X.tsx');
    assert.equal(finding.line, 2);
    assert.equal(finding.column, 13);
    assert.match(formatFinding(finding), /^src\/templates\/x\/X\.tsx:2:13 {2}no-math-random /);
  });

  test('ignores comments and string contents', () => {
    assert.deepEqual(rules('// Date.now() is forbidden\n/* setTimeout */\nconst label = "Date de fetch";'), []);
    assert.deepEqual(rules("const s = 'Math.random()';"), []);
    assert.deepEqual(rules('const s = `Math.random() ${value}`;'), []);
  });

  test('still sees code inside template literal substitutions', () => {
    assert.deepEqual(rules('const s = `x ${Math.random()} y`;'), ['no-math-random']);
    assert.deepEqual(rules('const s = `a ${ { k: 1 }.k } b ${Date.now()}`;'), ['no-date']);
  });

  test('does not flag identifiers that only contain the words', () => {
    assert.deepEqual(rules('const updateDate = 1; const prefetch = 2; const mySetTimeout = 3;'), []);
  });

  test('CSS transitions are blocked in frame code, including inside strings', () => {
    assert.deepEqual(rules("const style = { transition: 'opacity 1s' };"), ['no-css-transition']);
    assert.deepEqual(rules('const css = `.a { transition: opacity 1s; }`;'), ['no-css-transition']);
    assert.deepEqual(rules("const style = { transitionDuration: '1s' };", 'elements/a/A.tsx'), ['no-css-transition']);
    // The composition model has a `transition` field: not CSS, outside frame code.
    assert.deepEqual(rules("const scene = { transition: { kind: 'cut' } };", 'runtime/composition.tsx'), []);
  });

  test('a transform written on every frame is blocked; one that ends with the movement is not', () => {
    const moved = '`translateY(${dy.toFixed(3)}px)`';
    assert.deepEqual(rules(`const style = { opacity, transform: ${moved} };`), ['no-resting-transform']);
    assert.deepEqual(rules(`const style = { transform: ${moved}, opacity };`), ['no-resting-transform']);
    for (const ends of [`{ top, ...(dy !== 0 && { transform: ${moved} }) }`, `moving ? { transform: ${moved} } : {}`, `resting ? {} : { transform: ${moved} }`, `{ transform: moving ? ${moved} : undefined }`]) {
      assert.deepEqual(rules(`const style = ${ends};`), [], ends);
    }
    assert.deepEqual(rules("const style = { transform: 'translate(-50%, -50%)' };"), [], 'the same on every frame');
    assert.deepEqual(rules(`const style = { transform: ${moved} };`, 'runtime/x.tsx'), [], 'outside of the frame code');
  });

  test('a published transform stays, one more in the same file does not, and the list has no slack', () => {
    const [path, count] = Object.entries(PUBLISHED_TRANSFORMS)[0];
    const line = 'const s = { transform: `scale(${k})` };\n';
    assert.deepEqual(rules(line.repeat(count), path), []);
    assert.equal(rules(line.repeat(count + 1), path).length, count + 1);
    const rule = { ...RULES.find(({ id }) => id === 'no-resting-transform')!, published: {} };
    for (const [file, published] of Object.entries(PUBLISHED_TRANSFORMS)) {
      assert.equal(lintSource(readFileSync(join(packageRoot, 'src', file), 'utf8'), file, file, [rule]).length, published, file);
    }
  });

  test('allow comment with a reason silences one rule on the next line', () => {
    const source = '// determinism-allow no-date: build metadata, never drawn\nconst d = Date;\nconst e = Date;';
    assert.deepEqual(lint(source).map((f) => f.line), [3]);
    assert.deepEqual(rules('// determinism-allow no-date:\nconst d = Date;'), ['no-date'], 'reason is required');
    assert.deepEqual(rules('// determinism-allow no-fetch: x\nconst d = Date;'), ['no-date'], 'only the named rule');
  });

  test('mask keeps positions', () => {
    const source = 'a /* b\nc */ "d\\"e" `f${g}h`';
    const masked = mask(source);
    assert.equal(masked.code.length, source.length);
    assert.equal(masked.code.split('\n').length, source.split('\n').length);
    assert.ok(masked.code.includes('g'));
    assert.ok(!masked.code.includes('f'));
    assert.ok(masked.codeWithStrings.includes('d\\"e'));
  });

  test('the package sources are clean', () => {
    const findings = lintTree(join(packageRoot, 'src'), packageRoot);
    assert.deepEqual(findings.map(formatFinding), []);
  });
});
