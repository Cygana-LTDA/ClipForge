// Pure logic of the F2 data elements (no React): chart math, number and axis
// formatting, pagination layout, grain noise, ticker and badge curves.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { autoDecimals, formatNumber, formatX, type NumberFormat } from '../src/elements/data/format.ts';
import { ICON_NAMES, ICONS } from '../src/elements/data/ghost-icon/icons.ts';
import {
  drawProgress,
  headX,
  niceTicks,
  pathData,
  project,
  valueAt,
  visibleExtent,
  visiblePolyline,
  yDomainAt,
  type Point,
} from '../src/elements/data/line-chart/math.ts';
import { chartFrameState, fixedYDomain, SCALE_LOOKAHEAD_FRAMES, scaleLookahead } from '../src/elements/data/line-chart/state.ts';
import { sonifyLevels } from '../src/audio/sonify.ts';
import { paginationLayout, DEFAULT_DOTS } from '../src/elements/data/pagination-dots/layout.ts';
import { curveOf, decimalsOf } from '../src/elements/data/shared-props.ts';
import { footnoteText } from '../src/elements/label/source-footnote/text.ts';
import { fillGrain, grainCanvasSize, grainState } from '../src/elements/texture/grain/noise.ts';
import { metricSlots, slotAt } from '../src/templates/data-sound/sequence/slots.ts';
import { DATA_SOUND_LAYOUTS } from '../src/templates/data-sound/layout.ts';

const close = (a: number, b: number, eps = 1e-9) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);

const SERIES: Point[] = [
  [1900, 10],
  [1950, 40],
  [2000, 20],
  [2020, 100],
];

describe('line chart: series evaluation', () => {
  test('linear interpolates between neighbours and holds outside', () => {
    close(valueAt(SERIES, 1925, 'linear'), 25);
    close(valueAt(SERIES, 1950, 'linear'), 40);
    close(valueAt(SERIES, 2010, 'linear'), 60);
    assert.equal(valueAt(SERIES, 1800, 'linear'), 10);
    assert.equal(valueAt(SERIES, 2100, 'linear'), 100);
  });

  test('step holds the last point until the next x (records)', () => {
    assert.equal(valueAt(SERIES, 1949.999, 'step'), 10);
    assert.equal(valueAt(SERIES, 1950, 'step'), 40);
    assert.equal(valueAt(SERIES, 2019, 'step'), 20);
    assert.equal(valueAt(SERIES, 2020, 'step'), 100);
  });

  test('two-point series and unevenly spaced points', () => {
    const two: Point[] = [
      [0, 0],
      [10, 5],
    ];
    close(valueAt(two, 4, 'linear'), 2);
    assert.equal(valueAt(two, 4, 'step'), 0);
  });
});

describe('line chart: linear time on x', () => {
  test('draw progress goes 0 → 1 and holds for the last frames', () => {
    assert.equal(drawProgress(0, 120, 4), 0);
    close(drawProgress(115, 120, 4), 1);
    assert.equal(drawProgress(119, 120, 4), 1);
    close(drawProgress(23, 120, 4), 23 / 115);
    assert.equal(drawProgress(-5, 120, 4), 0);
    // Degenerate lengths never divide by zero.
    assert.equal(drawProgress(0, 1, 10), 0);
    assert.equal(drawProgress(3, 1, 10), 1);
  });

  test('head x is linear in progress, whatever the point spacing', () => {
    assert.equal(headX(SERIES, 0), 1900);
    close(headX(SERIES, 0.5), 1960);
    assert.equal(headX(SERIES, 1), 2020);
    assert.equal(headX(SERIES, 1.7), 2020);
  });

  test('visible polyline ends at the head; step adds the riser corners', () => {
    assert.deepEqual(visiblePolyline(SERIES, 1900, 'linear'), [[1900, 10]]);
    assert.deepEqual(visiblePolyline(SERIES, 1975, 'linear'), [
      [1900, 10],
      [1950, 40],
      [1975, 30],
    ]);
    assert.deepEqual(visiblePolyline(SERIES, 1975, 'step'), [
      [1900, 10],
      [1950, 10],
      [1950, 40],
      [1975, 40],
    ]);
    // Head exactly on a point: no duplicate vertex.
    assert.deepEqual(visiblePolyline(SERIES, 2020, 'linear').at(-1), [2020, 100]);
    assert.equal(visiblePolyline(SERIES, 2020, 'linear').length, 4);
  });

  test('extent covers the drawn part only', () => {
    assert.deepEqual(visibleExtent(SERIES, 1950, 'linear'), { min: 10, max: 40 });
    assert.deepEqual(visibleExtent(SERIES, 2000, 'linear'), { min: 10, max: 40 });
    assert.deepEqual(visibleExtent(SERIES, 2020, 'linear'), { min: 10, max: 100 });
  });
});

