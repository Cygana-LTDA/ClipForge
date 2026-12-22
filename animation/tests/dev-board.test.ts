// "Lousa dev" (F5): pure logic of the diagram.* elements, text.typewriter, ui.terminal, ui.menu-cursor and the
// dev-board.scene steps (no React), the brand fonts of the template (Caveat, JetBrains Mono) and static renders of the
// example (no browser; the pixels are checked by `npm run test:golden -- --suite dev-board`).
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { ResolvedComposition, ResolvedWord } from '../src/composition/types.ts';
import { brands } from '../src/brand/index.ts';
import { MATH_FONTS } from '../src/brand/math-fonts.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { drawProgress, drawSequence, dashPattern, headOfLatest, MIN_STROKE, ramp, styleStrokes } from '../src/elements/diagram/draw.ts';
import { lineLayers, linePath } from '../src/elements/diagram/line.ts';
import { arrowWings, dashPolyline, jitter, pointOnPolyline, polylineLength, quadraticPoints, resample, roundedRectPoints, rotate, sliceByLength, toPathData, truncatePolyline, type Pt } from '../src/elements/diagram/path.ts';
import { curveMiddle, curvePath } from '../src/elements/diagram/curved-arrow/geometry.ts';
import { ICON_NAMES, ICONS, iconDrawing, iconStrokes } from '../src/elements/diagram/icon-draw/icons.ts';
import { boxPath as treeBoxPath, edgePath, nodeProgress, treeArea, treeDuration, treeHead, treeLayout } from '../src/elements/diagram/tree/layout.ts';
import { edgeStart, effectiveEdges, flowArea, flowDuration, flowEvents, flowLayout, nodeStart as flowNodeStart } from '../src/elements/diagram/flowchart/layout.ts';
import { cellIndex, cellOpacity, cellText, gridStrokes, tableArea, tableDuration, tableGeometry } from '../src/elements/diagram/table-draw/layout.ts';
import { BOX_DRAW_FRAMES, bitChars, bitDuration, bitEvents, bitLayout, highlightProblem, highlightSegments, highlightStart } from '../src/elements/diagram/bit-boxes/layout.ts';
import { annotationDrawing, annotationStrokes } from '../src/elements/diagram/hand-annotation/geometry.ts';
import { pencilShapes, penOpacity } from '../src/elements/diagram/pen-cursor/geometry.ts';
import { caretOn, revealedWords, typewriterDuration, typewriterTokens, underlineProgress, wordCount } from '../src/elements/text/typewriter/typewriter.ts';
import { activeLine, cursorVisible, lineWindows, terminalDuration, terminalHeight, typedChars } from '../src/elements/ui/terminal/timeline.ts';
import { clickAt, clickState, cursorAt, cursorPolygon, cursorEnds, hoverRow, menuDuration } from '../src/elements/ui/menu-cursor/timeline.ts';
import { localFrame, naturalDuration, penAt, planSteps, stepHead, stepProblem, stepWidth } from '../src/templates/dev-board/steps.ts';
import { CANVAS } from '../src/templates/dev-board/layout.ts';
import { STEP_KINDS, STEP_PAYLOAD, type DevBoardStep } from '../src/templates/dev-board/manifest.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import type { ComponentRegistry } from '../src/runtime/composition.tsx';
import { importTsx } from './helpers/bundle.ts';
import { exampleContext, validateExample } from './helpers/example-context.ts';
import { packageRoot, repoRoot } from './helpers/fixtures.ts';
import { validateDocument } from '../src/validate/document.ts';

const close = (a: number, b: number, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);
const P = (x: number, y: number): Pt => ({ x, y });
const LINE: Pt[] = [P(0, 0), P(100, 0), P(100, 50)];

describe('brand fonts of the dev board (Caveat, JetBrains Mono)', () => {
  const pixel = brands.find((b) => b.id === 'pixel')!;

  test('the pixel brand keeps display and body first and adds hand and mono', () => {
    assert.deepEqual(
      pixel.fonts.map((f) => f.token),
      ['display', 'body', 'hand', 'mono', ...MATH_FONTS.map((f) => f.token)],
      'the API labels the contact sheet with Fonts.FirstOrDefault(): display must stay first',
    );
    assert.equal(pixel.fonts[2].family, 'Caveat');
    assert.equal(pixel.fonts[3].family, 'JetBrains Mono');
  });

  test('each font is a bundled file with its OFL.txt beside it', () => {
    for (const token of ['hand', 'mono']) {
      const font = pixel.fonts.find((f) => f.token === token)!;
      assert.match(font.file, /^animation\/fonts\/[a-z-]+\/[A-Za-z]+-VF\.ttf$/);
      assert.equal(font.license, 'SIL Open Font License 1.1');
      const bytes = readFileSync(join(repoRoot, font.file));
      // A real TrueType: sfnt version 0x00010000 and a variable font (fvar table).
      assert.equal(bytes.readUInt32BE(0), 0x00010000);
      assert.ok(bytes.includes(Buffer.from('fvar')), `${font.file} is not a variable font`);
      const license = join(repoRoot, font.file, '..', 'OFL.txt');
      assert.ok(existsSync(license), `OFL.txt missing beside ${font.file}`);
      assert.match(readFileSync(license, 'utf8'), /SIL OPEN FONT LICENSE Version 1\.1/i);
    }
  });
});

