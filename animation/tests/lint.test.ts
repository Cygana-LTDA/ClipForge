// Pure math of the layout lint (src/lint): WCAG luminance and contrast, safe
// areas, line grouping, the layout analyzer over crafted measurements, flash
// counting, static segments and the empty first frame. The DOM side
// (measure.ts) runs in the browser and is covered by the opt-in E2E lint run.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { importTsx } from './helpers/bundle.ts';
import {
  CAPTION_CONSERVATIVE_MARGINS,
  CONSERVATIVE_MARGINS,
  CONTRAST_NORMAL,
  CONTRAST_WARNING_BAND,
  MINIMUM_MARGINS,
  SMALL_TEXT_WARNING_PX,
  contrastMinimum,
  contrastRatio,
  groupLines,
  layoutScale,
  lintRuler,
  marginOverrun,
  pixelContrast,
  quantile,
  relativeLuminance,
  withQuads,
  withStrokeQuad,
  worstOverrun,
} from '../src/lint/math.ts';
import { ENTRANCE_WINDOW_FRAMES, LayoutLint, isEntranceOvershoot, sortIssues, textPath } from '../src/lint/analyze.ts';
import { stampState } from '../src/templates/story/timing.ts';
import {
  FlashDetector,
  MotionLint,
  StaticDetector,
  blockLuminance,
  contentFraction,
  type BlockGrid,
} from '../src/lint/motion.ts';
import type { Destination } from '../src/composition/types.ts';
import type { FrameMeasurement, LintIssue, MeasuredStroke, MeasuredText, PixelImage, Rect } from '../src/lint/types.ts';
import { joinPointer, textMark } from '../src/runtime/text-marks.ts';

const hex = (value: string): [number, number, number] => [
  Number.parseInt(value.slice(1, 3), 16),
  Number.parseInt(value.slice(3, 5), 16),
  Number.parseInt(value.slice(5, 7), 16),
];
const lum = (value: string) => relativeLuminance(...hex(value));

function solid(width: number, height: number, color: string): PixelImage {
  const [r, g, b] = hex(color);
  const data = new Uint8Array(width * height * 3);
  for (let i = 0; i < width * height; i++) data.set([r, g, b], i * 3);
  return { width, height, channels: 3, data };
}

function text(overrides: Partial<MeasuredText> & { lines: Rect[] }): MeasuredText {
  return {
    scene: 0,
    layer: null,
    prop: '/title',
    place: null,
    role: 'critical',
    maxLines: null,
    ordinal: 0,
    text: 'Título',
    fontSize: 60,
    fontWeight: 700,
    color: [255, 255, 255, 1],
    opacity: 1,
    clip: null,
    strokeWidth: 0,
    ...overrides,
  };
}

const box = (left: number, top: number, right: number, bottom: number): Rect => ({ left, top, right, bottom });

function frame(frameNumber: number, texts: MeasuredText[], strokes: MeasuredStroke[] = []): FrameMeasurement {
  return { frame: frameNumber, texts, strokes };
}

function lint(frames: FrameMeasurement[], background: PixelImage | null = solid(1080, 1920, '#000000'), destination?: Destination): LintIssue[] {
  const layout = new LayoutLint(undefined, destination);
  for (const item of frames) layout.add(item, background);
  return layout.issues();
}

const codes = (issues: LintIssue[]) => issues.map((issue) => `${issue.severity} ${issue.code} ${issue.path}`).sort();

describe('WCAG luminance and contrast', () => {
  test('relative luminance of black, white and mid grays', () => {
    assert.equal(lum('#000000'), 0);
    assert.equal(lum('#FFFFFF'), 1);
    // #777777 on white is the classic 4.48:1 just below AA.
    assert.ok(Math.abs(contrastRatio(lum('#777777'), 1) - 4.48) < 0.01);
    assert.ok(Math.abs(contrastRatio(lum('#767676'), 1) - 4.54) < 0.01);
    assert.equal(contrastRatio(1, 0), 21);
    assert.equal(contrastRatio(0, 1), 21);
  });

  test('alpha composites the text over each background pixel', () => {
    assert.equal(pixelContrast([255, 255, 255], 1, [0, 0, 0]), 21);
    assert.equal(pixelContrast([255, 255, 255], 0, [0, 0, 0]), 1);
    const half = pixelContrast([255, 255, 255], 0.5, [0, 0, 0]);
    assert.ok(half > 4 && half < 6, String(half));
  });

  test('large text is 66 px, or 52 px bold, in frame pixels', () => {
    assert.equal(contrastMinimum(40, 800), 4.5);
    assert.equal(contrastMinimum(52, 700), 3);
    assert.equal(contrastMinimum(52, 600), 4.5);
    assert.equal(contrastMinimum(66, 400), 3);
  });

  test('quantile uses the lower rank', () => {
    assert.equal(quantile([5, 1, 3, 2, 4], 0), 1);
    assert.equal(quantile([5, 1, 3, 2, 4], 0.1), 1);
    assert.equal(quantile([5, 1, 3, 2, 4], 0.5), 3);
    assert.ok(Number.isNaN(quantile([], 0.5)));
  });
});