describe('line chart: Y rescale (yScale rescale)', () => {
  const opts = { curve: 'linear' as const, durationInFrames: 120, holdFrames: 4, lookahead: SCALE_LOOKAHEAD_FRAMES };

  test('the scale never lets the head go above the top (peak reaches the top)', () => {
    for (let frame = 0; frame < 120; frame++) {
      const state = chartFrameState(SERIES, 'linear', frame, 120, 4, 'rescale');
      assert.ok(state.value <= state.domain.max + 1e-9, `frame ${frame}: ${state.value} > ${state.domain.max}`);
      for (const [, y] of state.vertices) assert.ok(y <= state.domain.max + 1e-9);
    }
  });

  test('linear: while the head sets a new peak it sits exactly on the top', () => {
    assert.equal(scaleLookahead('linear'), 0);
    assert.equal(scaleLookahead('step'), SCALE_LOOKAHEAD_FRAMES);
    for (let frame = 0; frame < 120; frame++) {
      const state = chartFrameState(SERIES, 'linear', frame, 120, 4, 'rescale');
      const peak = Math.max(...state.vertices.map(([, y]) => y));
      if (state.value >= peak) close(state.domain.max, state.value, 1e-6);
    }
  });

  test('on the finished line the top is exactly the peak, baseline zero for positive data', () => {
    assert.deepEqual(yDomainAt(SERIES, 119, opts), { min: 0, max: 100 });
    const last = chartFrameState(SERIES, 'linear', 119, 120, 4, 'rescale');
    assert.equal(last.head, 2020);
    assert.equal(last.value, 100);
  });

  test('the top never shrinks as the line advances (running peak)', () => {
    let previous = -Infinity;
    for (let frame = 0; frame < 120; frame++) {
      const { max } = yDomainAt(SERIES, frame, opts);
      assert.ok(max >= previous - 1e-9, `frame ${frame}`);
      previous = max;
    }
  });

  test('a step jump turns into a ramp of at most lookahead frames', () => {
    const jump: Point[] = [
      [0, 1],
      [50, 1],
      [51, 100],
      [100, 100],
    ];
    const step = { ...opts, curve: 'step' as const };
    const maxes = Array.from({ length: 120 }, (_, f) => yDomainAt(jump, f, step).max);
    const deltas = maxes.slice(1).map((m, i) => m - maxes[i]);
    // No single-frame jump: the biggest change is one lookahead share.
    assert.ok(Math.max(...deltas) <= 99 / (SCALE_LOOKAHEAD_FRAMES + 1) + 1e-9);
  });

  test('negative data extends the domain below zero; flat data gets a unit span', () => {
    const negative: Point[] = [
      [0, -40],
      [10, -10],
      [20, 230],
    ];
    const end = yDomainAt(negative, 119, opts);
    assert.equal(end.min, -40);
    assert.equal(end.max, 230);
    const flat: Point[] = [
      [0, 0],
      [1, 0],
    ];
    assert.deepEqual(yDomainAt(flat, 50, opts), { min: 0, max: 1 });
    const allNegative: Point[] = [
      [0, -5],
      [1, -5],
    ];
    assert.deepEqual(yDomainAt(allNegative, 50, opts), { min: -5, max: 0 });
  });

  test('is a pure function of the frame (any order, same value)', () => {
    const forward = [0, 17, 60, 119].map((f) => yDomainAt(SERIES, f, opts));
    const backward = [119, 60, 17, 0].map((f) => yDomainAt(SERIES, f, opts)).reverse();
    assert.deepEqual(forward, backward);
  });
});