describe('diagram geometry (path.ts)', () => {
  test('length, point and direction along a polyline', () => {
    close(polylineLength(LINE), 150);
    const mid = pointOnPolyline(LINE, 125);
    close(mid.x, 100);
    close(mid.y, 25);
    close(mid.angle, Math.PI / 2);
    assert.deepEqual(pointOnPolyline(LINE, 9999).x, 100, 'clamped to the end');
    assert.equal(pointOnPolyline([], 3).x, 0);
  });

  test('truncation keeps the first N px, with an exact end point', () => {
    assert.deepEqual(truncatePolyline(LINE, 0), []);
    const part = truncatePolyline(LINE, 130);
    close(polylineLength(part), 130);
    assert.deepEqual(part[part.length - 1], P(100, 30));
    assert.equal(truncatePolyline(LINE, 500).length, 3);
  });

  test('slices and dashes keep their phase from the start of the line', () => {
    const slice = sliceByLength(LINE, 50, 130);
    close(polylineLength(slice), 80);
    assert.deepEqual(slice[0], P(50, 0));
    const grown = dashPolyline(LINE, 20, 10, 75);
    const longer = dashPolyline(LINE, 20, 10, 150);
    // The first dashes of a growing line are the same dashes: the pattern never slides.
    assert.deepEqual(grown.slice(0, 2), longer.slice(0, 2));
    assert.equal(longer.length, 5);
    close(polylineLength(longer[1]), 20);
  });

  test('resampling and jitter are deterministic and keep the ends nearly in place', () => {
    const fine = resample(LINE, 26);
    assert.ok(fine.every((p, i) => i === 0 || Math.hypot(p.x - fine[i - 1].x, p.y - fine[i - 1].y) <= 26.0001));
    const a = jitter(fine, 3, 'seed');
    const b = jitter(fine, 3, 'seed');
    const c = jitter(fine, 3, 'other');
    assert.deepEqual(a, b);
    assert.notDeepEqual(a, c);
    assert.ok(Math.hypot(a[0].x - fine[0].x, a[0].y - fine[0].y) <= 3 * 0.35 + 1e-9, 'ends move at most 35% of the amplitude');
    assert.deepEqual(jitter(fine, 0, 'seed'), fine);
  });

  test('curves, rounded rectangles and arrowheads', () => {
    const q = quadraticPoints(P(0, 0), P(50, 100), P(100, 0), 10);
    assert.equal(q.length, 11);
    close(q[5].y, 50);
    const r = roundedRectPoints(10, 20, 100, 60, 12, 4);
    assert.deepEqual(r[0], r[r.length - 1], 'a rounded rectangle is closed');
    const sharp = roundedRectPoints(0, 0, 10, 10, 0);
    assert.equal(sharp.length, 5);
    const wings = arrowWings({ x: 100, y: 0, angle: 0 }, 20);
    assert.deepEqual(wings[1], P(100, 0));
    assert.ok(wings[0].x < 100 && wings[2].x < 100, 'the wings open backwards');
    close(wings[0].y, -wings[2].y);
    const turned = rotate([P(1, 0)], Math.PI / 2);
    close(turned[0].x, 0);
    close(turned[0].y, 1);
  });

  test('path data rounds to 2 decimals and skips one-point strokes', () => {
    assert.equal(toPathData([[P(0.004, 1), P(10.126, 2.5)], [P(5, 5)]]), 'M0.00 1.00L10.13 2.50');
    assert.equal(toPathData([]), '');
  });
});

describe('draw progress, sequences and styles (draw.ts, line.ts)', () => {
  test('progress is 0 before the start, eases to 1, and 0 frames means a static drawing', () => {
    assert.equal(drawProgress(-1, 20), 0);
    assert.equal(drawProgress(0, 20), 0);
    assert.equal(drawProgress(20, 20), 1);
    assert.equal(drawProgress(99, 20), 1);
    assert.ok(drawProgress(10, 20) > 0.5, 'ease-out: past the middle at half time');
    assert.equal(drawProgress(0, 0), 1);
    close(ramp(5, 0, 10), 0.5);
  });

  test('strokes draw one after the other and the head is where the drawing ends', () => {
    const strokes = [
      [P(0, 0), P(100, 0)],
      [P(0, 50), P(100, 50)],
    ];
    const none = drawSequence(strokes, 0);
    assert.deepEqual(none.strokes, []);
    assert.equal(none.head, null);
    const half = drawSequence(strokes, 0.5);
    assert.equal(half.strokes.length, 1);
    assert.equal(half.head?.x, 100);
    assert.equal(half.done, false);
    const threeQuarters = drawSequence(strokes, 0.75);
    assert.equal(threeQuarters.strokes.length, 2);
    close(threeQuarters.head!.x, 50);
    close(threeQuarters.head!.y, 50);
    const all = drawSequence(strokes, 1);
    assert.equal(all.done, true);
    assert.equal(all.head?.x, 100, 'the pencil stays at the end once finished');
  });

  test('dashed and dotted styles cut the drawn strokes; solid keeps them', () => {
    assert.equal(dashPattern('solid', 5), null);
    const drawn = [[P(0, 0), P(300, 0)]];
    assert.equal(styleStrokes(drawn, 'solid', 5).length, 1);
    assert.ok(styleStrokes(drawn, 'dashed', 5).length > 3);
    assert.ok(styleStrokes(drawn, 'dotted', 5).length > styleStrokes(drawn, 'dashed', 5).length);
  });

  test('a line with arrows: the tip rides the drawn end, and nothing shows before the start', () => {
    const none = lineLayers(LINE, 'solid', 5, 'end', 0);
    assert.deepEqual(none.lines, []);
    assert.deepEqual(none.heads, []);
    const half = lineLayers(LINE, 'solid', 5, 'both', 0.5);
    assert.equal(half.heads.length, 2);
    close(polylineLength(half.lines[0]), 75);
    assert.deepEqual(half.heads[0][1], P(75, 0), 'the arrow tip is the end of the drawn line');
    assert.equal(lineLayers(LINE, 'solid', 5, 'none', 1).heads.length, 0);
  });

  test('hand-drawn lines wobble the same way on every call', () => {
    assert.deepEqual(linePath(LINE, true, 'a'), linePath(LINE, true, 'a'));
    assert.notDeepEqual(linePath(LINE, true, 'a'), linePath(LINE, false, 'a'));
    assert.deepEqual(linePath(LINE, false, 'a'), LINE);
  });

  test('headOfLatest follows the stroke that started last', () => {
    const events = [
      { start: 0, frames: 10, path: [P(0, 0), P(100, 0)] },
      { start: 20, frames: 10, path: [P(0, 50), P(0, 150)] },
    ];
    assert.equal(headOfLatest(events, -1), null);
    assert.equal(headOfLatest(events, 10)?.x, 100);
    assert.equal(headOfLatest(events, 25)?.x, 0);
    assert.ok((headOfLatest(events, 25)?.y ?? 0) > 50);
    assert.equal(headOfLatest(events, 99)?.y, 150);
  });
});