describe('safe areas and lines', () => {
  test('overrun per margin', () => {
    const overrun = marginOverrun(box(40, 100, 960, 1652), MINIMUM_MARGINS);
    assert.deepEqual(overrun, { top: 20, bottom: 72, left: 8, right: 10 });
    assert.equal(worstOverrun(overrun), 72);
    // Organic zones of 15/12/2026: critical text from y 200 to 1380, captions down to 1460, x 70–880.
    assert.deepEqual(CONSERVATIVE_MARGINS, { top: 200, bottom: 540, left: 70, right: 200 });
    assert.deepEqual(CAPTION_CONSERVATIVE_MARGINS, { top: 200, bottom: 460, left: 70, right: 200 });
    assert.deepEqual(MINIMUM_MARGINS, { top: 120, bottom: 340, left: 48, right: 130 });
    assert.equal(worstOverrun(marginOverrun(box(70, 200, 880, 1380), CONSERVATIVE_MARGINS)), 0);
    assert.equal(worstOverrun(marginOverrun(box(70, 200, 880, 1390), CONSERVATIVE_MARGINS)), 10);
  });

  test('client rects become rendered lines', () => {
    const lines = groupLines([box(100, 10, 200, 50), box(200, 12, 300, 48), box(100, 60, 260, 100), box(0, 0, 0.2, 5), box(90, 110, 150, 150)]);
    assert.equal(lines.length, 3);
    assert.deepEqual(lines[0], box(100, 10, 300, 50));
  });

  test('text marks build escaped pointers and only the attributes given', () => {
    assert.equal(joinPointer('/metrics/2', 'title'), '/metrics/2/title');
    assert.equal(joinPointer('', 'a/b', 'c~d'), '/a~1b/c~0d');
    assert.deepEqual(textMark({ prop: '/title', role: 'critical' }), { 'data-cf-text': '/title' });
    assert.deepEqual(textMark({ prop: '/x', place: '/layout', role: 'secondary', maxLines: 2 }), {
      'data-cf-text': '/x',
      'data-cf-place': '/layout',
      'data-cf-role': 'secondary',
      'data-cf-max-lines': '2',
    });
    assert.deepEqual(textMark(undefined), {});
  });
});

