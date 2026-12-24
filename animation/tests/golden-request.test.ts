import assert from 'node:assert/strict';
import { test } from 'node:test';
import { parseGoldenRequest } from './golden/request.ts';

const known = ['story', 'story-v2', 'maps-compare', 'maps-timeline'];
const parse = (...args: string[]) => parseGoldenRequest(args, known);

test('golden request: a list of suites, each once, and --update only with their names', () => {
  assert.equal(parse('--jobs', '3').suites, undefined);
  assert.deepEqual(parse('--suite', 'story,maps-compare,story', '--suite', 'story-v2').suites, ['story', 'maps-compare', 'story-v2']);
  const update = parse('--suite', 'story,story-v2', '--update');
  assert.deepEqual([update.suites, update.update], [['story', 'story-v2'], true]);
  assert.throws(() => parse('--update'), /exigem --suite/);
  assert.throws(() => parse('--update', '--suite'), /--suite está sem valor/);
  assert.throws(() => parse('--suite', '--update'), /--suite está sem valor/);
  assert.throws(() => parse('--suite', 'story', '--frames', '0', '--update'), /quadros dourados padrão/);
});

test('golden request: what it does not understand is an error, never ignored', () => {
  assert.throws(() => parse('story'), /argumento desconhecido: story \(o conjunto vai em --suite\)/);
  assert.throws(() => parse('--suit', 'story'), /argumento desconhecido: --suit/);
  assert.throws(() => parse('--suite', 'story,maps'), /«maps»\. Parecidas: maps-compare, maps-timeline/);
  assert.throws(() => parse('--suite', 'story,'), /suite desconhecida: «»/);
  assert.throws(() => parse('--suite', 'story,story-v2', '--frames', '0'), /uma suite só/);
  assert.throws(() => parse('--suite', 'story', '--frames', '0,x'), /números inteiros/);
  assert.deepEqual(parse('--suite', 'story', '--frames', '0,30').frames, [0, 30]);
});