describe('line chart: fixed Y scale (yScale fixed, default)', () => {
  const RISING: Point[] = [
    [1800, 980],
    [1900, 1650],
    [1950, 2500],
    [2000, 6100],
    [2025, 8200],
  ];
  const STEPS: Point[] = [
    [1900, 20],
    [1950, 60],
    [1990, 45],
    [2020, 120],
  ];

  test('domain = [0, series max] for positive data, [series min, max] with negatives; flat gets a unit span', () => {
    assert.deepEqual(fixedYDomain(RISING, 'linear', 120, 4), { min: 0, max: 8200 });
    assert.deepEqual(fixedYDomain(SERIES, 'linear', 120, 4), { min: 0, max: 100 });
    const negative: Point[] = [
      [0, -40],
      [10, -10],
      [20, 230],
    ];
    assert.deepEqual(fixedYDomain(negative, 'linear', 120, 4), { min: -40, max: 230 });
    assert.deepEqual(fixedYDomain([[0, 7], [1, 7]], 'linear', 120, 4), { min: 0, max: 7 });
    assert.deepEqual(fixedYDomain([[0, 0], [1, 0]], 'linear', 120, 4), { min: 0, max: 1 });
    close(fixedYDomain(STEPS, 'step', 120, 4).max, 120, 1e-9);
  });

  test('the domain never changes from frame to frame (no rescale jitter)', () => {
    for (const [points, curve] of [[RISING, 'linear'], [SERIES, 'linear'], [STEPS, 'step']] as const) {
      const first = chartFrameState(points, curve, 0, 120, 4, 'fixed').domain;
      for (let frame = 0; frame < 120; frame++) {
        assert.deepEqual(chartFrameState(points, curve, frame, 120, 4, 'fixed').domain, first, `${curve} frame ${frame}`);
      }
    }
  });

  test('the line starts at its real height and the head climbs with an increasing series, reaching the top only at the end', () => {
    const box = { left: 80, right: 952, top: 596, bottom: 1444 };
    const heights: number[] = [];
    for (let frame = 0; frame < 120; frame++) {
      const state = chartFrameState(RISING, 'linear', frame, 120, 4, 'fixed');
      heights.push(project(box, state.xRange, state.domain).y(state.value));
    }
    // Frame 0: 980 of 8200 → near the bottom, not at the top.
    close(heights[0], 1444 - (980 / 8200) * 848, 1e-6);
    assert.ok(heights[0] > 1300);
    // y in pixels only goes up (decreases) while the series rises.
    for (let i = 1; i < heights.length; i++) assert.ok(heights[i] <= heights[i - 1] + 1e-9, `frame ${i}`);
    assert.ok(heights.slice(0, 115).every((y) => y > 596 + 1e-6), 'top only at the peak');
    close(heights.at(-1)!, 596, 1e-9);
  });

  test('a falling stretch moves the head down (it is not pinned to the top)', () => {
    const peakFirst: Point[] = [
      [0, 100],
      [50, 20],
      [100, 60],
    ];
    const at = (frame: number) => chartFrameState(peakFirst, 'linear', frame, 120, 4, 'fixed');
    assert.equal(at(0).value, at(0).domain.max);
    assert.ok(at(57).value < at(0).value / 2);
    assert.equal(at(57).domain.max, 100);
  });

  test('rescale is unchanged: its last frame equals the fixed domain, its first frame does not', () => {
    for (const [points, curve] of [[RISING, 'linear'], [STEPS, 'step']] as const) {
      assert.deepEqual(chartFrameState(points, curve, 119, 120, 4, 'rescale').domain, fixedYDomain(points, curve, 120, 4));
      assert.equal(chartFrameState(points, curve, 0, 120, 4, 'rescale').domain.max < fixedYDomain(points, curve, 120, 4).max, true);
    }
  });

  test('Sonify "series" = head height as drawn on the fixed chart (bit for bit)', () => {
    for (const [points, curve] of [[RISING, 'linear'], [STEPS, 'step'], [SERIES, 'linear']] as const) {
      const levels = sonifyLevels(points, curve, 120, 'series');
      levels.forEach((level, frame) => {
        const state = chartFrameState(points, curve, frame, 120, 4, 'fixed');
        const drawn = Math.min(1, Math.max(0, (state.value - state.domain.min) / (state.domain.max - state.domain.min || 1)));
        assert.equal(level, drawn, `${curve} frame ${frame}`);
      });
      const screen = sonifyLevels(points, curve, 120, 'screen');
      screen.forEach((level, frame) => {
        const state = chartFrameState(points, curve, frame, 120, 4, 'rescale');
        assert.equal(level, Math.min(1, Math.max(0, (state.value - state.domain.min) / (state.domain.max - state.domain.min || 1))));
      });
    }
  });
});

