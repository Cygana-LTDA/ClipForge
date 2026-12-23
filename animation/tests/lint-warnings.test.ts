/** The warnings that only advise (docs/index.html#animacao-lint): caption over things, tone inside a sentence, credits; and the prop of a side overrun. */
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { elementEntries } from '../src/catalog/entries.ts';
import type { ResolvedComposition } from '../src/composition/types.ts';
import { LayoutLint } from '../src/lint/analyze.ts';
import { CaptionObjectsLint } from '../src/lint/caption-objects.ts';
import { captionToneIssues } from '../src/lint/caption-tone.ts';
import { creditIssues } from '../src/lint/credits.ts';
import { horizontalPlace } from '../src/lint/horizontal-place.ts';
import type { MeasuredObject, MeasuredText, Rect } from '../src/lint/types.ts';
import { headMark, objectMark } from '../src/runtime/object-marks.ts';

const rect = (left: number, top: number, right: number, bottom: number): Rect => ({ left, top, right, bottom });
const text = (lines: Rect[], overrides: Partial<MeasuredText> = {}): MeasuredText => ({
  scene: 0, layer: 0, prop: '/text', place: '/y', role: 'critical', maxLines: null, ordinal: 0, text: 'Título', lines, fontSize: 60, fontWeight: 700,
  color: [255, 255, 255, 1], opacity: 1, clip: null, strokeWidth: 0, ...overrides,
});
const caption = (overrides: Partial<MeasuredText> = {}) => text([rect(200, 1200, 600, 1260)], { layer: 1, prop: '/mode', role: 'caption', text: 'legenda', ...overrides });
const object = (name: string, bounds: Rect, overrides: Partial<MeasuredObject> = {}): MeasuredObject => ({ scene: 0, layer: 0, name, key: false, bounds, opacity: 1, ...overrides });
const captionPath = '/scenes/0/layers/1/props/y';

function covered(frames: { frame: number; texts: MeasuredText[]; objects?: MeasuredObject[] }[]) {
  const lint = new CaptionObjectsLint();
  for (const item of frames) lint.add({ strokes: [], ...item });
  return lint.issues();
}

describe('caption over objects', () => {
  const face = object('rosto do personagem', rect(300, 1000, 600, 1300), { key: true });

  test('a face is covered even when nothing moves, and only from a real share of it', () => {
    const [issue, ...rest] = covered([{ frame: 0, texts: [caption()], objects: [face] }]);
    assert.equal(rest.length, 0);
    assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.caption.object_overlap', captionPath, 0]);
    assert.match(issue.message, /A legenda cobre rosto do personagem/);
    assert.deepEqual(covered([{ frame: 0, texts: [caption()], objects: [{ ...face, bounds: rect(560, 1000, 900, 1300) }] }]), []);
    assert.deepEqual(covered([{ frame: 0, texts: [caption({ opacity: 0.05 })], objects: [face] }]), []);
  });

  test('another text is covered; a decorative one is not', () => {
    const under = [rect(250, 1190, 500, 1250)];
    assert.match(covered([{ frame: 3, texts: [caption(), text(under)] }])[0].message, /o texto "Título" \(\/scenes\/0\/layers\/0\/props\/text\)/);
    assert.deepEqual(covered([{ frame: 3, texts: [caption(), text(under, { role: 'decorative' })] }]), []);
  });

  test('something that moves in its world passes under it; what only the camera moves does not', () => {
    const box = object('balão', rect(210, 1190, 400, 1280), { behind: { [captionPath]: 0.4 }, at: [0, 0, 0] });
    const at = (frame: number, place: number[] | undefined, bounds = box.bounds) => ({ frame, texts: [caption()], objects: [{ ...box, bounds, ...(place ? { at: place } : {}) }] });
    const [issue] = covered([at(10, [0, 0, 0]), at(20, [0, 90, 0])]);
    assert.match(issue.message, /passa por baixo da legenda: balão/);
    assert.deepEqual(covered([at(10, [0, 0, 0]), at(20, [0, 0, 0], rect(0, 1190, 190, 1280))]), []);
    assert.deepEqual(covered([at(10, [0, 0, 0]), at(40, [0, 90, 0])]), [], 'samples too far apart');
    const flat = ({ at: _, ...rest }: MeasuredObject) => rest;
    const page = (frame: number, left: number) => ({ frame, texts: [caption()], objects: [flat({ ...box, bounds: rect(left, 1190, left + 190, 1280) })] });
    assert.equal(covered([page(10, 210), page(20, 330)]).length, 1, 'without a world, the frame tells');
    assert.deepEqual(covered([page(10, 210), page(20, 220)]), []);
  });

  test('one warning per caption, what stays covered first', () => {
    const ball = (frame: number, y: number) => object('bola', rect(200, 1200, 300, 1260), { behind: { [captionPath]: 0.9 }, at: [0, y, 0] });
    const issues = covered([0, 10].map((frame) => ({ frame, texts: [caption()], objects: [face, ball(frame, frame * 9)] })));
    assert.equal(issues.length, 1);
    assert.match(issues[0].message, /cobre rosto/);
    assert.match(issues[0].actual!, /bola passa por baixo/);
  });

  test('the marks say the name and the part that counts, in px of the frame', () => {
    assert.deepEqual(objectMark({ name: 'hd' }), { 'data-cf-object': 'hd' });
    assert.equal(headMark({ left: 100, top: 200 }, { x: 500, y: 1200 }, 1000)['data-cf-object-box'], '230 0 340 360');
  });
});