describe('layout analyzer', () => {
  test('text below y 1580 is a minimum error at the place pointer; between 1380 and 1580 a conservative warning', () => {
    const issues = lint([
      frame(0, [
        text({ prop: '/metrics/0/dataRef', place: '/layout', lines: [box(400, 1600, 680, 1660)] }),
        text({ prop: '/xFormat', place: '/layout', ordinal: 0, lines: [box(480, 1400, 600, 1440)] }),
        text({ prop: '/pillText', lines: [box(200, 150, 880, 230)] }),
      ]),
    ]);
    assert.deepEqual(codes(issues), [
      'error lint.safe_area.minimum /scenes/0/props/layout',
      'warning lint.safe_area.conservative /scenes/0/props/layout',
      'warning lint.safe_area.conservative /scenes/0/props/pillText',
    ]);
    const minimum = issues.find((issue) => issue.code === 'lint.safe_area.minimum')!;
    assert.equal(minimum.frame, 0);
    assert.match(minimum.actual!, /base 260/);
  });

  test('critical text above y 1380 passes; the old ad zone (y 1240, top 290) no longer warns', () => {
    assert.deepEqual(lint([frame(0, [text({ lines: [box(100, 205, 880, 260)] }), text({ prop: '/b', lines: [box(100, 1300, 880, 1378)] })])]), []);
    assert.deepEqual(codes(lint([frame(0, [text({ lines: [box(100, 190, 880, 260)] })])])), ['warning lint.safe_area.conservative /scenes/0/props/title']);
  });

  test('in an ad the warning uses the area no interface covers, for text and caption alike', () => {
    const at = (role: MeasuredText['role'], ...rect: Parameters<typeof box>) => lint([frame(0, [text({ role, lines: [box(...rect)] })])], undefined, 'ad').map(({ code, severity }) => `${severity} ${code}`);
    for (const role of ['critical', 'caption'] as const) {
      assert.deepEqual(at(role, 120, 288, 780, 1248), []);
      for (const rect of [[120, 270, 780, 340], [120, 1200, 780, 1260], [100, 300, 780, 360], [120, 300, 800, 360]] as const) assert.deepEqual(at(role, ...rect), ['warning lint.safe_area.ad'], String(rect));
    }
    assert.deepEqual(at('secondary', 100, 300, 800, 360), []);
    assert.deepEqual(at('critical', 40, 300, 780, 360), ['error lint.safe_area.minimum']);
    // Without the field, nothing here is said about ads.
    assert.deepEqual(lint([frame(0, [text({ lines: [box(100, 270, 800, 1260)] })])]), []);
  });

  test('captions go down to y 1460, secondary text has no conservative warning, decorative text no contrast', () => {
    assert.deepEqual(codes(lint([frame(5, [text({ prop: '/caption', role: 'caption', lines: [box(100, 1400, 880, 1480)] })])])), [
      'warning lint.safe_area.conservative /scenes/0/props/caption',
    ]);
    const issues = lint([
      frame(5, [
        text({ prop: '/caption', role: 'caption', lines: [box(100, 1370, 880, 1458)] }),
        text({ prop: '/axis', role: 'secondary', lines: [box(100, 1400, 300, 1440)] }),
        text({ prop: '/ghost', role: 'decorative', color: [20, 20, 20, 1], lines: [box(100, 600, 900, 800)] }),
      ]),
    ]);
    assert.deepEqual(issues, []);
  });

  test('a sub-pixel overrun is a rounding artifact, not a safe-area issue (1 px tolerance)', () => {
    // A centered axis label measured at x 47.76 in the DataSound safe layout (E2E).
    assert.deepEqual(lint([frame(0, [text({ role: 'secondary', lines: [box(47.76, 1254, 112, 1285)] })])]), []);
    assert.deepEqual(codes(lint([frame(0, [text({ role: 'secondary', lines: [box(46.5, 1254, 112, 1285)] })])])), [
      'error lint.safe_area.minimum /scenes/0/props/title',
    ]);
  });

  test('worst occurrence wins and keeps its frame', () => {
    const issues = lint([
      frame(0, [text({ lines: [box(400, 1590, 680, 1600)] })]),
      frame(10, [text({ lines: [box(400, 1700, 680, 1760)] })]),
      frame(20, [text({ lines: [box(400, 1600, 680, 1650)] })]),
    ]);
    const minimum = issues.filter((issue) => issue.code === 'lint.safe_area.minimum');
    assert.equal(minimum.length, 1);
    assert.equal(minimum[0].frame, 10);
    assert.equal(minimum[0].path, '/scenes/0/props/title');
  });

  test('size uses the largest size the text reaches (a scale-in is not an error)', () => {
    const scaleIn = lint([frame(0, [text({ fontSize: 10, lines: [box(400, 800, 600, 840)] })]), frame(10, [text({ fontSize: 40, lines: [box(400, 800, 600, 840)] })])]);
    assert.deepEqual(scaleIn, []);
    const small = lint([frame(3, [text({ prop: '/text', layer: 2, fontSize: 20, lines: [box(400, 800, 600, 840)] })])]);
    assert.deepEqual(codes(small), ['error lint.text.too_small /scenes/0/layers/2/props/text']);
  });

  test('critical text and captions below 32 px are a warning; 24 px stays the error; secondary text is exempt', () => {
    assert.equal(SMALL_TEXT_WARNING_PX, 32);
    const at = (fontSize: number, role: MeasuredText['role']) => codes(lint([frame(0, [text({ role, fontSize, lines: [box(300, 900, 800, 930)] })])]));
    assert.deepEqual(at(30, 'critical'), ['warning lint.text.small /scenes/0/props/title']);
    assert.deepEqual(at(31.5, 'caption'), ['warning lint.text.small /scenes/0/props/title']);
    assert.deepEqual(at(32, 'critical'), []);
    assert.deepEqual(at(26, 'secondary'), []);
    assert.deepEqual(at(26, 'decorative'), []);
    // Below 24 px only the error is reported, never both.
    assert.deepEqual(at(22, 'critical'), ['error lint.text.too_small /scenes/0/props/title']);
    // The largest size the text reaches decides, as for the error: a 20 → 40 px scale-in passes.
    assert.deepEqual(codes(lint([frame(0, [text({ fontSize: 20, lines: [box(300, 900, 800, 930)] })]), frame(10, [text({ fontSize: 40, lines: [box(300, 900, 800, 930)] })])])), []);
  });

  test('rendered lines over maxLines and text cut by its box are overflow errors', () => {
    const lines = lint([frame(0, [text({ maxLines: 2, lines: [box(300, 700, 800, 740), box(300, 750, 800, 790), box(300, 800, 700, 840)] })])]);
    assert.deepEqual(codes(lines), ['error lint.text.overflow /scenes/0/props/title']);
    assert.equal(lines[0].actual, '3 linhas');
    const clipped = lint([frame(0, [text({ prop: '/pillText', clip: box(200, 150, 880, 234), lines: [box(180, 170, 900, 214)] })])]);
    assert.deepEqual(codes(clipped).filter((code) => code.includes('overflow')), ['error lint.text.overflow /scenes/0/props/pillText']);
    // Text cut only by the frame edge is the safe area's problem, not an overflow.
    const edge = lint([frame(0, [text({ clip: box(0, 0, 1080, 1920), lines: [box(400, 1880, 600, 1960)] })])]);
    assert.deepEqual(codes(edge), ['error lint.safe_area.minimum /scenes/0/props/title']);
  });

  test('contrast is measured against the rendered background: error below the minimum, warning within +0.5', () => {
    const black = solid(1080, 1920, '#000000');
    const gray = lint([frame(0, [text({ prop: '/xFormat', role: 'secondary', fontSize: 26, fontWeight: 600, color: [...hex('#5C5C5C'), 1], lines: [box(400, 900, 600, 930)] })])], black);
    assert.deepEqual(codes(gray), ['error lint.contrast.low /scenes/0/props/xFormat']);
    assert.match(gray[0].actual!, /^3\.\d+:1/);
    // #6E6E6E on black is ~4.0:1 → below 4.5 (normal) but above 3 + 0.5 (large).
    const large = lint([frame(0, [text({ fontSize: 92, color: [...hex('#6E6E6E'), 1], lines: [box(300, 900, 800, 990)] })])], black);
    assert.deepEqual(large, []);
    // #8A8A8A ≈ 6.1:1 passes; #7A7A7A ≈ 4.9:1 is near 4.5.
    // Secondary role: these 24 px texts test contrast, not the small-text warning of critical text.
    assert.deepEqual(lint([frame(0, [text({ role: 'secondary', fontSize: 24, fontWeight: 500, color: [...hex('#8A8A8A'), 1], lines: [box(300, 900, 800, 930)] })])], black), []);
    const near = lint([frame(0, [text({ role: 'secondary', fontSize: 24, fontWeight: 500, color: [...hex('#7A7A7A'), 1], lines: [box(300, 900, 800, 930)] })])], black);
    assert.deepEqual(codes(near), ['warning lint.contrast.near /scenes/0/props/title']);
  });

  test('line-chart axis labels not reached yet pass contrast with margin on the DataSound background', async () => {
    const { CHART_INK } = await importTsx<{ CHART_INK: Record<'tickPassed' | 'tickLabelFuture', string> }>(
      'src/elements/data/line-chart/ink.ts',
    );
    // The E2E lint measured the old #5C5C5C label at 2.93:1, i.e. a rendered
    // background of luminance ~0.0036 (black plus grain) ≈ #0C0C0C.
    const measured = solid(1080, 1920, '#0C0C0C');
    const label = CHART_INK.tickLabelFuture;
    assert.ok(contrastRatio(lum(label), lum('#0C0C0C')) >= CONTRAST_NORMAL + CONTRAST_WARNING_BAND);
    assert.deepEqual(lint([frame(0, [text({ prop: '/xFormat', role: 'secondary', fontSize: 26, fontWeight: 600, color: [...hex(label), 1], lines: [box(400, 900, 600, 930)] })])], measured), []);
    // Still visibly dimmer than the labels the line already passed.
    assert.ok(lum(label) < lum(CHART_INK.tickPassed) / 2);
  });

  test('contrasts read ahead of time say the same as the capture', () => {
    const background = solid(1080, 1920, '#dddddd');
    const texts = [text({ lines: [box(100, 500, 600, 600)] }), text({ prop: '/hidden', opacity: 0, lines: [box(100, 700, 600, 800)] }), text({ prop: '/ornament', role: 'decorative', lines: [box(100, 900, 600, 1000)] })];
    const [direct, ahead] = [new LayoutLint(), new LayoutLint()];
    const contrasts = ahead.contrasts(texts, background);
    assert.deepEqual(contrasts.map((contrast) => contrast !== null), [true, false, false]);
    direct.add(frame(0, texts), background);
    ahead.add(frame(0, texts), contrasts);
    assert.ok(direct.issues().some(({ code }) => code === 'lint.contrast.low'));
    assert.deepEqual(ahead.issues(), direct.issues());
  });

  test('contrast skips fade-in samples and reads the background behind the line boxes only', () => {
    const black = solid(1080, 1920, '#000000');
    const fading = lint([
      frame(0, [text({ opacity: 0.15, lines: [box(300, 900, 800, 960)] })]),
      frame(10, [text({ opacity: 1, lines: [box(300, 900, 800, 960)] })]),
    ], black);
    assert.deepEqual(fading, []);
    // White pill behind black text: the text box is inside the white area.
    const pill = solid(1080, 1920, '#000000');
    for (let y = 150; y < 234; y++) for (let x = 189; x < 891; x++) pill.data.set([255, 255, 255], (y * 1080 + x) * 3);
    const contrast = (issues: LintIssue[]) => codes(issues).filter((code) => code.includes('contrast'));
    assert.deepEqual(contrast(lint([frame(0, [text({ prop: '/pillText', color: [0, 0, 0, 1], fontSize: 44, lines: [box(300, 170, 780, 214)] })])], pill)), []);
    assert.deepEqual(contrast(lint([frame(0, [text({ prop: '/pillText', color: [0, 0, 0, 1], fontSize: 44, lines: [box(300, 300, 780, 344)] })])], pill)), [
      'error lint.contrast.low /scenes/0/props/pillText',
    ]);
  });

  test('a tilted text is read inside its own slanted lines, at the size its sides give', () => {
    // Line of 400 x 50 turned 45 degrees around (540, 960) on a white plate of the same shape, over black.
    const turn = (x: number, y: number) => [540 + (x - y) * Math.SQRT1_2, 960 + (x + y) * Math.SQRT1_2];
    const quad = [turn(-200, -25), turn(200, -25), turn(200, 25), turn(-200, 25)].flat();
    const plate = solid(1080, 1920, '#000000');
    for (let y = 700; y < 1220; y++) for (let x = 280; x < 800; x++) {
      const [dx, dy] = [x + 0.5 - 540, y + 0.5 - 960];
      if (Math.abs(dx + dy) * Math.SQRT1_2 <= 204 && Math.abs(dy - dx) * Math.SQRT1_2 <= 29) plate.data.set([255, 255, 255], (y * 1080 + x) * 3);
    }
    const upright = text({ color: [0, 0, 0, 1], fontSize: 280, strokeWidth: 21, lines: [box(381, 801, 699, 1119)], tilted: { nodes: 1, fontHeight: 50, fontSize: 44, strokeWidth: 3 } });
    assert.deepEqual(codes(lint([frame(0, [upright])], plate)), ['error lint.contrast.low /scenes/0/props/title']);
    const real = withQuads(upright, [[quad]]);
    assert.ok(Math.abs(real.fontSize - 44) < 1e-9 && Math.abs(real.strokeWidth - 3) < 1e-9);
    assert.deepEqual(lint([frame(0, [real])], plate), []);
    // The same slanted line over the ground alone is still an error, and a mirrored one is read the same way.
    assert.deepEqual(codes(lint([frame(0, [real])])), ['error lint.contrast.low /scenes/0/props/title']);
    const mirrored = withQuads(upright, [[[...quad.slice(2, 4), ...quad.slice(0, 2), ...quad.slice(6, 8), ...quad.slice(4, 6)]]]);
    assert.deepEqual(lint([frame(0, [mirrored])], plate), []);
    // No answer from the browser: the upright measurement stands.
    assert.equal(withQuads(upright, [[]]), upright);
  });

  test('a tilted border is as thick as it is drawn across each side, and an SVG stroke as its projection says there', () => {
    const base = { scene: 0, layer: null, tag: 'div', ordinal: 0, width: 99, bounds: box(0, 0, 200, 200), opacity: 1 };
    const border = (horizontal: number, vertical: number): MeasuredStroke => ({ ...base, kind: 'border', tilted: { element: 0, boxWidth: 200, boxHeight: 100, sides: { horizontal, vertical } } });
    const width = (stroke: MeasuredStroke, corners: number[]) => withStrokeQuad(stroke, corners).width;
    // A plate of 200 x 100 lying down to half its height: top and bottom thin out, the sides do not.
    const flat = [0, 0, 200, 0, 200, 50, 0, 50];
    assert.equal(width(border(4, 0), flat), 2);
    assert.equal(width(border(4, 4), flat), 4);
    // Turned 90 degrees it keeps its borders, and an answer the browser did not give keeps the estimate.
    assert.equal(width(border(4, 0), [100, 0, 100, 200, 0, 200, 0, 0]), 4);
    assert.equal(width(border(4, 0), []), 99);
    // The far edge of this plate is half as long as the near one: the same stroke is thinner there.
    const receding = [50, 0, 150, 0, 200, 100, 0, 100];
    const mark = (x: number, y: number): MeasuredStroke => ({ ...base, kind: 'svg', tilted: { element: 0, boxWidth: 200, boxHeight: 100, mark: { width: 4, x, y } } });
    assert.ok(Math.abs(width(mark(20, 30), [0, 0, 400, 0, 400, 200, 0, 200]) - 8) < 1e-9);
    // Far edge: 1/2 across and 1/2 along, mean 1/2. Near edge: 1 across and 2 along, mean √2.
    assert.ok(Math.abs(width(mark(100, 0), receding) - 2) < 1e-9);
    assert.ok(Math.abs(width(mark(100, 100), receding) - 4 * Math.SQRT2) < 1e-9);
  });

  test('thin strokes block; strokes are judged at their widest sample', () => {
    const stroke = (frameNumber: number, width: number, ordinal = 0): FrameMeasurement =>
      frame(frameNumber, [], [{ scene: 1, layer: 0, kind: 'svg', tag: 'path', ordinal, width, bounds: box(100, 600, 900, 900), opacity: 1 }]);
    assert.deepEqual(codes(lint([stroke(0, 2)])), ['error lint.stroke.too_thin /scenes/1/layers/0/props']);
    assert.deepEqual(lint([stroke(0, 1), stroke(5, 3)]), []);
    assert.deepEqual(lint([frame(0, [], [{ scene: 0, layer: null, kind: 'svg', tag: 'line', ordinal: 0, width: 1, bounds: box(0, 0, 10, 10), opacity: 0.05 }])]), []);
  });

  test('frame 0 text is recorded for the hook rule; paths use the scene and layer indexes', () => {
    const layout = new LayoutLint();
    layout.add(frame(0, [text({ lines: [box(300, 900, 800, 960)] })]), null);
    assert.equal(layout.firstFrameHasText, true);
    const empty = new LayoutLint();
    empty.add(frame(0, [text({ opacity: 0, lines: [box(300, 900, 800, 960)] })]), null);
    assert.equal(empty.firstFrameHasText, false);
    assert.equal(textPath({ scene: 3, layer: 1, prop: '/text' }), '/scenes/3/layers/1/props/text');
    assert.equal(textPath({ scene: 3, layer: null, prop: null }), '/scenes/3/props');
  });

  test('issues sort errors first, then by code, path and frame', () => {
    const issue = (severity: 'error' | 'warning', code: LintIssue['code'], path: string, frameNumber: number): LintIssue => ({ severity, code, path, frame: frameNumber, message: 'm' });
    const sorted = sortIssues([
      issue('warning', 'lint.static_segment', '/scenes/0', 0),
      issue('error', 'lint.text.overflow', '/scenes/0/props/b', 3),
      issue('error', 'lint.flash', '/scenes/1', 9),
      issue('error', 'lint.text.overflow', '/scenes/0/props/a', 5),
    ]);
    assert.deepEqual(sorted.map((item) => item.path), ['/scenes/1', '/scenes/0/props/a', '/scenes/0/props/b', '/scenes/0']);
  });
});