describe('line chart: axes and projection', () => {
  test('nice ticks for year spans', () => {
    assert.deepEqual(niceTicks(1800, 2025), [1800, 1850, 1900, 1950, 2000]);
    assert.deepEqual(niceTicks(1990, 2023), [1990, 2000, 2010, 2020]);
    assert.deepEqual(niceTicks(1906, 2024), [1925, 1950, 1975, 2000]);
    assert.deepEqual(niceTicks(0, 1, 4), [0, 0.25, 0.5, 0.75, 1]);
    assert.deepEqual(niceTicks(5, 5), []);
  });

  test('project maps corners of the domain to the plot box', () => {
    const box = { left: 80, right: 952, top: 596, bottom: 1444 };
    const map = project(box, { min: 1900, max: 2020 }, { min: 0, max: 100 });
    assert.equal(map.x(1900), 80);
    assert.equal(map.x(2020), 952);
    assert.equal(map.y(0), 1444);
    assert.equal(map.y(100), 596);
  });

  test('path data is stable text', () => {
    assert.equal(
      pathData([
        [1, 2],
        [3.14159, 4],
      ]),
      'M1.00 2.00L3.14 4.00',
    );
  });

  test('curve prop resolves against the series curve', () => {
    assert.equal(curveOf('series', 'step'), 'step');
    assert.equal(curveOf('series', 'linear'), 'linear');
    assert.equal(curveOf('linear', 'step'), 'linear');
    assert.equal(curveOf('step', 'linear'), 'step');
  });
});