describe('diagram.icon-draw', () => {
  test('every icon is made of real strokes inside its 100 x 100 grid', () => {
    assert.deepEqual(ICON_NAMES, [...ICON_NAMES].sort());
    assert.ok(ICON_NAMES.length >= 15);
    for (const name of ICON_NAMES) {
      const strokes = ICONS[name];
      assert.ok(strokes.length >= 1, name);
      for (const stroke of strokes) {
        assert.ok(stroke.length >= 2, `${name}: a stroke needs two points`);
        for (const p of stroke) assert.ok(p.x >= 0 && p.x <= 100 && p.y >= 0 && p.y <= 100, `${name}: ${p.x},${p.y} outside the grid`);
      }
    }
  });

  test('an icon is placed and scaled from its top-left corner', () => {
    const placed = iconStrokes('code', 200, 300, 200);
    const base = ICONS.code;
    close(placed[0][0].x, 200 + base[0][0].x * 2);
    close(placed[0][0].y, 300 + base[0][0].y * 2);
    const half = iconDrawing({ name: 'server', x: 0, y: 0, size: 100 }, 0.5);
    assert.ok(half.strokes.length > 0 && !half.done);
    assert.ok(iconDrawing({ name: 'server', x: 0, y: 0, size: 100 }, 1).done);
  });
});

describe('diagram.curved-arrow', () => {
  test('positive bend curves to the right of the direction of travel, by bend / 2 at the middle', () => {
    const east = curvePath({ x1: 0, y1: 0, x2: 200, y2: 0 }, 100);
    close(curveMiddle(east).y, 50, 0.5);
    const west = curvePath({ x1: 200, y1: 0, x2: 0, y2: 0 }, 100);
    close(curveMiddle(west).y, -50, 0.5);
    const straight = curvePath({ x1: 0, y1: 0, x2: 200, y2: 0 }, 0);
    assert.ok(straight.every((p) => Math.abs(p.y) < 1e-9));
    assert.equal(curvePath({ x1: 5, y1: 5, x2: 5, y2: 5 }, 90).length, 1, 'a zero-length chord stays a point');
  });
});

describe('diagram.tree', () => {
  const area = treeArea({ nodeHeight: 76, levelGap: 90, maxNodeWidth: 220 }, 70, 500, 880);
  const nodes = [{ label: '/' }, { label: 'api', parent: 0 }, { label: 'web', parent: 0 }, { label: 'users', parent: 1 }, { label: 'posts', parent: 1 }, { label: 'assets', parent: 2 }];

  test('leaves take equal slots and parents sit over their children, one row per depth', () => {
    const layout = treeLayout(nodes, area);
    assert.ok(layout.ok);
    if (!layout.ok) return;
    const [root, api, web, users, posts, assets] = layout.nodes;
    assert.deepEqual([root.depth, api.depth, users.depth], [0, 1, 2]);
    assert.equal(users.top, 500 + 2 * (76 + 90));
    close(api.left + api.width / 2, (users.left + users.width / 2 + posts.left + posts.width / 2) / 2, 1);
    close(root.left + root.width / 2, (api.left + api.width / 2 + web.left + web.width / 2) / 2, 1.5);
    assert.ok(users.left < posts.left && posts.left < assets.left, 'leaves go left to right in list order');
    assert.ok(layout.nodes.every((n) => n.left >= 70 && n.left + n.width <= 70 + 880 + 1), 'inside the area');
    assert.ok(layout.nodes.every((n) => n.width <= 220));
  });

  test('a parent that is not an earlier node is rejected with the node index, never repaired', () => {
    for (const parent of [2, 5, -1, 1.5]) {
      const bad = treeLayout([{ label: 'a' }, { label: 'b', parent }], area);
      assert.equal(bad.ok, false);
      if (!bad.ok) assert.match(bad.reason, /nó 1/);
    }
    assert.equal(treeLayout([{ label: 'a', parent: 0 }], area).ok, false);
  });

  test('timeline: connector first, then box, then label; the pencil is on the latest stroke', () => {
    const timing = { stagger: 10, edgeFrames: 8, nodeFrames: 12 };
    assert.equal(treeDuration(6, timing), 5 * 10 + 8 + 12);
    const root = nodeProgress(0, 0, false, timing);
    assert.equal(root.edge, 1, 'a root has no connector');
    assert.equal(root.box, 0);
    const child = nodeProgress(10 + 8, 1, true, timing);
    assert.equal(child.edge, 1);
    assert.equal(child.box, 0);
    assert.equal(nodeProgress(10 + 8 + 12, 1, true, timing).label, 1);
    const layout = treeLayout(nodes, area);
    assert.ok(layout.ok);
    if (!layout.ok) return;
    assert.equal(treeHead(layout, -1, timing), null);
    assert.ok(treeHead(layout, 3, timing));
    // On the connector of node 1 the tip is on the way from the root's bottom to the child's top.
    const tip = treeHead(layout, 10 + 2, timing)!;
    assert.ok(tip.y >= layout.nodes[0].top + layout.nodes[0].height - 1);
    assert.ok(edgePath(layout.nodes[0], layout.nodes[1]).length >= 3);
    assert.deepEqual(treeBoxPath(layout.nodes[0])[0], treeBoxPath(layout.nodes[0]).at(-1));
  });
});