function grid(values: number[] | number, cols = 27, rows = 48): BlockGrid {
  const data = new Float32Array(cols * rows);
  if (typeof values === 'number') data.fill(values);
  else data.set(values);
  return { cols, rows, values: data };
}

/** Grid where only the blocks inside [x0, x1) × [y0, y1) have `inside`. */
function region(outside: number, inside: number, x0: number, y0: number, x1: number, y1: number): BlockGrid {
  const g = grid(outside);
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) g.values[y * g.cols + x] = inside;
  return g;
}

describe('flash counting (WCAG 2.3.1 general flash)', () => {
  test('full-frame black/white alternation every frame is far over 3 flashes per second', () => {
    const detector = new FlashDetector(30);
    for (let f = 0; f < 60; f++) detector.add(f, grid(f % 2 === 0 ? 0 : 1));
    const worst = detector.worstWindow()!;
    assert.equal(worst.flashes, 15);
  });

  test('a cut every 10 frames is 1.5 flashes per second; 4 transitions per second is 2', () => {
    const slow = new FlashDetector(30);
    for (let f = 0; f < 90; f++) slow.add(f, grid(Math.floor(f / 10) % 2 === 0 ? 0.05 : 0.9));
    assert.equal(slow.worstWindow()!.flashes, 1.5);
    const motion = new MotionLint(30, [{ startFrame: 0, endFrame: 90 }]);
    for (let f = 0; f < 90; f++) motion.add(f, grid(Math.floor(f / 4) % 2 === 0 ? 0.05 : 0.9));
    // A change every 4 frames: 8 transitions in 30 frames = 4 flashes > 3.
    assert.deepEqual(codes(motion.issues(true)), ['error lint.flash /scenes/0']);
  });

  test('changes below 10% or with both states above 0.8 are not transitions', () => {
    const small = new FlashDetector(30);
    for (let f = 0; f < 60; f++) small.add(f, grid(f % 2 === 0 ? 0.3 : 0.38));
    assert.equal(small.worstWindow(), null);
    const bright = new FlashDetector(30);
    for (let f = 0; f < 60; f++) bright.add(f, grid(f % 2 === 0 ? 0.85 : 1));
    assert.equal(bright.worstWindow(), null);
  });

  test('a flashing area smaller than 25% of the 10° window does not count; a larger one does', () => {
    // 22 × 22 window = 484 blocks, 25% = 121: 10 × 10 = 100 blocks blinking do not count, 13 × 10 = 130 do.
    const small = new FlashDetector(30);
    for (let f = 0; f < 60; f++) small.add(f, region(0, f % 2 === 0 ? 0 : 1, 0, 0, 10, 10));
    assert.equal(small.worstWindow(), null);
    const big = new FlashDetector(30);
    for (let f = 0; f < 60; f++) big.add(f, region(0, f % 2 === 0 ? 0 : 1, 3, 20, 16, 30));
    assert.ok(big.worstWindow()!.flashes > 3);
  });

  test('a slow fade counts as one transition', () => {
    const fade = new FlashDetector(30);
    for (let f = 0; f < 60; f++) fade.add(f, grid(Math.min(1, f / 59)));
    assert.equal(fade.worstWindow()!.flashes, 0.5);
  });
});

