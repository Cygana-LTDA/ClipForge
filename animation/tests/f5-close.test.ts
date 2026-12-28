// F5 closing (agent f5-close-fixes): label.chip v2 and tech-stage.scene v2 (JetBrains Mono chips), intra-scene
// frame props (template.frame_beyond_scene), the static pencil-over-text check of the dev board and the
// overlay alpha flags of the catalog.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { CHIP_FACE_V1, CHIP_FACE_V2 } from '../src/elements/label/chip/chip.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { PEN_OVER_TEXT, templateStaticIssues } from '../src/templates/static-checks.ts';
import { ANNOTATION_STEP_KINDS, textArea } from '../src/templates/dev-board/pen-check.ts';
import { validateDocument } from '../src/validate/document.ts';
import { FRAME_BEYOND_SCENE, SCENE_FRAME_PROPS } from '../src/validate/scene-frames.ts';
import { importTsx } from './helpers/bundle.ts';
import { exampleContext, validateExample } from './helpers/example-context.ts';

interface RenderModule {
  renderFrame(composition: ResolvedComposition, frame: number): string;
}

let manifest: AnimationManifest;
let render: RenderModule;
before(async () => {
  manifest = JSON.parse(generateManifestText());
  render = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
});

function doc(scenes: unknown[]): string {
  return JSON.stringify({ contract: 'clipforge.animation-document', version: 1, width: 1080, height: 1920, fps: 30, brand: 'pixel', scenes });
}

function templateScene(n: number, id: string, version: number, durationFrames: number, props: unknown) {
  return { id: `a0000000-0000-4000-8000-${String(n).padStart(12, '0')}`, name: `Cena ${n}`, kind: 'template', template: { id, version }, timing: { durationFrames }, props };
}

function compose(scenes: unknown[]): ResolvedComposition {
  const result = validateDocument(doc(scenes), exampleContext(manifest));
  assert.ok(result.valid, JSON.stringify(result.issues));
  return result.composition!;
}