describe('diagram.flowchart', () => {
  const nodes = [
    { label: 'Início', shape: 'start' as const, col: 1 },
    { label: 'Cache?', shape: 'decision' as const, col: 1 },
    { label: 'Banco', shape: 'process' as const, col: 0 },
    { label: 'Fim', shape: 'end' as const, col: 1 },
  ];
  const area = flowArea({ rowPitch: 150, nodeHeight: 84 }, 70, 540, 880);

  test('without edges every node connects to the next', () => {
    assert.deepEqual(effectiveEdges(3, undefined), [
      { from: 0, to: 1 },
      { from: 1, to: 2 },
    ]);
    assert.equal(effectiveEdges(3, []).length, 0);
  });

  test('rows go down, columns are thirds of the area, and a decision exits by its side vertex', () => {
    const layout = flowLayout(nodes, [{ from: 0, to: 1 }, { from: 1, to: 2, label: 'Não' }, { from: 2, to: 3 }, { from: 1, to: 3, label: 'Sim' }], area);
    assert.ok(layout.ok);
    if (!layout.ok) return;
    close(layout.nodes[0].cx, 70 + 440);
    close(layout.nodes[2].cx, 70 + 880 / 6);
    assert.ok(layout.nodes[1].cy > layout.nodes[0].cy && layout.nodes[3].cy > layout.nodes[2].cy);
    const [down, branch, rejoin, lane] = layout.edges;
    assert.equal(down.kind, 'chain');
    assert.equal(down.path.length, 2, 'same column: a straight arrow');
    assert.equal(branch.path[0].x, layout.nodes[1].cx - layout.nodes[1].width / 2, 'the Não branch leaves by the left vertex of the diamond');
    assert.equal(branch.path.at(-1)!.y, layout.nodes[2].cy - layout.nodes[2].height / 2, 'and enters the target from the top');
    assert.equal(rejoin.path.length, 4, 'different columns: down, across, down');
    assert.equal(lane.kind, 'lane', 'an edge that skips a node runs in a lane on the right');
    const laneX = lane.path[1].x;
    assert.ok(laneX > Math.max(...layout.nodes.slice(1).map((n) => n.cx + n.width / 2)));
    assert.equal(lane.path.at(-1)!.x, layout.nodes[3].cx + layout.nodes[3].width / 2, 'and enters the target from the right');
  });

  test('an edge outside the node list or onto itself is an error with its index', () => {
    const bad = flowLayout(nodes, [{ from: 0, to: 9 }], area);
    assert.equal(bad.ok, false);
    if (!bad.ok) assert.match(bad.reason, /ligação 0/);
    const self = flowLayout(nodes, [{ from: 1, to: 1 }], area);
    assert.equal(self.ok, false);
  });

  test('timeline: a node starts every nodeFrames + edgeFrames and its entering arrow right before it', () => {
    const timing = { nodeFrames: 12, edgeFrames: 10 };
    const layout = flowLayout(nodes, [{ from: 0, to: 1 }, { from: 1, to: 2 }, { from: 2, to: 3 }, { from: 1, to: 3 }], area);
    assert.ok(layout.ok);
    if (!layout.ok) return;
    assert.equal(flowNodeStart(2, timing), 44);
    assert.equal(edgeStart(layout.edges[1], timing), flowNodeStart(2, timing) - 10);
    // A lane edge waits until both of its nodes exist.
    assert.equal(edgeStart(layout.edges[3], timing), flowNodeStart(3, timing) + 12);
    assert.equal(flowDuration(layout, timing), flowNodeStart(3, timing) + 12 + 10);
    assert.equal(flowEvents(layout, timing).length, 4 + 4);
  });
});

describe('diagram.table-draw', () => {
  const area = tableArea({ rowHeight: 80 }, 70, 600, 880);
  const geometry = tableGeometry(3, 2, area);

  test('geometry: equal columns, a header row and the body rows', () => {
    close(geometry.columnWidth, 880 / 3);
    assert.deepEqual(geometry.rowTops, [600, 680, 760]);
    assert.equal(geometry.bottom, 840);
    assert.equal(geometry.right, 950);
  });

  test('the grid is the outer box, one rule per row line and one per inner column line', () => {
    const strokes = gridStrokes(geometry, area);
    assert.equal(strokes.length, 1 + 2 + 2, 'box + (header + 2 rows - 1 outer) rules + 2 column rules');
    assert.deepEqual(strokes[0][0], strokes[0].at(-1), 'the box is closed');
    assert.ok(strokes.slice(1, 3).every(([a, b]) => a.y === b.y), 'row rules are horizontal');
    assert.ok(strokes.slice(3).every(([a, b]) => a.x === b.x), 'column rules are vertical');
  });

  test('cells fade in after the grid, header first, one every cellFrames', () => {
    const timing = { drawFrames: 30, cellFrames: 5 };
    assert.equal(cellIndex(-1, 0, 3), 0);
    assert.equal(cellIndex(0, 0, 3), 3);
    assert.equal(cellOpacity(29, 0, timing), 0);
    assert.equal(cellOpacity(36, 0, timing), 1);
    assert.ok(cellOpacity(33, 1, timing) < cellOpacity(33, 0, timing));
    assert.equal(tableDuration(3, 2, timing), 30 + 9 * 5 + 6);
    assert.equal(cellText(['a'], 1), '', 'a missing cell is blank');
    assert.equal(cellText(['a', 'b', 'c'], 5), '');
  });
});

describe('diagram.bit-boxes', () => {
  const area = { x: 70, y: 700, maxWidth: 880, boxSize: 84, gap: 12, groupSize: 4, groupGap: 30 };

  test('eight bits in two nibbles fit one centered row with a wider gap between groups', () => {
    const { boxes, rows } = bitLayout(8, area);
    assert.equal(rows, 1);
    assert.equal(boxes[4].left - boxes[3].left, 84 + 30);
    assert.equal(boxes[1].left - boxes[0].left, 84 + 12);
    const rowWidth = boxes[7].left + 84 - boxes[0].left;
    close(boxes[0].left, 70 + (880 - rowWidth) / 2);
  });

  test('a long sequence wraps at the area width, each row centered', () => {
    const { boxes, rows } = bitLayout(32, { ...area, groupSize: 0 });
    assert.ok(rows >= 3);
    assert.ok(boxes.every((b) => b.left >= 70 && b.left + 84 <= 950));
    assert.equal(boxes[0].row, 0);
    assert.ok(boxes[31].row === rows - 1);
    assert.ok(boxes[31].top > boxes[0].top);
  });

  test('a highlight surrounds its boxes, one rectangle per row it crosses', () => {
    const { boxes } = bitLayout(32, { ...area, groupSize: 0 });
    const inside = highlightSegments(boxes, 1, 3, 84);
    assert.equal(inside.length, 1);
    const across = highlightSegments(boxes, 5, 12, 84);
    assert.ok(across.length >= 2);
    assert.ok(across[0].left < boxes[5].left);
  });

  test('a highlight outside the bits is reported, never clipped', () => {
    assert.equal(highlightProblem(8, [{ from: 0, to: 7 }]), null);
    assert.match(highlightProblem(8, [{ from: 0, to: 8 }]) ?? '', /destaque 0/);
    assert.match(highlightProblem(8, [{ from: 4, to: 2 }]) ?? '', /não pode passar/);
    assert.equal(highlightProblem(8, undefined), null);
    assert.deepEqual(bitChars('01x1'), ['0', '1', 'x', '1']);
  });

  test('timeline: boxes first, then each highlight after the last box, one after another', () => {
    const timing = { revealFrames: 3 };
    assert.equal(highlightStart(0, 8, timing), 7 * 3 + BOX_DRAW_FRAMES + 10);
    assert.ok(highlightStart(1, 8, timing) > highlightStart(0, 8, timing));
    assert.equal(bitDuration(8, 0, timing), 7 * 3 + BOX_DRAW_FRAMES);
    assert.ok(bitDuration(8, 2, timing) > bitDuration(8, 1, timing));
    const { boxes } = bitLayout(8, area);
    assert.equal(bitEvents(boxes, [{ from: 0, to: 3, color: 'x' }], 84, timing).length, 9);
  });
});

