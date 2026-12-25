// Validator behaviour not covered by the shared fixtures (input decoding and
// limits, composition details). Shared rules belong in fixtures/, not here.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { microsecondsToFrameCeil, microsecondsToFrameFloor, secondsToMicroseconds, wordFrames } from '../src/composition/types.ts';
import { parseJson } from '../src/validate/json.ts';
import { MAX_DOCUMENT_BYTES, validateDocument } from '../src/validate/document.ts';
import { parseRichText } from '../src/validate/props.ts';
import { sha256Hex } from '../src/validate/sha256.ts';
import { createHash } from 'node:crypto';
import { MAX_SCENES } from '../src/composition/types.ts';
import { fixturesRoot, loadContext } from './helpers/fixtures.ts';

const context = () => loadContext(join(fixturesRoot, 'context', 'default.context.json'));
const minimal = () => readFileSync(join(fixturesRoot, 'documents', 'valid', 'title-card-minimal.json'), 'utf8');
const codes = (r: { issues: { code: string; path: string }[] }) => r.issues.map((i) => [i.code, i.path]);

describe('document input', () => {
  test('accepts UTF-8 bytes and ignores a leading BOM', () => {
    const bytes = new TextEncoder().encode(`﻿${minimal()}`);
    const result = validateDocument(bytes, context());
    assert.deepEqual(result.issues, []);
    assert.equal(result.valid, true);
  });

  test('invalid UTF-8 bytes are json.invalid', () => {
    const bytes = new Uint8Array([0x7b, 0xff, 0x7d]);
    assert.deepEqual(codes(validateDocument(bytes, context())), [['json.invalid', '']]);
  });

  test('documents above 2 MiB stop with a single json.invalid', () => {
    const big = minimal().replace('"Abertura"', `"Abertura"${' '.repeat(MAX_DOCUMENT_BYTES)}`);
    assert.deepEqual(codes(validateDocument(big, context())), [['json.invalid', '']]);
  });

  test('duplicate keys are found at any depth, with the key pointer', () => {
    const text = minimal().replace('"title": "Se o oceano tivesse som"', '"title": "a", "title": "b"');
    assert.deepEqual(codes(validateDocument(text, context())), [['json.duplicate_key', '/scenes/0/props/title']]);
  });

  test('JSON Pointer escapes ~ and /', () => {
    const text = minimal().replace('"title": "Se o oceano tivesse som"', '"title": "x", "a/b~c": 1');
    assert.deepEqual(codes(validateDocument(text, context())), [['props.unknown', '/scenes/0/props/a~1b~0c']]);
  });

  test('nesting deeper than 64 levels is json.invalid', () => {
    const deep = `${'['.repeat(70)}${']'.repeat(70)}`;
    assert.equal(parseJson(deep).ok, false);
  });

  test('the 2 MiB limit is counted after a leading BOM', () => {
    const text = minimal();
    const atLimit = `${text.slice(0, -2)}${' '.repeat(MAX_DOCUMENT_BYTES - new TextEncoder().encode(text).length)}${text.slice(-2)}`;
    assert.equal(new TextEncoder().encode(atLimit).length, MAX_DOCUMENT_BYTES);
    assert.equal(validateDocument(`\ufeff${atLimit}`, context()).valid, true);
    assert.equal(validateDocument(new TextEncoder().encode(`\ufeff${atLimit}`), context()).valid, true);
    assert.deepEqual(codes(validateDocument(`\ufeff${atLimit} `, context())), [['json.invalid', '']]);
  });

  test('a raw lone surrogate anywhere in the text is json.invalid, before any other problem', () => {
    const text = minimal().replace('"brand": "pixel",', '"brand": "pixel", "brand": "pixel",').replace('Abertura', 'Abertura \ud800');
    assert.deepEqual(codes(validateDocument(text, context())), [['json.invalid', '']]);
  });

  test('trailing commas and comments are not JSON', () => {
    assert.equal(parseJson('{"a": 1,}').ok, false);
    assert.equal(parseJson('{"a": 1 /* x */}').ok, false);
  });
});