describe('static segments and the first frame', () => {
  test('more than 3 s without change is a warning at the first frame of the run', () => {
    const motion = new MotionLint(30, [{ startFrame: 0, endFrame: 30 }, { startFrame: 30, endFrame: 200 }]);
    for (let f = 0; f < 200; f++) motion.add(f, f < 40 ? grid(f / 100) : grid(0.5));
    const issues = motion.issues(true);
    assert.deepEqual(codes(issues), ['warning lint.static_segment /scenes/1']);
    assert.equal(issues[0].frame, 40);
    assert.match(issues[0].actual!, /^5\.33 s/);
  });

  test('grain-level noise stays static; drift is compared with the run start', () => {
    const detector = new StaticDetector();
    for (let f = 0; f < 100; f++) detector.add(f, grid(0.1 + (f % 3) * 0.004));
    assert.deepEqual(detector.runs(), [{ startFrame: 0, endFrame: 100 }]);
    const drift = new StaticDetector();
    for (let f = 0; f < 100; f++) drift.add(f, grid(0.1 + f * 0.001));
    assert.ok(drift.runs().length > 1);
    assert.deepEqual(drift.longerThan(90), []);
  });

  test('exactly 3 s is allowed', () => {
    const motion = new MotionLint(30, [{ startFrame: 0, endFrame: 90 }]);
    for (let f = 0; f < 90; f++) motion.add(f, grid(0.2));
    assert.deepEqual(motion.issues(true), []);
  });

  test('frames must arrive in order', () => {
    const motion = new MotionLint(30, [{ startFrame: 0, endFrame: 10 }]);
    motion.add(0, grid(0));
    assert.throws(() => motion.add(2, grid(0)), /fora de ordem/);
  });

  test('empty first frame without text is a hook warning; a visible element or a text avoids it', () => {
    const empty = new MotionLint(30, [{ startFrame: 0, endFrame: 10 }]);
    for (let f = 0; f < 10; f++) empty.add(f, grid(f === 0 ? 0 : f / 10));
    assert.deepEqual(codes(empty.issues(false)), ['warning lint.hook.empty_first_frame /scenes/0']);
    assert.deepEqual(empty.issues(true), []);
    const chart = new MotionLint(30, [{ startFrame: 0, endFrame: 10 }]);
    for (let f = 0; f < 10; f++) chart.add(f, f === 0 ? region(0, 0.3, 5, 10, 15, 20) : grid(f / 10));
    assert.deepEqual(chart.issues(false), []);
    assert.ok(contentFraction(region(0, 0.3, 5, 10, 15, 20)) > 0.05);
    assert.equal(contentFraction(grid(0.4)), 0);
  });

  test('block luminance averages linear light per block', () => {
    const image: PixelImage = { width: 20, height: 10, channels: 4, data: new Uint8Array(20 * 10 * 4) };
    for (let y = 0; y < 10; y++) for (let x = 10; x < 20; x++) image.data.set([255, 255, 255, 255], (y * 20 + x) * 4);
    const blocks = blockLuminance(image, 10);
    assert.deepEqual([blocks.cols, blocks.rows], [2, 1]);
    assert.equal(blocks.values[0], 0);
    assert.equal(blocks.values[1], 1);
    // Half black, half white in one block → 0.5 in linear light (not 0.21 as averaging sRGB values would give).
    const mixed = blockLuminance(image, 20);
    assert.ok(Math.abs(mixed.values[0] - 0.5) < 1e-6);
  });
});