describe('diagram.hand-annotation', () => {
  const box = { x: 100, y: 200, width: 300, height: 80 };

  test('the imperfections come from the seed: same seed, same strokes; another seed, another drawing', () => {
    for (const kind of ['circle', 'underline', 'scribble'] as const) {
      assert.deepEqual(annotationStrokes(kind, box, 12, 7), annotationStrokes(kind, box, 12, 7), kind);
      assert.notDeepEqual(annotationStrokes(kind, box, 12, 7), annotationStrokes(kind, box, 12, 8), kind);
    }
  });

  test('a circle goes around the box and overshoots its start; an underline is two strokes; a scribble zigzags', () => {
    const [circle] = annotationStrokes('circle', box, 12, 1);
    const xs = circle.map((p) => p.x);
    assert.ok(Math.min(...xs) < box.x && Math.max(...xs) > box.x + box.width, 'wider than the box');
    assert.ok(polylineLength(circle) > 2 * (box.width + box.height), 'more than one turn around the box');
    const underline = annotationStrokes('underline', box, 12, 1);
    assert.equal(underline.length, 2);
    assert.ok(underline.every((s) => s.every((p) => p.y > box.y + box.height)), 'below the box');
    const [zigzag] = annotationStrokes('scribble', box, 12, 1);
    assert.ok(zigzag.length >= 6);
  });

  test('it draws progressively and the pencil tip is on the drawn end', () => {
    assert.equal(annotationDrawing('circle', box, 12, 1, 0).head, null);
    const half = annotationDrawing('circle', box, 12, 1, 0.5);
    assert.ok(half.head && !half.done);
    assert.ok(annotationDrawing('circle', box, 12, 1, 1).done);
  });
});

describe('diagram.pen-cursor', () => {
  test('the pencil is five shapes with the tip of the lead exactly on the given point', () => {
    const shapes = pencilShapes(P(300, 400), 120, -58);
    assert.deepEqual(shapes.map((s) => s.part).sort(), ['band', 'body', 'eraser', 'lead', 'wood']);
    const lead = shapes.find((s) => s.part === 'lead')!;
    assert.deepEqual(lead.points[0], P(300, 400));
    const eraser = shapes.find((s) => s.part === 'eraser')!;
    assert.ok(eraser.points.every((p) => p.x > 300 && p.y < 400), 'the eraser end leans up and to the right at -58 degrees');
  });

  test('visible while drawing and for the hold, then fades out; hidden before the start', () => {
    assert.equal(penOpacity(-1, 30, 10, 8), 0);
    assert.equal(penOpacity(30, 30, 10, 8), 1);
    assert.equal(penOpacity(40, 30, 10, 8), 1);
    close(penOpacity(44, 30, 10, 8), 0.5);
    assert.equal(penOpacity(60, 30, 10, 8), 0);
    assert.equal(penOpacity(41, 30, 10, 0), 0);
  });
});

describe('text.typewriter', () => {
  test('words and explicit line breaks; any other whitespace separates words', () => {
    assert.deepEqual(typewriterTokens('um dois\ntrês  quatro'), [
      { kind: 'word', text: 'um', index: 0 },
      { kind: 'word', text: 'dois', index: 1 },
      { kind: 'break' },
      { kind: 'word', text: 'três', index: 2 },
      { kind: 'word', text: 'quatro', index: 3 },
    ]);
    assert.equal(wordCount('  a  b '), 2);
    assert.equal(wordCount(''), 0);
  });

  test('the number of words shown is a function of the frame: the first at frame 0, then one every framesPerWord', () => {
    assert.equal(revealedWords(-1, 4, 6), 0);
    assert.equal(revealedWords(0, 4, 6), 1);
    assert.equal(revealedWords(5, 4, 6), 1);
    assert.equal(revealedWords(6, 4, 6), 2);
    assert.equal(revealedWords(999, 4, 6), 4);
    // Any seek order gives the same answer: it is a pure function.
    assert.deepEqual([12, 0, 7].map((f) => revealedWords(f, 4, 6)), [3, 1, 2]);
  });

  test('the dashed underline starts when the last word appears; the caret blinks twice a second', () => {
    assert.equal(underlineProgress(17, 4, 6, 18), 0);
    assert.equal(underlineProgress(18, 4, 6, 18), 0);
    close(underlineProgress(27, 4, 6, 18), 0.5);
    assert.equal(underlineProgress(40, 4, 6, 18), 1);
    assert.equal(underlineProgress(18, 4, 6, 0), 1);
    assert.equal(typewriterDuration(4, 6, true, 18), 18 + 18 + 6);
    assert.deepEqual([0, 14, 15, 29, 30].map(caretOn), [true, true, false, false, true]);
  });
});