describe('number formatting', () => {
  const en = (notation: NumberFormat['notation'], decimals: NumberFormat['decimals'] = 'auto', extra: Partial<NumberFormat> = {}): NumberFormat => ({
    locale: 'en',
    notation,
    decimals,
    ...extra,
  });

  test('the DataSound examples of 8.4', () => {
    assert.equal(formatNumber(157_000_000, en('compact')), '157M');
    assert.equal(formatNumber(1_600_000, en('compact', 'auto', { unit: 'km²' })), '1.6M km²');
    assert.equal(formatNumber(29, en('plain', 1, { unit: 'YEARS' })), '29.0 YEARS');
  });

  test('compact suffixes and promotion at 1000', () => {
    assert.equal(formatNumber(999, en('compact')), '999');
    assert.equal(formatNumber(999.5, en('compact')), '1.0K');
    assert.equal(formatNumber(999_960, en('compact')), '1.0M');
    assert.equal(formatNumber(999_499, en('compact')), '999K');
    assert.equal(formatNumber(8.09e9, en('compact')), '8.1B');
    assert.equal(formatNumber(2.5e12, en('compact')), '2.5T');
    assert.equal(formatNumber(2.5e15, en('compact')), '2,500T');
    assert.equal(formatNumber(12_345, en('compact', 2)), '12.35K');
  });

  test('auto decimals by magnitude, measured after rounding', () => {
    assert.equal(autoDecimals(0), 0);
    assert.equal(autoDecimals(0.5), 2);
    assert.equal(autoDecimals(50), 1);
    assert.equal(autoDecimals(500), 0);
    assert.equal(formatNumber(99.96, en('plain')), '100');
    assert.equal(formatNumber(0.996, en('plain')), '1.0');
    assert.equal(formatNumber(0.42, en('plain')), '0.42');
  });

  test('plain numbers are grouped; pt-BR swaps the separators and suffixes', () => {
    assert.equal(formatNumber(1_234_567, en('plain')), '1,234,567');
    assert.equal(formatNumber(3530, en('plain', 0, { unit: 'km/h' })), '3,530 km/h');
    const pt: NumberFormat = { locale: 'pt-BR', notation: 'compact', decimals: 'auto' };
    assert.equal(formatNumber(1_600_000, { ...pt, unit: 'km²' }), '1,6 mi km²');
    assert.equal(formatNumber(8.09e9, pt), '8,1 bi');
    assert.equal(formatNumber(4_500, pt), '4,5 mil');
    assert.equal(formatNumber(1_234_567.5, { ...pt, notation: 'plain', decimals: 1 }), '1.234.567,5');
  });

  test('sign, prefix, percent and zero', () => {
    assert.equal(formatNumber(-3.2e6, en('compact')), '-3.2M');
    assert.equal(formatNumber(-12.5e9, en('compact', 'auto', { prefix: '$' })), '-$12.5B');
    assert.equal(formatNumber(45.3, en('compact', 'auto', { unit: '%' })), '45.3%');
    assert.equal(formatNumber(0, en('compact')), '0');
    assert.equal(formatNumber(-0, en('plain')), '0');
    assert.equal(formatNumber(-0.004, en('plain')), '0', 'no negative zero after rounding');
    assert.equal(formatNumber(-0.004, en('plain', 2)), '0.00');
  });

  test('rejects non-finite values instead of printing NaN', () => {
    assert.throws(() => formatNumber(Number.NaN, en('plain')), RangeError);
    assert.throws(() => formatNumber(Infinity, en('compact')), RangeError);
    assert.throws(() => formatX(Number.NaN, 'year', 'en'), RangeError);
  });

  test('x axis: years, era years and plain numbers', () => {
    assert.equal(formatX(1950.7, 'year', 'en'), '1950');
    assert.equal(formatX(2025, 'year', 'en'), '2025');
    assert.equal(formatX(-500, 'year', 'en'), '500 BC');
    assert.equal(formatX(-500, 'year', 'pt-BR'), '500 a.C.');
    assert.equal(formatX(12_345.5, 'number', 'pt-BR'), '12.346');
  });

  test('decimals enum values map to numbers', () => {
    assert.equal(decimalsOf('auto'), 'auto');
    assert.equal(decimalsOf('0'), 0);
    assert.equal(decimalsOf('3'), 3);
  });
});

describe('pagination dots', () => {
  test('row is centered and the active dot grows into a pill', () => {
    const start = paginationLayout(6, 2, 0, 540);
    assert.equal(start.length, 6);
    assert.ok(start.every((b) => b.width === DEFAULT_DOTS.dot));
    assert.deepEqual(
      start.map((b) => b.active),
      [false, false, true, false, false, false],
    );
    const grown = paginationLayout(6, 2, 30, 540);
    assert.equal(grown[2].width, DEFAULT_DOTS.activeWidth);
    for (const layout of [start, grown]) {
      const left = layout[0].left;
      const right = layout.at(-1)!.left + layout.at(-1)!.width;
      close((left + right) / 2, 540);
      for (let i = 1; i < layout.length; i++) close(layout[i].left - (layout[i - 1].left + layout[i - 1].width), DEFAULT_DOTS.gap);
    }
  });

  test('out-of-range active highlights nothing; zero count draws nothing', () => {
    assert.ok(paginationLayout(3, 5, 10, 540).every((b) => !b.active));
    assert.deepEqual(paginationLayout(0, 0, 0, 540), []);
  });
});

describe('grain', () => {
  const size = { w: 37, h: 23 };
  const noise = (seed: number, frame: number) => {
    const out = new Uint8Array(size.w * size.h * 4);
    fillGrain(out, size.w, size.h, seed, frame);
    return out;
  };

  test('same seed and frame give the same bytes, in any order', () => {
    const a = noise(84, 10);
    noise(84, 11);
    noise(1, 10);
    assert.deepEqual(noise(84, 10), a);
  });

  test('changes with the frame and with the seed', () => {
    assert.notDeepEqual(noise(84, 10), noise(84, 11));
    assert.notDeepEqual(noise(84, 10), noise(85, 10));
    assert.notEqual(grainState(84, 0), grainState(84, 1));
  });

  test('gray, opaque, centered around mid-gray', () => {
    const out = noise(7, 3);
    let sum = 0;
    for (let i = 0; i < out.length; i += 4) {
      assert.equal(out[i], out[i + 1]);
      assert.equal(out[i], out[i + 2]);
      assert.equal(out[i + 3], 255);
      sum += out[i];
    }
    const mean = sum / (size.w * size.h);
    assert.ok(mean > 110 && mean < 145, `mean ${mean}`);
  });

  test('canvas size and buffer check', () => {
    assert.deepEqual(grainCanvasSize(2), { width: 540, height: 960 });
    assert.deepEqual(grainCanvasSize(3), { width: 360, height: 640 });
    assert.throws(() => fillGrain(new Uint8Array(4), 2, 2, 1, 1), RangeError);
  });
});