describe('layout lint: transient scale-in (F6)', () => {
  // The story.myth-truth stamp as the composer Skill hit it (15/12/2026): it slams in at 2.4× and settles at 1× in
  // 6 frames, and the API samples every 10th frame. A sample 1 frame after stampAt (1.8×) saw the oversized stamp past the
  // minimum safe area and blocked the delivery although the settled stamp is well inside it.
  const STAMP_AT = 34;
  const CENTER = { x: 540, y: 1100 };
  const SETTLED = { halfWidth: 330, halfHeight: 85, fontSize: 132 * 1.27 }; // the -5° tilt inflates the drawn box and size
  function stampSample(frameNumber: number, settled = SETTLED): FrameMeasurement {
    const { opacity, scale } = stampState(frameNumber, STAMP_AT);
    const w = settled.halfWidth * scale;
    const h = settled.halfHeight * scale;
    return frame(frameNumber, [
      text({ prop: '/verdict', place: '/stampAt', text: 'VERDADE', opacity, fontSize: settled.fontSize * scale, lines: [box(CENTER.x - w, CENTER.y - h, CENTER.x + w, CENTER.y + h)] }),
    ]);
  }

  test('the oversized first sample of the stamp is not a safe-area error (composer regression)', () => {
    const frames = [STAMP_AT + 1, STAMP_AT + 11, STAMP_AT + 21, 90, 120];
    // Precondition: the entrance sample really is outside the minimum area.
    const entrance = stampSample(STAMP_AT + 1).texts[0];
    assert.ok(entrance.lines[0].left < MINIMUM_MARGINS.left, String(entrance.lines[0].left));
    assert.deepEqual(lint(frames.map((f) => stampSample(f))), []);
  });

  test('settled content is never exempt', () => {
    // The same stamp settled past the right minimum margin is still an error, at a settled frame.
    const wide = { ...SETTLED, halfWidth: 430 };
    const issues = lint([STAMP_AT + 1, STAMP_AT + 11, STAMP_AT + 21].map((f) => stampSample(f, wide)));
    assert.deepEqual(codes(issues), ['error lint.safe_area.minimum /scenes/0/props/stampAt']);
    assert.equal(issues[0].frame, STAMP_AT + 11);
    // A text that HOLDS an oversized size and only shrinks later (an exit) is judged at the hold.
    const hold = (f: number, half: number, size: number) => frame(f, [text({ fontSize: size, lines: [box(540 - half, 900, 540 + half, 1000)] })]);
    const exit = lint([hold(0, 300, 100), hold(30, 520, 160), hold(40, 520, 160), hold(50, 200, 60)]);
    assert.deepEqual(codes(exit), ['error lint.safe_area.minimum /scenes/0/props/title']);
    // Oversized for longer than the entrance window: the samples after the window count.
    const slow = lint([hold(0, 520, 160), hold(ENTRANCE_WINDOW_FRAMES + 3, 520, 160), hold(ENTRANCE_WINDOW_FRAMES + 13, 300, 100)]);
    assert.deepEqual(codes(slow), ['error lint.safe_area.minimum /scenes/0/props/title']);
    // A text that grows into place is judged at every sample (only shrinking entrances are exempt).
    const grow = lint([hold(0, 300, 100), hold(10, 520, 160)]);
    assert.deepEqual(codes(grow), ['error lint.safe_area.minimum /scenes/0/props/title']);
  });

  test('entrance overshoot: near the first sample and followed soon by a clearly smaller one', () => {
    const at = (frameNumber: number, fontSize: number) => ({ frame: frameNumber, fontSize });
    assert.equal(isEntranceOvershoot([at(36, 300), at(46, 168)], 0), true);
    assert.equal(isEntranceOvershoot([at(36, 300), at(46, 168)], 1), false);
    assert.equal(isEntranceOvershoot([at(36, 170), at(46, 168)], 0), false); // within 2%: not a scale-in
    assert.equal(isEntranceOvershoot([at(36, 300), at(70, 168)], 0), false); // settles too late
    assert.equal(isEntranceOvershoot([at(0, 100), at(36, 300), at(46, 168)], 1), false); // not an entrance
  });
});

