// Runs every shared fixture through the TypeScript validators. The C# validator
// runs the same files; a divergence between the two is a defect.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { validateDocument } from '../src/validate/document.ts';
import { validateManifestText } from '../src/manifest/validate-manifest.ts';
import { fixturesRoot, listExpected, loadContext, trio, type ExpectedFixture } from './helpers/fixtures.ts';

const MESSAGE_REQUIRED = (issue: { message?: string }) => typeof issue.message === 'string' && issue.message.length > 0;

function assertIssues(actual: { severity: string; code: string; path: string; message: string }[], fixture: ExpectedFixture): void {
  const actualSet = [...new Set(actual.map(trio))].sort();
  const expectedSet = [...new Set(fixture.issues.map(trio))].sort();
  assert.deepEqual(actualSet, expectedSet, `issues of ${fixture.name}`);
  // Same trio twice would collapse in a set comparison; keep the output exact.
  assert.equal(actual.length, actualSet.length, `duplicated issue in ${fixture.name}`);
  assert.ok(actual.every(MESSAGE_REQUIRED), 'every issue has a message');
  for (const { path, message } of fixture.issues) if (message !== undefined) assert.equal(actual.find((issue) => issue.path === path)?.message, message);
}

describe('document fixtures', () => {
  for (const folder of ['documents/valid', 'documents/invalid']) {
    for (const fixture of listExpected(folder)) {
      test(fixture.name, () => {
        const context = loadContext(fixture.contextFile!);
        // Fixtures are read as UTF-8 TEXT: several depend on the raw text
        // (duplicate keys, 1e400), which JSON.parse would hide.
        const text = readFileSync(fixture.targetFile, 'utf8');
        const result = validateDocument(text, context);
        assertIssues(result.issues, fixture);
        assert.equal(result.valid, fixture.valid);
        assert.equal(result.valid, !result.issues.some((i) => i.severity === 'error'));
        if (!fixture.valid) {
          assert.equal(result.composition, undefined);
          return;
        }
        const composition = result.composition!;
        assert.ok(composition, 'valid document has a composition');
        assert.equal(composition.durationFrames, fixture.resolved!.durationFrames);
        const resolved = fixture.resolved!;
        if (resolved.version !== undefined) assert.equal(composition.version, resolved.version);
        if (resolved.width !== undefined) assert.deepEqual([composition.width, composition.height], [resolved.width, resolved.height]);
        if ('music' in resolved) assert.deepEqual(composition.music, resolved.music);
        if ('sonify' in resolved) assert.deepEqual(composition.sonify, resolved.sonify);
        assert.equal(composition.destination, resolved.destination);
        assert.equal('destination' in composition, 'destination' in resolved);
        for (const word of resolved.words ?? []) assert.deepEqual(composition.words![word.index], word);
        // A v1 composition keeps its exact v1 shape (no audio keys).
        if (composition.version === 1) assert.ok(!('music' in composition) && !('sonify' in composition));
        assert.equal(composition.scenes.length, fixture.resolved!.scenes.length);
        fixture.resolved!.scenes.forEach((expected, i) => {
          const scene = composition.scenes[i];
          assert.equal(scene.id, expected.id);
          assert.equal(scene.startFrame, expected.startFrame);
          assert.equal(scene.endFrame, expected.endFrame);
          assert.equal(scene.durationFrames, expected.endFrame - expected.startFrame);
          assert.deepEqual(scene.transition, expected.transition ?? { kind: 'cut' });
          if (expected.props !== undefined) {
            assert.equal(scene.kind, 'template');
            if (scene.kind === 'template') assert.deepEqual(scene.props, expected.props);
          }
          if (expected.layers !== undefined) {
            assert.equal(scene.kind, 'layers');
            if (scene.kind === 'layers') {
              assert.deepEqual(
                scene.layers.map((l) => ({ id: l.id, props: l.props })),
                expected.layers,
              );
            }
          }
        });
      });
    }
  }
});

describe('manifest fixtures', () => {
  test('the test manifest validates without issues', () => {
    const text = readFileSync(join(fixturesRoot, 'manifest', 'animation.manifest.json'), 'utf8');
    const result = validateManifestText(text);
    assert.deepEqual(result.issues, []);
    assert.equal(result.valid, true);
  });

  for (const fixture of listExpected('manifest/invalid')) {
    test(fixture.name, () => {
      const result = validateManifestText(readFileSync(fixture.targetFile, 'utf8'));
      assertIssues(result.issues, fixture);
      assert.equal(result.valid, fixture.valid);
    });
  }
});

describe('render-input fixtures', () => {
  // The renderer validates the whole input; here we only check that each
  // example's composition matches what this validator resolves, so the
  // composition shape stays identical across C#, TypeScript and the renderer.
  const sources: Record<string, string> = {
    'draft.json': 'documents/valid/over-90s-warning.json',
    'delivery.json': 'documents/valid/word-timed-narration.json',
    'frame.json': 'documents/valid/all-prop-types.json',
  };
  for (const [inputFile, documentFile] of Object.entries(sources)) {
    test(`render-input/${inputFile} composition`, () => {
      const input = JSON.parse(readFileSync(join(fixturesRoot, 'render-input', inputFile), 'utf8'));
      const context = loadContext(join(fixturesRoot, 'context', 'default.context.json'));
      const result = validateDocument(readFileSync(join(fixturesRoot, documentFile), 'utf8'), {
        ...context,
        revisionId: input.composition.revisionId,
        documentSha256: input.composition.documentSha256,
        manifestSha256: input.composition.manifestSha256,
      });
      assert.equal(result.valid, true);
      assert.deepEqual(JSON.parse(JSON.stringify(result.composition)), input.composition);
    });
  }
});