describe('sha256', () => {
  test('known vectors (FIPS 180-4 examples and block boundaries)', () => {
    const hex = (text: string) => sha256Hex(new TextEncoder().encode(text));
    assert.equal(hex(''), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
    assert.equal(hex('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
    assert.equal(hex('abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq'), '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1');
    for (const length of [55, 56, 63, 64, 65, 1000, 100_003]) {
      const bytes = new Uint8Array(length).map((_, i) => (i * 31 + 7) & 0xff);
      assert.equal(sha256Hex(bytes), createHash('sha256').update(bytes).digest('hex'), `length ${length}`);
    }
  });

  test('without documentSha256 in the context the composition carries the hash of the bytes', () => {
    const text = minimal();
    const expected = createHash('sha256').update(text, 'utf8').digest('hex');
    assert.equal(validateDocument(text, context()).composition!.documentSha256, expected);
    const withBom = new TextEncoder().encode(`\ufeff${text}`);
    assert.equal(validateDocument(withBom, context()).composition!.documentSha256, createHash('sha256').update(withBom).digest('hex'));
    assert.equal(validateDocument(text, { ...context(), documentSha256: 'f'.repeat(64) }).composition!.documentSha256, 'f'.repeat(64));
    // The context carries the parsed manifest, not its bytes: no fallback hash.
    assert.equal(validateDocument(text, context()).composition!.manifestSha256, null);
  });
});

describe('composition', () => {
  test('words carry floor/ceil frames from integer microseconds', () => {
    const text = readFileSync(join(fixturesRoot, 'documents', 'valid', 'word-timed-narration.json'), 'utf8');
    const result = validateDocument(text, context());
    const words = result.composition!.words!;
    assert.equal(words.length, 19);
    assert.deepEqual(words[9], { index: 9, text: 'respirar.', startFrame: 72, endFrame: 101 });
    assert.deepEqual(words[12], { index: 12, text: 'carrega', startFrame: 136, endFrame: 150 });
    assert.deepEqual(words[18], { index: 18, text: 'atentamente.', startFrame: 225, endFrame: 250 });
    assert.equal(result.composition!.narration!.transcriptRevisionId, 'd1000000-0000-4000-8000-000000000001');
  });

  test('integer frame math', () => {
    assert.equal(secondsToMicroseconds(3.35), 3_350_000);
    assert.equal(microsecondsToFrameCeil(3_350_000), 101);
    assert.equal(microsecondsToFrameFloor(3_350_000), 100);
    assert.equal(microsecondsToFrameCeil(5_000_000), 150);
    assert.deepEqual(wordFrames(1.0, 1.0), { startFrame: 30, endFrame: 31 });
  });

  test('the stored document is untouched: defaults only exist in the composition', () => {
    const text = minimal();
    const result = validateDocument(text, context());
    const scene = result.composition!.scenes[0];
    assert.equal(scene.kind, 'template');
    if (scene.kind === 'template') assert.equal(scene.props.background, 'bg');
    assert.equal(JSON.parse(text).scenes[0].props.background, undefined);
  });
});

describe('rich text markup', () => {
  test('valid and invalid forms', () => {
    assert.deepEqual(parseRichText('O mar [[guarda]] [[90%]]'), { ok: true, visible: 'O mar guarda 90%', keywords: 2 });
    assert.deepEqual(parseRichText('[a] e ]b['), { ok: true, visible: '[a] e ]b[', keywords: 0 });
    for (const bad of ['[[a [[b]] c]]', '[[]]', 'a]]', '[[a', '[[a\nb]]']) assert.equal(parseRichText(bad).ok, false, bad);
  });
});

describe('horizontal document', () => {
  const formats = () => loadContext(join(fixturesRoot, 'context', 'formats.context.json'));
  const document = (name: string) => JSON.parse(readFileSync(join(fixturesRoot, 'documents', name), 'utf8'));
  const check = (value: unknown) => validateDocument(JSON.stringify(value), formats()).issues;
  const pairs = (value: unknown) => check(value).map((i) => [i.code, i.path]);

  test('takes more scenes than the vertical, up to its own limit', () => {
    const base = document('valid/horizontal-20min.json');
    const scenes = (count: number) => Array.from({ length: count }, (_, i) => {
      const id = (letter: string) => `${letter}0000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`;
      return { ...base.scenes[1], id: id('a'), name: `Cena ${i}`, timing: { durationFrames: 30 }, layers: [{ ...base.scenes[1].layers[0], id: id('b'), endFrame: 30 }] };
    });
    assert.deepEqual(pairs({ ...base, scenes: scenes(MAX_SCENES.horizontal) }), []);
    assert.deepEqual(pairs({ ...base, scenes: scenes(MAX_SCENES.horizontal + 1) }), [['schema.array_length', '/scenes']]);
    assert.deepEqual(pairs({ ...base, width: 1080, height: 1920, scenes: scenes(121) }), [['schema.array_length', '/scenes']]);
  });

  test('a refused element says what to do', () => {
    const [issue] = check(document('invalid/horizontal-vertical-only.json'));
    assert.match(issue.message, /"basic\.text" v1 ainda não tem arranjo para 1920 × 1080/);
    assert.match(issue.hint!, /outro elemento que declare 1920 × 1080 .*ou faça a peça em 1080 × 1920/);
  });
});