describe('layout lint: drawn scale', () => {
  test('offsetHeight rounding is not a transform (no false 2.99 px stroke)', () => {
    // SelectionBox outline around a caption word: 86.7 px drawn, offsetHeight 87.
    assert.equal(layoutScale(86.7, 87), 1);
    assert.equal(3 * layoutScale(86.7, 87), 3);
    assert.equal(layoutScale(87.5, 87), 1);
    assert.equal(layoutScale(10, 0), 1);
  });

  test('a real transform is still measured', () => {
    assert.ok(Math.abs(layoutScale(69.6, 87) - 0.8) < 1e-9); // punch entrance at 80%
    assert.ok(3 * layoutScale(80, 87) < 3);
    assert.ok(Math.abs(layoutScale(112, 100) - 1.12) < 1e-9);
  });
});

describe('horizontal ruler', () => {
  const ruler = lintRuler({ width: 1920, height: 1080 });
  const check = (...texts: MeasuredText[]) => {
    const layout = new LayoutLint(undefined, undefined, undefined, ruler);
    layout.add(frame(0, texts), solid(1920, 1080, '#000000'));
    return layout.issues();
  };

  test('text may take the whole text area of the format, and one pixel more is an error that names it', () => {
    assert.deepEqual(check(text({ lines: [box(96, 56, 1824, 1024)] })), []);
    const issues = check(text({ lines: [box(90, 56, 1830, 1030)] }));
    assert.deepEqual(issues.map(({ severity, code }) => [severity, code]), [['error', 'lint.safe_area.minimum']]);
    assert.match(issues[0].hint!, /na tela deitada ela vai de x 96 a 1824 e de y 56 a 1024/);
  });

  test('a caption outside its area warns; critical text there does not', () => {
    assert.deepEqual(check(text({ role: 'caption', lines: [box(336, 728, 1584, 928)] })), []);
    const [low, ...others] = check(text({ role: 'caption', lines: [box(336, 800, 1584, 960)] }));
    assert.deepEqual([low.severity, low.code, others.length], ['warning', 'lint.safe_area.conservative', 0]);
    assert.match(low.hint!, /de x 336 a 1584 e até y 928/);
  });

  test('contrast is read from the pixels under the text, also right of x 1080', () => {
    const background = solid(1920, 1080, '#000000');
    for (let y = 400; y < 600; y++) for (let x = 1300; x < 1700; x++) background.data.set([255, 255, 255], (y * 1920 + x) * 3);
    const layout = new LayoutLint(undefined, undefined, undefined, ruler);
    layout.add(frame(0, [text({ lines: [box(1350, 420, 1650, 580)] })]), background);
    assert.ok(layout.issues().some(({ severity, code }) => severity === 'error' && code === 'lint.contrast.low'));
  });
});