describe('ui.terminal', () => {
  const lines = [
    { text: 'ls -la', kind: 'command' as const },
    { text: 'total 8', kind: 'output' as const },
    { text: 'exit', kind: 'command' as const },
  ];
  const timing = { enterFrames: 10, charFrames: 2, lineGap: 14 };

  test('commands type char by char after the prompt, output appears whole, each line waits for the previous', () => {
    const windows = lineWindows(lines, timing);
    assert.deepEqual(windows[0], { start: 10, end: 10 + 6 * 2, length: 6 });
    assert.equal(windows[1].start, windows[0].end + 4, 'output follows after a short beat');
    assert.equal(windows[1].end, windows[1].start, 'and needs no typing time');
    assert.equal(windows[2].start, windows[1].end + 14, 'a new command waits lineGap');
    assert.equal(typedChars(9, lines[0], windows[0], 2), 0);
    assert.equal(typedChars(10, lines[0], windows[0], 2), 0);
    assert.equal(typedChars(14, lines[0], windows[0], 2), 2);
    assert.equal(typedChars(500, lines[0], windows[0], 2), 6);
    assert.equal(typedChars(windows[1].start, lines[1], windows[1], 2), 7);
    assert.equal(terminalDuration(lines, timing), windows[2].end + 10);
  });

  test('the window has its final height from the first frame; the cursor stays solid while typing and blinks when idle', () => {
    assert.equal(terminalHeight(3, 30), 64 + 56 + 3 * 47);
    const windows = lineWindows(lines, timing);
    assert.equal(activeLine(0, windows), -1);
    assert.equal(cursorVisible(0, windows, lines), false);
    assert.equal(activeLine(windows[1].start, windows), 1);
    assert.equal(cursorVisible(17, windows, lines), true, 'typing: solid');
    const idle = windows[2].end + 20;
    assert.notEqual(cursorVisible(idle, windows, lines), cursorVisible(idle + 15, windows, lines), 'idle: blinking');
  });
});

describe('ui.menu-cursor', () => {
  const area = { x: 200, y: 700, width: 520, fontSize: 32, itemCount: 4 };
  const timing = { moveStart: 14, moveFrames: 36, clickFrames: 12 };

  test('the cursor waits, travels on an arc and rests on the selected row', () => {
    const { from, to } = cursorEnds(area, 2);
    assert.deepEqual(cursorAt(0, area, 2, timing), from);
    assert.deepEqual(cursorAt(timing.moveStart + timing.moveFrames, area, 2, timing), to);
    assert.deepEqual(cursorAt(999, area, 2, timing), to);
    const middle = cursorAt(timing.moveStart + 18, area, 2, timing);
    assert.ok(middle.x < from.x && middle.x > to.x - 100);
    assert.ok(to.y > area.y && to.y < area.y + 4 * 61 + 24, 'ends on a menu row');
  });

  test('hover follows the row under the cursor and only inside the menu', () => {
    assert.equal(hoverRow({ x: area.x - 5, y: 760 }, area), -1);
    assert.equal(hoverRow({ x: area.x + 100, y: area.y + 5 }, area), -1, 'the padding above the first row');
    assert.equal(hoverRow({ x: area.x + 100, y: area.y + 12 + 30 }, area), 0);
    assert.equal(hoverRow({ x: area.x + 100, y: area.y + 12 + 61 * 2 + 5 }, area), 2);
    assert.equal(hoverRow({ x: area.x + 100, y: area.y + 12 + 61 * 4 + 5 }, area), -1);
  });

  test('the click: ring grows and fades, the cursor presses and releases, then the item stays selected', () => {
    const at = clickAt(timing);
    assert.equal(at, 14 + 36 + 2);
    assert.equal(clickState(at - 1, timing).clicked, false);
    assert.equal(clickState(at - 1, timing).ringOpacity, 0);
    assert.equal(clickState(at, timing).clicked, true);
    assert.ok(clickState(at + 6, timing).ring > clickState(at, timing).ring);
    assert.ok(clickState(at + 3, timing).press < 1);
    assert.equal(clickState(at + 30, timing).press, 1);
    assert.equal(clickState(at + 30, timing).ringOpacity, 0);
    assert.equal(menuDuration(timing), at + 12 + 14);
  });

  test('the cursor polygon scales about its tip without a transform', () => {
    const tip = P(100, 100);
    const full = cursorPolygon(tip, 44, 1);
    const pressed = cursorPolygon(tip, 44, 0.5);
    assert.deepEqual(full[0], tip);
    assert.deepEqual(pressed[0], tip);
    close(pressed[1].y - tip.y, (full[1].y - tip.y) / 2);
  });
});

/** A step with the defaults the validator resolves, for the pure step tests. */
function step(overrides: Partial<DevBoardStep> & Pick<DevBoardStep, 'kind'>): DevBoardStep {
  return { x: 0, y: 0, annotation: { padding: 14, color: '#FF8A1F', strokeWidth: 6, seed: 1, drawFrames: 22 }, ...overrides } as DevBoardStep;
}

const ICON = { name: 'server' as const, size: 200, labelSize: 44, font: 'hand' as const, color: 'fg', strokeWidth: 6, drawFrames: 36 };
const WORDS: ResolvedWord[] = [
  { index: 0, text: 'a', startFrame: 100, endFrame: 110 },
  { index: 1, text: 'b', startFrame: 110, endFrame: 130 },
  { index: 2, text: 'c', startFrame: 130, endFrame: 150 },
];

describe('dev-board steps: payloads and natural durations', () => {
  test('every step kind names the payload it reads, and the missing ones are reported', () => {
    assert.deepEqual(Object.keys(STEP_PAYLOAD).sort(), [...STEP_KINDS].sort());
    assert.match(stepProblem(step({ kind: 'icon' })) ?? '', /exige a prop "icon"/);
    assert.equal(stepProblem(step({ kind: 'icon', icon: ICON })), null);
    assert.match(stepProblem(step({ kind: 'circle' })) ?? '', /width e height/);
    assert.equal(stepProblem(step({ kind: 'circle', width: 100, height: 50 })), null);
  });

  test('natural duration of an icon is its drawFrames; others come from their timelines', () => {
    assert.equal(naturalDuration(step({ kind: 'icon', icon: ICON })), 36);
    assert.equal(naturalDuration(step({ kind: 'icon', icon: { ...ICON, drawFrames: 0 } })), 1, 'a static drawing still lasts a frame');
    assert.equal(naturalDuration(step({ kind: 'underline', width: 100, height: 40 })), 22);
    assert.equal(
      naturalDuration(step({ kind: 'text', text: { text: 'um dois três', align: 'left', maxWidth: 880, size: 64, font: 'hand', weight: 600, color: 'fg', framesPerWord: 6, caret: false, caretColor: 'fg', underline: false, underlineColor: 'fg', underlineFrames: 18 } })),
      typewriterDuration(3, 6, false, 18),
    );
  });

  test('a step without width runs to the right edge of the canvas (a menu is narrower)', () => {
    assert.equal(stepWidth(step({ kind: 'table', x: 100 })), CANVAS.width - 100);
    assert.equal(stepWidth(step({ kind: 'table', x: 100, width: 300 })), 300);
    assert.equal(stepWidth(step({ kind: 'menu' })), 520);
  });
});