describe('ghost icons', () => {
  test('the own set has the icons the F2 brief lists, sorted for the enum', () => {
    for (const name of ['person', 'people', 'car', 'plane', 'factory', 'tree', 'globe', 'coin', 'heart', 'house', 'phone', 'lightning', 'drop', 'wheat', 'ship', 'skull', 'baby', 'book']) {
      assert.ok(name in ICONS, name);
    }
    assert.deepEqual(ICON_NAMES, [...ICON_NAMES].sort());
    for (const shapes of Object.values(ICONS)) assert.ok(shapes.length > 0);
  });
});

describe('source footnote text', () => {
  const source = { publisher: 'Our World in Data', title: 'Population', url: 'https://example.org', accessedAt: '2026-12-10' };
  test('label by language, title after an em dash when present', () => {
    assert.equal(footnoteText(source, 'en'), 'Source: Our World in Data — Population');
    assert.equal(footnoteText({ ...source, title: undefined }, 'pt-BR'), 'Fonte: Our World in Data');
  });
});

describe('DataSound structure', () => {
  test('perItem slots split the scene evenly and cover every frame once', () => {
    const slots = metricSlots(6, 720);
    assert.deepEqual(
      slots.map((s) => [s.from, s.durationInFrames]),
      [
        [0, 120],
        [120, 120],
        [240, 120],
        [360, 120],
        [480, 120],
        [600, 120],
      ],
    );
    const odd = metricSlots(7, 745);
    assert.equal(odd.reduce((sum, s) => sum + s.durationInFrames, 0), 745);
    for (let i = 1; i < odd.length; i++) assert.equal(odd[i].from, odd[i - 1].from + odd[i - 1].durationInFrames);
    assert.ok(odd.every((s) => s.durationInFrames === 106 || s.durationInFrames === 107));
    assert.equal(slotAt(slots, 119).index, 0);
    assert.equal(slotAt(slots, 120).index, 1);
    assert.equal(slotAt(slots, 719).index, 5);
  });

  test('the reference zones follow 8.4; the safe zones keep text above y 1580', () => {
    const ref = DATA_SOUND_LAYOUTS.reference;
    const pct = (y: number) => (y / 1920) * 100;
    assert.ok(pct(ref.pillY) >= 9 && pct(ref.pillY) <= 11);
    assert.ok(Math.abs(pct(ref.titleY) - 18) <= 0.5);
    assert.ok(Math.abs(pct(ref.dotsY) - 22) <= 0.5);
    assert.ok(Math.abs(pct(ref.chartTop) - 27) <= 0.5 && Math.abs(pct(ref.chartBottom) - 77) <= 0.5);
    assert.ok(Math.abs(pct(ref.yearY) - 85) <= 0.5);
    assert.ok(Math.abs(pct(ref.valueY) - 88) <= 0.5);
    assert.ok(pct(ref.sourceTop) >= 90 && pct(ref.sourceTop) <= 95);
    assert.ok(ref.pillWidth / 1080 >= 0.6 && ref.pillWidth / 1080 <= 0.7);
    const safe = DATA_SOUND_LAYOUTS.safe;
    // Two footnote lines (24 px × 1.25) end above the minimum bottom margin.
    assert.ok(safe.sourceTop + 2 * 24 * 1.25 <= 1580);
    assert.ok(safe.valueY + 92 / 2 <= 1580);
    for (const layout of [ref, safe]) assert.ok(layout.pillY - layout.pillHeight / 2 >= 120, 'pill below the minimum top margin');
  });
});