describe('caption tone', () => {
  const layer = (tone: string | undefined, startFrame: number, endFrame: number, mode = 'pill') => ({ id: `c${startFrame}`, element: { id: 'text.caption', version: 2 }, startFrame, endFrame, props: { mode, ...(tone ? { tone } : {}) } });
  const composition = (said: string[], layers: unknown[]) => ({
    fps: 30,
    words: said.map((word, index) => ({ index, text: word, startFrame: index * 10, endFrame: index * 10 + 9 })),
    scenes: [{ kind: 'layers', startFrame: 0, durationFrames: 100, layers }],
  }) as unknown as ResolvedComposition;

  test('warns only when the change falls inside a sentence', () => {
    const cut = [layer('problem', 0, 20), layer('solution', 20, 40)];
    const [issue] = captionToneIssues(composition(['O', 'cabo', 'solta', 'sempre.'], cut));
    assert.deepEqual([issue.severity, issue.code, issue.path, issue.frame], ['warning', 'lint.caption.tone_mid_sentence', '/scenes/0/layers/1/props/tone', 20]);
    assert.deepEqual(captionToneIssues(composition(['O', 'cabo.', 'Agora', 'fica.'], cut)), []);
    assert.deepEqual(captionToneIssues(composition(['O', 'cabo?»', 'Agora', 'fica.'], cut)), []);
  });

  test('says nothing without a change, without tone, or in a transcript without punctuation', () => {
    const said = ['O', 'cabo', 'solta', 'sempre.'];
    assert.deepEqual(captionToneIssues(composition(said, [layer('problem', 0, 20), layer('problem', 20, 40)])), []);
    assert.deepEqual(captionToneIssues(composition(said, [layer(undefined, 0, 20), layer('solution', 20, 40)])), []);
    assert.deepEqual(captionToneIssues(composition(['O', 'cabo', 'solta', 'sempre'], [layer('problem', 0, 20), layer('solution', 20, 40)])), []);
  });
});

test('the penguin asks for its credit once for the piece, with the text ready', () => {
  const client = (who: string) => ({ id: who, element: { id: 'character.client', version: 2 }, startFrame: 5, endFrame: 60, props: { who } });
  const scene = (startFrame: number, ...who: string[]) => ({ kind: 'layers', startFrame, layers: who.map(client) });
  const issues = creditIssues({ scenes: [scene(0, 'gecko'), scene(60, 'gecko', 'penguin'), scene(120, 'penguin')] } as unknown as ResolvedComposition);
  assert.deepEqual(issues.map(({ severity, code, path, frame }) => [severity, code, path, frame]), [['warning', 'lint.credit.required', '/scenes/1/layers/1/props/who', 65]]);
  assert.match(issues[0].message, /«Tux, por Larry Ewing e The GIMP»/);
  assert.deepEqual(creditIssues({ scenes: [scene(0, 'gecko')] } as unknown as ResolvedComposition), []);
});

describe('prop of a side overrun', () => {
  const composition = (id: string, version = 1) => ({ scenes: [{ kind: 'layers', layers: [{ element: { id, version } }] }] }) as unknown as ResolvedComposition;
  const pathOf = (id: string, line: Rect, overrides: Partial<MeasuredText> = {}) => {
    const lint = new LayoutLint(horizontalPlace(composition(id)));
    lint.add({ frame: 0, texts: [text([line], overrides)], strokes: [] }, null);
    return lint.issues().find((issue) => issue.code === 'lint.safe_area.minimum')?.path;
  };
  const props = '/scenes/0/layers/0/props';
  const [wide, low] = [rect(-90, 900, 400, 960), rect(300, 1850, 700, 1910)];

  test('the x next to the y, when the element has one; the y stays for a vertical overrun', () => {
    assert.equal(pathOf('data.progress-ring', wide), `${props}/x`);
    assert.equal(pathOf('data.progress-ring', low), `${props}/y`);
  });

  test('without a sideways prop, the text itself; a mark that is not vertical stays', () => {
    const entry = elementEntries.find((item) => 'y' in item.props && 'text' in item.props && !['x', 'left', 'width', 'maxWidth'].some((name) => name in item.props))!;
    assert.equal(pathOf(entry.id, wide), `${props}/text`);
    assert.equal(pathOf('data.progress-ring', wide, { place: '/layout' }), `${props}/layout`);
  });

  test('an unknown element keeps the place of its mark', () => assert.equal(pathOf('nada.disso', wide), `${props}/y`));
});