describe('dev-board steps: timing by frame or by narration word', () => {
  const icon = (extra: Partial<DevBoardStep>) => step({ kind: 'icon', icon: ICON, ...extra });
  const plan = (steps: DevBoardStep[], sceneStart = 0) => planSteps(steps, WORDS, sceneStart);

  test('from starts at that scene frame at natural speed; frames stretches the animation to that length', () => {
    const result = plan([icon({ from: 20 }), icon({ from: 50, frames: 72 })]);
    assert.ok(result.ok);
    if (!result.ok) return;
    assert.deepEqual(result.plans[0], { start: 20, span: null, natural: 36, end: null });
    assert.equal(result.plans[1].span, 72);
    // Natural speed: 10 frames after the start the step is at its frame 10.
    assert.equal(localFrame(30, result.plans[0]), 10);
    // Stretched to twice its natural length: half the speed.
    assert.equal(localFrame(50 + 36, result.plans[1]), 18);
    assert.ok(localFrame(19, result.plans[0]) < 0, 'hidden before its start');
  });

  test('wordStart reads the transcript word, converted to scene frames', () => {
    const result = plan([icon({ wordStart: 1 })], 40);
    assert.ok(result.ok);
    if (result.ok) assert.equal(result.plans[0].start, 110 - 40);
  });

  test('wordStart + wordEnd stretches the step from the start of one word to the end of the other', () => {
    const result = plan([icon({ wordStart: 0, wordEnd: 2 })]);
    assert.ok(result.ok);
    if (result.ok) assert.deepEqual([result.plans[0].start, result.plans[0].span], [100, 50]);
  });

  test('until and untilWord set when the step is removed', () => {
    const byFrame = plan([icon({ from: 10, until: 90 })]);
    assert.ok(byFrame.ok);
    if (byFrame.ok) assert.equal(byFrame.plans[0].end, 90);
    const byWord = plan([icon({ from: 10, untilWord: 2 })]);
    assert.ok(byWord.ok);
    if (byWord.ok) assert.equal(byWord.plans[0].end, 130);
  });

  test('contradictions are reported with the step index and kind, never repaired', () => {
    const reason = (steps: DevBoardStep[], sceneStart = 0) => {
      const result = plan(steps, sceneStart);
      assert.equal(result.ok, false);
      return result.ok ? '' : result.reason;
    };
    assert.match(reason([icon({})]), /passo 0 \("icon"\).*from.*wordStart/);
    assert.match(reason([icon({ from: 1, wordStart: 0 })]), /from.*OU wordStart/);
    assert.match(reason([icon({ from: 1, wordEnd: 1 })]), /wordEnd só vale junto de wordStart/);
    assert.match(reason([icon({ from: 1 }), icon({ wordStart: 0, wordEnd: 1, frames: 10 })]), /passo 1.*wordEnd e frames/);
    assert.match(reason([icon({ wordStart: 9 })]), /palavra 9 não existe/);
    assert.match(reason([icon({ wordStart: 2, wordEnd: 1 })]), /wordEnd 1 vem antes/);
    assert.match(reason([icon({ wordStart: 0, wordEnd: 9 })]), /palavra 9 não existe/);
    assert.match(reason([icon({ from: 50, until: 50 })]), /until/);
    assert.match(reason([icon({ from: 1, until: 5, untilWord: 1 })]), /until OU untilWord/);
    assert.match(reason([icon({ from: 1, untilWord: 9 })]), /untilWord/);
    assert.match(reason([step({ kind: 'tree', from: 0 })]), /passo 0 \("tree"\).*exige a prop "tree"/);
  });
});

describe('dev-board steps: the pencil', () => {
  const server = step({ kind: 'icon', from: 0, icon: ICON, x: 10, y: 20 });
  const terminal = step({
    kind: 'terminal',
    from: 100,
    terminal: { lines: [{ text: 'ls', kind: 'command' }], prompt: '$', fontSize: 30, charFrames: 1, lineGap: 14, cursor: true, enterFrames: 10 },
  });
  const steps = [server, terminal];
  const planned = planSteps(steps, [], 0);
  assert.ok(planned.ok);
  const plans = planned.ok ? planned.plans : [];

  test('the tip is in FRAME coordinates (canvas origin added) on the stroke being drawn', () => {
    const tip = stepHead(server, 10)!;
    assert.ok(tip.x >= CANVAS.left + 10 && tip.y >= CANVAS.top + 20);
    assert.equal(stepHead(server, -1), null);
    assert.equal(stepHead(terminal, 50), null, 'a terminal has no strokes, so no pencil');
  });

  test('the pencil follows the stroke step, holds and fades, and a later terminal does not take it', () => {
    assert.equal(penAt(steps, plans, -1), null);
    const drawing = penAt(steps, plans, 10)!;
    assert.equal(drawing.opacity, 1);
    const holding = penAt(steps, plans, 36 + 3)!;
    assert.equal(holding.opacity, 1);
    const fading = penAt(steps, plans, 36 + 6 + 3)!;
    assert.ok(fading.opacity > 0 && fading.opacity < 1);
    assert.equal(penAt(steps, plans, 36 + 6 + 6), null, 'gone once the fade ends');
    assert.equal(penAt(steps, plans, 120), null, 'the terminal step (from 100) does not claim the pencil');
  });
});