describe('chips in JetBrains Mono (label.chip v2, tech-stage.scene v2)', () => {
  test('both versions stay in the catalog with the same props', () => {
    const chips = elementEntries.filter((e) => e.id === 'label.chip');
    assert.deepEqual(chips.map((e) => e.version), [1, 2, 3]);
    assert.deepEqual(chips[0].props, chips[1].props);
    const stages = templateEntries.filter((e) => e.id === 'tech-stage.scene');
    assert.deepEqual(stages.map((e) => e.version), [1, 2, 3, 4]);
    assert.deepEqual(stages[0].props, stages[1].props);
    assert.deepEqual(stages[0].durationRule, stages[1].durationRule);
  });

  test('v1 keeps the display face, v2 uses the mono token', () => {
    assert.deepEqual(CHIP_FACE_V1, { font: 'display', tracking: 0.16 });
    assert.equal(CHIP_FACE_V2.font, 'mono');
    const layer = (version: number) => ({
      id: 'b0000000-0000-4000-8000-000000000001', element: { id: 'label.chip', version }, startFrame: 0, endFrame: 30, z: 0, props: { text: 'Modo overlay', enterFrames: 0 },
    });
    const scene = (version: number) => ({ id: 'a0000000-0000-4000-8000-000000000001', name: 'Chip', kind: 'layers', timing: { durationFrames: 30 }, layers: [layer(version)] });
    const v1 = render.renderFrame(compose([scene(1)]), 10);
    const v2 = render.renderFrame(compose([scene(2)]), 10);
    assert.match(v1, /font-family:&quot;Exo 2&quot;;[^"]*letter-spacing:0.16em/);
    assert.match(v2, /font-family:&quot;JetBrains Mono&quot;;[^"]*letter-spacing:0.04em/);
  });

  test('tech-stage v1 chip labels keep their F4 look, v2 switches to mono', () => {
    const props = { stage: 'devices', labelStyle: 'chip', devices: [{ kind: 'phone', label: 'Modelo A' }, { kind: 'phone', label: 'Modelo B' }] };
    const v1 = render.renderFrame(compose([templateScene(1, 'tech-stage.scene', 1, 120, props)]), 100);
    const v2 = render.renderFrame(compose([templateScene(1, 'tech-stage.scene', 2, 120, props)]), 100);
    assert.ok(!v1.includes('JetBrains Mono'));
    assert.match(v1, /letter-spacing:0.16em/);
    assert.match(v2, /font-family:&quot;JetBrains Mono&quot;;[^"]*letter-spacing:0.04em/);
  });

  test('the tech-stage example uses v2', () => {
    const result = validateExample(manifest, 'tech-stage-demo.json');
    assert.ok(result.valid);
    assert.ok(result.composition!.scenes.every((s) => s.kind !== 'template' || s.template.version === 2));
  });
});

describe('intra-scene frame props (template.frame_beyond_scene)', () => {
  test('every listed pattern names an integer prop of a real template version', () => {
    for (const [key, patterns] of Object.entries(SCENE_FRAME_PROPS)) {
      const [id, version] = key.split('@');
      const entry = templateEntries.find((e) => e.id === id && e.version === Number(version));
      assert.ok(entry, key);
      for (const pattern of patterns) {
        let schema: any = { type: 'object', fields: entry.props };
        for (const segment of pattern.split('/')) schema = segment === '*' ? schema.of : schema.fields[segment];
        assert.equal(schema?.type, 'integer', `${key} ${pattern}`);
      }
    }
  });

  test('a new version of a listed template is listed too, with the same props', () => {
    for (const [key, patterns] of Object.entries(SCENE_FRAME_PROPS)) {
      const id = key.split('@')[0];
      for (const entry of templateEntries.filter((e) => e.id === id)) assert.deepEqual(SCENE_FRAME_PROPS[`${id}@${entry.version}`], patterns, `${id}@${entry.version}`);
    }
  });

  test('a reveal past the end of a real story scene is an error; the last frame is accepted', () => {
    const at = (revealAt: number) => validateDocument(doc([templateScene(1, 'story.hook-reveal', 1, 90, { hook: 'Gancho', reveal: 'A [[resposta]]', revealAt })]), exampleContext(manifest));
    assert.deepEqual(at(90).issues.filter((i) => i.severity === 'error').map((i) => [i.code, i.path]), [[FRAME_BEYOND_SCENE, '/scenes/0/props/revealAt']]);
    assert.ok(at(89).valid);
  });

  test('the default stampAt counts', () => {
    const result = validateDocument(doc([templateScene(1, 'story.myth-truth', 1, 45, { claim: 'Afirmação', verdict: 'myth' })]), exampleContext(manifest));
    assert.deepEqual(result.issues.filter((i) => i.severity === 'error').map((i) => [i.code, i.path]), [[FRAME_BEYOND_SCENE, '/scenes/0/props/stampAt']]);
  });

  test('the F5 examples stay valid', () => {
    for (const name of ['narrative-demo.json', 'curiosity-demo.json', 'dev-board-demo.json', 'keyword-pill-demo.json']) {
      assert.ok(validateExample(manifest, name).valid, name);
    }
  });
});

describe('dev board: pencil over text (static check)', () => {
  const text = { kind: 'text', from: 0, x: 0, y: 0, text: { text: 'Texto que o lápis cobre', size: 64 } };
  const line = (y: number) => ({ kind: 'line', from: 40, x: 0, y: 0, line: { points: [{ x: 0, y }, { x: 800, y }], drawFrames: 30 } });
  const board = (pen: boolean, y: number) => compose([templateScene(1, 'dev-board.scene', 1, 120, { pen, steps: [text, line(y)] })]);

  test('a stroke drawn across a visible text warns once, on the stroke step, at its first frame', () => {
    const issues = templateStaticIssues(board(true, 40));
    assert.equal(issues.length, 1);
    assert.equal(issues[0].code, PEN_OVER_TEXT);
    assert.equal(issues[0].severity, 'warning');
    assert.equal(issues[0].path, '/scenes/0/props/steps/1');
    assert.ok(issues[0].frame >= 40 && issues[0].frame < 120);
  });

  test('no warning without the pencil or away from the text', () => {
    assert.deepEqual(templateStaticIssues(board(false, 40)), []);
    assert.deepEqual(templateStaticIssues(board(true, 900)), []);
  });

  test('the text area of a typed text starts at the step box and grows with the wrapped lines', () => {
    const one = textArea({ kind: 'text', x: 0, y: 0, width: 880, text: { text: 'Curto', size: 64 } } as never)!;
    const two = textArea({ kind: 'text', x: 0, y: 0, width: 300, text: { text: 'Um texto bem mais longo que quebra', size: 64 } } as never)!;
    assert.deepEqual([one.left, one.top], [70, 480]);
    assert.ok(two.bottom - two.top > one.bottom - one.top);
  });

  test('annotations that mark a text on purpose (circle, underline, scribble) never warn (15/12/2026)', () => {
    const annotation = (kind: string) => ({ kind, from: 40, x: 0, y: 0, width: 600, height: 80 });
    for (const kind of ANNOTATION_STEP_KINDS) {
      assert.deepEqual(templateStaticIssues(compose([templateScene(1, 'dev-board.scene', 1, 120, { pen: true, steps: [text, annotation(kind)] })])), [], kind);
    }
    // The pencil writing or drawing over the text still warns, also next to an annotation.
    const mixed = templateStaticIssues(compose([templateScene(1, 'dev-board.scene', 1, 120, { pen: true, steps: [text, annotation('circle'), line(40)] })]));
    assert.deepEqual(mixed.map((issue) => issue.path), ['/scenes/0/props/steps/2']);
  });

  test('the dev-board example lints without pen_over_text (its pencil only circles text)', () => {
    const composition = validateExample(manifest, 'dev-board-demo.json').composition!;
    assert.deepEqual(templateStaticIssues(composition), []);
    // Precondition: the example really draws annotations with the pencil on.
    const scene = composition.scenes[0];
    const props = (scene.kind === 'template' ? scene.props : {}) as { pen?: boolean; steps?: { kind: string }[] };
    assert.equal(props.pen, true);
    assert.ok(props.steps!.some((step) => (ANNOTATION_STEP_KINDS as readonly string[]).includes(step.kind)));
  });
});

describe('overlay alpha flags', () => {
  test('templates paint a full background: none accepts alpha', () => {
    assert.deepEqual(templateEntries.filter((e) => e.constraints.alpha).map((e) => e.id), []);
  });

  test('elements that draw only their own shapes accept alpha; full-frame ones do not', () => {
    const alpha = new Set(elementEntries.filter((e) => e.constraints.alpha).map((e) => e.id));
    for (const id of ['diagram.line-draw', 'diagram.hand-annotation', 'diagram.flowchart', 'text.caption', 'text.typewriter', 'label.chip', 'label.leader-line', 'map.reveal', 'data.line-chart', 'ui.terminal', 'text.title-band']) {
      assert.ok(alpha.has(id), id);
    }
    for (const id of ['basic.solid', 'texture.grain', 'media.image', 'media.ken-burns', 'media.video']) assert.ok(!alpha.has(id), id);
  });
});

describe('lint codes stay in step with the Core', () => {
  test('every TypeScript lint code (static template checks included) is accepted by AnimationLint.Codes', async () => {
    const { readFileSync } = await import('node:fs');
    const { join } = await import('node:path');
    const { LINT_CODES } = await import('../src/lint/types.ts');
    const { repoRoot } = await import('./helpers/fixtures.ts');
    const core = readFileSync(join(repoRoot, 'backend', 'src', 'ClipForge.Core', 'Animation', 'AnimationLint.cs'), 'utf8');
    for (const code of LINT_CODES) assert.ok(core.includes(`"${code}"`), code);
    assert.ok(LINT_CODES.includes(PEN_OVER_TEXT as never));
  });
});