describe('catalog: Lousa dev entries', () => {
  const ids = ['diagram.line-draw', 'diagram.icon-draw', 'diagram.curved-arrow', 'diagram.tree', 'diagram.flowchart', 'diagram.table-draw', 'diagram.bit-boxes', 'diagram.hand-annotation', 'diagram.pen-cursor', 'text.typewriter', 'ui.terminal', 'ui.menu-cursor'];

  test('the template and the twelve elements are in the catalog', () => {
    assert.ok(templateEntries.some((t) => t.id === 'dev-board.scene'));
    for (const id of ids) assert.ok(elementEntries.some((e) => e.id === id), id);
  });

  test('every stroke width prop starts at the lint minimum of 3 px or more', () => {
    const widths: [string, { min?: number; default?: unknown }][] = [];
    const walk = (owner: string, props: Record<string, any>) => {
      for (const [name, schema] of Object.entries(props)) {
        if (name === 'strokeWidth') widths.push([owner, schema]);
        if (schema.type === 'object') walk(owner, schema.fields);
        if (schema.type === 'list' && schema.of.type === 'object') walk(owner, schema.of.fields);
      }
    };
    for (const entry of [...elementEntries, ...templateEntries]) if (entry.id.startsWith('diagram.') || entry.id === 'dev-board.scene') walk(entry.id, entry.props);
    assert.ok(widths.length >= 10);
    for (const [owner, schema] of widths) {
      assert.ok((schema.min ?? 0) >= MIN_STROKE, `${owner}: min ${schema.min}`);
      assert.ok(Number(schema.default) >= MIN_STROKE, `${owner}: default ${schema.default}`);
    }
  });

  test('the template accepts the example document and validates it without issues', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const result = validateExample(manifest, 'dev-board-demo.json');
    assert.deepEqual(result.issues, []);
    assert.ok(result.composition);
  });

  test('the validator rejects a step kind outside the list and a payload with an unknown prop', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const doc = JSON.parse(readFileSync(join(packageRoot, 'examples', 'dev-board-demo.json'), 'utf8'));
    doc.scenes[0].props.steps[0].kind = 'chart';
    doc.scenes[0].props.steps[1].arrow.heads = 3;
    const result = validateDocument(JSON.stringify(doc), exampleContext(manifest));
    const codes = result.issues.map((i) => `${i.code} ${i.path}`);
    assert.ok(codes.includes('props.enum.invalid /scenes/0/props/steps/0/kind'), codes.join('\n'));
    assert.ok(codes.includes('props.unknown /scenes/0/props/steps/1/arrow/heads'), codes.join('\n'));
  });
});

describe('static renders of the example (react-dom/server, no browser)', () => {
  interface RenderModule {
    components: ComponentRegistry;
    renderFrame(composition: ResolvedComposition, frame: number): string;
  }
  let mod: RenderModule;
  let composition: ResolvedComposition;
  before(async () => {
    mod = await importTsx<RenderModule>('tests/helpers/render-entry.tsx');
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    const result = validateExample(manifest, 'dev-board-demo.json');
    assert.ok(result.composition);
    composition = result.composition;
  });

  const FRAMES = [0, 30, 125, 330, 500, 640, 700, 820, 940, 999];

  test('a frame is a pure function of the composition and the frame, whatever the seek order', () => {
    const forward = FRAMES.map((f) => mod.renderFrame(composition, f));
    const backward = [...FRAMES].reverse().map((f) => mod.renderFrame(composition, f)).reverse();
    assert.deepEqual(forward, backward);
    assert.notEqual(forward[2], forward[3]);
  });

  test('the first frame already shows the label and the first word of the title (the hook rule)', () => {
    const html = mod.renderFrame(composition, 0);
    assert.match(html, /BACKEND · NOÇÕES/);
    assert.match(html, /data-cf-text="\/title"/);
    assert.match(html, /visibility:visible[^>]*>Como<\/span>/);
    assert.match(html, /visibility:hidden[^>]*>web<\/span>/, 'later words keep their place, hidden');
  });

  test('every text carries the pointer of the prop that produced it (for the layout lint)', () => {
    const html = [330, 500, 640, 940, 999].map((f) => mod.renderFrame(composition, f)).join('\n');
    for (const pointer of [
      '/label',
      '/steps/4/table/columns/0',
      '/steps/4/table/rows/2/cells/2',
      '/steps/5/bits/bits',
      '/steps/5/bits/highlights/0/label',
      '/steps/7/tree/nodes/5/label',
      '/steps/8/flowchart/nodes/1/label',
      '/steps/8/flowchart/edges/1/label',
      '/steps/9/terminal/lines/0/text',
      '/steps/10/menu/items/2',
      '/steps/0/icon/label',
      '/steps/1/arrow/counter',
    ]) {
      assert.ok(html.includes(`data-cf-text="${pointer}"`), pointer);
    }
  });

  test('a removed step (until) fades and is then gone', () => {
    const before420 = mod.renderFrame(composition, 400);
    const after = mod.renderFrame(composition, 440);
    assert.match(before420, /Navegador/);
    assert.doesNotMatch(after, /Navegador/);
  });

  test('a broken step fails the render with the step index (no silent repair)', () => {
    const broken = structuredClone(composition);
    const scene = broken.scenes[0] as { props: { steps: DevBoardStep[] } };
    delete (scene.props.steps[7] as { tree?: unknown }).tree;
    assert.throws(() => mod.renderFrame(broken, 500), /runtime\.render_failed: dev-board: passo 7 \("tree"\)/);

    const badParent = structuredClone(composition);
    (badParent.scenes[0] as { props: { steps: DevBoardStep[] } }).props.steps[7].tree!.nodes[1].parent = 4;
    assert.throws(() => mod.renderFrame(badParent, 520), /diagram\.tree: o nó 1/);

    const badMenu = structuredClone(composition);
    (badMenu.scenes[0] as { props: { steps: DevBoardStep[] } }).props.steps[10].menu!.selected = 7;
    assert.throws(() => mod.renderFrame(badMenu, 990), /ui\.menu-cursor: "selected" é 7/);

    const badWord = structuredClone(composition);
    (badWord.scenes[0] as { props: { steps: DevBoardStep[] } }).props.steps[2].wordStart = 400;
    assert.throws(() => mod.renderFrame(badWord, 100), /passo 2 .*palavra 400 não existe/);
  });
});
