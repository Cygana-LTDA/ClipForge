// F5 "Mapas": pure geometry, timing and data of the map elements and the
// maps.* templates (docs/index.html#animacao-catalogo, template 6).
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import {
  COUNTRIES_FILE,
  FLAG_MAX_BYTES,
  FLAGS_FILE,
  HEAVY_FLAG_ALLOW,
  generateCountriesModule,
  generateFlagsModule,
  readAtlas,
  readFlagCountries,
  scopeFlagSvg,
} from '../scripts/build-map-data.ts';
import { generateManifestText } from '../scripts/build-manifest.ts';
import type { ResolvedDataSeries } from '../src/composition/types.ts';
import { COUNTRY_CODES, countryFeature, isCountryCode, mergedTerritory } from '../src/elements/map/geo/atlas.ts';
import { COUNTRY_ROWS } from '../src/elements/map/geo/countries.ts';
import {
  fitProjection,
  mainland,
  mainlandAndIslands,
  pointInRings,
  PROJECTIONS,
  projectedArea,
  projectedPath,
  projectedRings,
  ringsBounds,
  ringsInside,
  trueScaleSilhouette,
} from '../src/elements/map/geo/projection.ts';
import { cameraTransform, compareLayout, fitCamera, labeledLayout, pullBackCamera } from '../src/elements/map/geo/scale-compare.ts';
import { boxRings, swarmLayout } from '../src/elements/map/geo/swarm.ts';
import { EXCLUDED_FLAGS, FLAG_MARKUP } from '../src/elements/map/flags/flag-data.ts';
import { flagMarkup, hasFlag } from '../src/elements/map/flags/flags.ts';
import { drawThenFill, keyframeAt, keyframeStart, morphState, pullBackZoom, staggerProgress, swarmProgress } from '../src/elements/map/timing.ts';
import { multiplierText, ratioOf, sourceLine, spriteCount } from '../src/templates/maps/compare/math.ts';
import type { AnimationManifest } from '../src/manifest/types.ts';
import { validateDocument } from '../src/validate/document.ts';
import { packageRoot } from './helpers/fixtures.ts';

const STAGE = { left: 60, top: 480, right: 1020, bottom: 1380 };

describe('map data generated from the pinned packages', () => {
  test('countries.ts and flag-data.ts match node_modules (run npm run build:map-data after a bump)', () => {
    assert.equal(readFileSync(COUNTRIES_FILE, 'utf8').replace(/\r\n/g, '\n'), generateCountriesModule());
    assert.equal(readFileSync(FLAGS_FILE, 'utf8').replace(/\r\n/g, '\n'), generateFlagsModule());
  });

  test('every alpha-2 row points to the atlas geometry with that name and to an existing flag-icons code', () => {
    const atlas = new Map(readAtlas().objects.countries.geometries.map((g) => [g.id, g.properties.name]));
    const flags = new Set(readFlagCountries().map((f) => f.code));
    assert.ok(COUNTRY_ROWS.length >= 170);
    for (const [alpha2, numeric, name] of COUNTRY_ROWS) {
      assert.match(alpha2, /^[A-Z]{2}$/);
      assert.equal(atlas.get(numeric), name, alpha2);
      assert.ok(flags.has(alpha2.toLowerCase()), `flag-icons sem ${alpha2}`);
    }
    // Spot checks of the ISO pairing (ISO 3166-1).
    const byCode = new Map(COUNTRY_ROWS.map(([a, n]) => [a, n]));
    assert.equal(byCode.get('BR'), '076');
    assert.equal(byCode.get('PT'), '620');
    assert.equal(byCode.get('DE'), '276');
    assert.equal(byCode.get('RU'), '643');
    assert.equal(byCode.get('CD'), '180');
  });

  test('bundled flags: every drawable country has a flag or is listed as excluded', () => {
    for (const code of COUNTRY_CODES) assert.ok(FLAG_MARKUP[code] !== undefined || EXCLUDED_FLAGS[code] !== undefined, code);
    assert.ok(hasFlag('br') && hasFlag('PT'));
    // Heavy flags stay out on demand (Bolivia, Serbia…); Spain and Mexico are in since 15/12/2026.
    assert.throws(() => flagMarkup('BO'), /runtime\.render_failed: .*fora do bundle/);
    assert.throws(() => flagMarkup('RS'), /runtime\.render_failed: .*fora do bundle/);
    assert.deepEqual([...HEAVY_FLAG_ALLOW], ['ES', 'MX']);
    for (const code of HEAVY_FLAG_ALLOW) {
      assert.ok(hasFlag(code) && EXCLUDED_FLAGS[code] === undefined, code);
      assert.ok(flagMarkup(code).length > FLAG_MAX_BYTES, `${code} is one of the heavy flags`);
    }
    assert.throws(() => flagMarkup('ZZ'), /runtime\.render_failed/);
  });

  test('flag markup has no script, style, image or external reference, and every id is scoped and resolvable', () => {
    for (const [code, markup] of Object.entries(FLAG_MARKUP)) {
      assert.doesNotMatch(markup, /<script|<style|<image|<foreignObject|\son[a-z]+=|https?:/i, code);
      const ids = new Set([...markup.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]));
      for (const id of ids) assert.ok(id.startsWith(`fi-${code.toLowerCase()}-`), `${code}: ${id}`);
      for (const m of markup.matchAll(/(?:url\(#|href="#)([^)"]+)/g)) assert.ok(ids.has(m[1]), `${code}: referência #${m[1]} sem id`);
    }
  });

  test('scopeFlagSvg rewrites ids and references and refuses unsafe markup', () => {
    const svg = '<svg viewBox="0 0 640 480"><defs><clipPath id="a"><path d="M0 0h1v1z"/></clipPath></defs>\n  <g clip-path="url(#a)"><use xlink:href="#a"/></g></svg>';
    assert.equal(scopeFlagSvg(svg, 'xx'), '<defs><clipPath id="fi-xx-a"><path d="M0 0h1v1z"/></clipPath></defs><g clip-path="url(#fi-xx-a)"><use xlink:href="#fi-xx-a"/></g>');
    assert.throws(() => scopeFlagSvg('<svg viewBox="0 0 640 480"><script/></svg>', 'xx'), /não permitido/);
    assert.throws(() => scopeFlagSvg('<svg viewBox="0 0 1 1"></svg>', 'xx'), /viewBox/);
  });
});

describe('atlas', () => {
  test('codes are case-insensitive; an unknown code throws runtime.render_failed', () => {
    assert.ok(isCountryCode('br') && isCountryCode('BR'));
    assert.equal(isCountryCode('MT'), false, 'Malta does not exist at 110m');
    assert.throws(() => countryFeature('MT'), /runtime\.render_failed: país "MT"/);
  });

  test('mergedTerritory is independent of code order', () => {
    const projection = fitProjection('azimuthal-equal-area', ['FR', 'DE'], STAGE);
    assert.equal(projectedPath(projection, mergedTerritory(['DE', 'FR', 'BE'])), projectedPath(projection, mergedTerritory(['be', 'fr', 'de', 'FR'])));
  });

  test('mainland keeps the largest polygon (France without French Guiana)', () => {
    const france = mainland(countryFeature('FR'));
    assert.equal(france.geometry.type, 'Polygon');
    const lons = (france.geometry.coordinates as [number, number][][])[0].map(([lon]) => lon);
    assert.ok(Math.min(...lons) > -10, 'continental France only');
  });
});

describe('projection fitted to the box', () => {
  for (const kind of PROJECTIONS) {
    test(`${kind}: the focus mainland lies inside the box and touches it`, () => {
      for (const code of ['BR', 'RU', 'PT', 'US', 'FJ']) {
        const projection = fitProjection(kind, [code], STAGE, 10);
        const rings = projectedRings(projection, mainland(countryFeature(code)));
        const inner = { left: STAGE.left + 10, top: STAGE.top + 10, right: STAGE.right - 10, bottom: STAGE.bottom - 10 };
        assert.ok(ringsInside(rings, inner, 1), `${kind} ${code}: ${JSON.stringify(ringsBounds(rings))}`);
        const b = ringsBounds(rings);
        assert.ok(Math.abs(b.left - inner.left) < 1.5 || Math.abs(b.top - inner.top) < 1.5, `${kind} ${code} should fill one dimension`);
      }
    });
  }

  test('the world view fits the box', () => {
    for (const kind of PROJECTIONS) {
      const rings = projectedRings(fitProjection(kind, [], STAGE), { type: 'Sphere' } as never);
      if (kind === 'mercator') continue; // the poles are outside by design (fitted to 58°S–78°N)
      assert.ok(ringsInside(rings, STAGE, 1), kind);
    }
  });

  test('same inputs give the same path (fixed per element, no frame input)', () => {
    const a = projectedPath(fitProjection('equal-earth', ['BR', 'AR'], STAGE), countryFeature('BR'));
    const b = projectedPath(fitProjection('equal-earth', ['BR', 'AR'], STAGE), countryFeature('BR'));
    assert.equal(a, b);
    assert.match(a, /^M[\d.,-]+/);
    assert.doesNotMatch(a, /\d\.\d\d/, 'paths are rounded to 1 decimal');
  });

  test('pointInRings uses the even-odd rule', () => {
    const square = [[[0, 0], [10, 0], [10, 10], [0, 10]], [[3, 3], [7, 3], [7, 7], [3, 7]]] as [number, number][][];
    assert.ok(pointInRings(1, 1, square));
    assert.equal(pointInRings(5, 5, square), false, 'inside the hole');
    assert.equal(pointInRings(11, 5, square), false);
  });

  test('equal-area shapes keep the real area ratio of two countries', () => {
    const projection = fitProjection('azimuthal-equal-area', ['BR'], STAGE);
    assert.match(trueScaleSilhouette('DE', projection.scale()), /^M/);
    // Brazil / Germany at 110m on equal-area projections: within 10% of the World Bank ratio (8 510 420 / 357 680 ≈ 23.8).
    const [de, br] = compareLayout(['BR', 'DE']).shapes;
    assert.equal(de.code, 'DE');
    const ratio = br.area / de.area;
    assert.ok(Math.abs(ratio / 23.8 - 1) < 0.1, `ratio ${ratio}`);
    assert.ok(projectedArea(projection, mainland(countryFeature('BR'))) > 0);
  });
});

describe('sprite swarm placement', () => {
  const rings = projectedRings(fitProjection('azimuthal-equal-area', ['BR'], STAGE), mainland(countryFeature('BR')));

  test('exact count, every point inside the territory, deterministic', () => {
    for (const count of [1, 2, 24, 92, 500, 2000]) {
      const a = swarmLayout({ rings, count, seed: 'test', order: 'sweep', jitter: 0.12 });
      const b = swarmLayout({ rings, count, seed: 'test', order: 'sweep', jitter: 0.12 });
      assert.equal(a.points.length, count, `count ${count}`);
      assert.deepEqual(a, b);
      for (const p of a.points) assert.ok(pointInRings(p.x, p.y, rings), `point outside (${count})`);
      assert.ok(a.spacing > 0);
    }
  });

  test('the spacing is the largest that fits: a 5% larger grid no longer holds the count', () => {
    const layout = swarmLayout({ rings, count: 92, seed: 's', order: 'random', jitter: 0 });
    const bounds = ringsBounds(rings);
    let inside = 0;
    const s = layout.spacing * 1.05;
    const rowHeight = (s * Math.sqrt(3)) / 2;
    let row = 0;
    for (let y = bounds.top + rowHeight / 2; y < bounds.bottom; y += rowHeight, row++) {
      const offset = row % 2 === 0 ? s / 2 : s;
      for (let x = bounds.left + offset - s / 2; x < bounds.right; x += s) if (pointInRings(x, y, rings)) inside++;
    }
    assert.ok(inside < 92 * 1.02, `a 5% larger grid still holds ${inside}`);
  });

  test('seed and order change the result; sweep fills from the bottom', () => {
    const a = swarmLayout({ rings, count: 92, seed: 'a', order: 'random', jitter: 0.12 });
    const b = swarmLayout({ rings, count: 92, seed: 'b', order: 'random', jitter: 0.12 });
    assert.notDeepEqual(a.points, b.points);
    const sweep = swarmLayout({ rings, count: 92, seed: 'a', order: 'sweep', jitter: 0 });
    for (let i = 1; i < sweep.points.length; i++) assert.ok(sweep.points[i].y <= sweep.points[i - 1].y + 1e-9);
  });

  test('a box swarm stays in the box; count < 1 is refused', () => {
    const box = { left: 100, top: 100, right: 500, bottom: 300 };
    const layout = swarmLayout({ rings: boxRings(box), count: 50, seed: 'x', order: 'random', jitter: 0.3 });
    assert.equal(layout.points.length, 50);
    for (const p of layout.points) assert.ok(p.x >= 100 && p.x <= 500 && p.y >= 100 && p.y <= 300);
    assert.throws(() => swarmLayout({ rings: boxRings(box), count: 0, seed: 'x', order: 'random', jitter: 0 }), RangeError);
  });
});

describe('frame math', () => {
  test('stagger and draw-then-fill', () => {
    assert.equal(staggerProgress(0, 0, 6, 8, 18), 0);
    assert.equal(staggerProgress(24, 0, 6, 8, 18), 1);
    assert.equal(staggerProgress(14, 1, 6, 8, 18), 0, 'item 1 starts 8 frames later');
    assert.deepEqual(drawThenFill(0), { outline: 0, fill: 0 });
    assert.deepEqual(drawThenFill(1), { outline: 1, fill: 1 });
    assert.ok(swarmProgress(10, 14, 60) === 0 && swarmProgress(74, 14, 60) === 1);
  });

  test('keyframes share the duration; the cross-fade lasts transitionFrames', () => {
    assert.deepEqual([0, 1, 2, 3].map((i) => keyframeStart(i, 3, 100)), [0, 33, 67, 100]);
    assert.equal(keyframeAt(32, 3, 100), 0);
    assert.equal(keyframeAt(33, 3, 100), 1);
    assert.equal(keyframeAt(99, 3, 100), 2);
    assert.deepEqual(morphState(10, 3, 100, 12), { index: 0, mix: 1 });
    assert.deepEqual(morphState(33, 3, 100, 12), { index: 1, mix: 0 });
    assert.equal(morphState(45, 3, 100, 12).mix, 1);
    const mid = morphState(39, 3, 100, 12);
    assert.ok(mid.mix > 0 && mid.mix < 1);
  });

  test('pull-back zoom is geometric and the camera ends on the row', () => {
    assert.equal(pullBackZoom(0, 10, 60, 4, 0.25), 4);
    assert.ok(Math.abs(pullBackZoom(70, 10, 60, 4, 0.25) - 0.25) < 1e-12);
    assert.ok(Math.abs(pullBackZoom(40, 10, 60, 4, 0.25) - 1) < 1e-9, 'halfway (eased symmetric) is the geometric mean');
    const layout = compareLayout(['RU', 'PT', 'BR']);
    assert.deepEqual(layout.shapes.map((s) => s.code), ['PT', 'BR', 'RU']);
    const start = fitCamera(layout.shapes[0].bounds, STAGE, 0.5);
    const end = fitCamera(layout.row, STAGE, 0.94);
    assert.deepEqual(pullBackCamera(start, end, end.zoom), end);
    assert.deepEqual(pullBackCamera(start, end, start.zoom), start);
    assert.match(cameraTransform(end, STAGE), /^translate\([\d.-]+ [\d.-]+\) scale\([\d.]+\)$/);
  });
});

function series(id: string, points: [number, number][], publisher = 'World Bank'): ResolvedDataSeries {
  return { id, label: id, curve: 'step', points, source: { publisher, title: 'Surface area (sq. km)', url: 'https://data.worldbank.org/indicator/AG.SRF.TOTL.K2', accessedAt: '2026-12-14' } };
}

describe('maps.compare numbers come from the sourced series', () => {
  const br = series('br', [[2022, 8510420], [2023, 8510420]]);
  const pt = series('pt', [[2022, 92230], [2023, 92230]]);
  const de = series('de', [[2022, 357600], [2023, 357680]]);

  test('ratio, multiplier text and sprite count', () => {
    assert.ok(Math.abs(ratioOf(br, pt) - 92.274) < 0.001);
    assert.equal(multiplierText(ratioOf(br, pt), 'pt-BR'), '92');
    assert.equal(multiplierText(ratioOf(br, de), 'pt-BR'), '24');
    assert.equal(multiplierText(2.01, 'pt-BR'), '2');
    assert.equal(multiplierText(2.5, 'pt-BR'), '2,5');
    assert.equal(multiplierText(2.5, 'en'), '2.5');
    assert.equal(multiplierText(46.1, 'pt-BR', 92.27), '46', 'a running counter uses the final value rule');
    assert.equal(spriteCount(92.27), 92);
    assert.equal(spriteCount(0.2), 1);
    assert.equal(spriteCount(1e6), 2000);
    assert.throws(() => ratioOf(br, series('zero', [[2022, 0], [2023, 0]])), /runtime\.render_failed/);
  });

  test('source line cites the series (publisher, title, year)', () => {
    assert.equal(sourceLine(br, pt, 'pt-BR'), 'Fonte: World Bank — Surface area (sq. km), 2023');
    assert.equal(sourceLine(br, series('x', [[2020, 1], [2021, 2]], 'UN'), 'en'), 'Source: World Bank — Surface area (sq. km), 2023; UN — Surface area (sq. km), 2021');
  });
});

describe('maps examples', () => {
  const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
  const pixel = manifest.brands.find((b) => b.id === 'pixel')!;
  const context = { manifest, transcripts: [], narrations: [], assets: [], fonts: pixel.fonts.map((f) => ({ file: f.file, sha256: f.sha256 })) };
  const read = (name: string) => readFileSync(join(packageRoot, 'examples', name), 'utf8');

  test('both demos validate without errors; area data cites a real source (no PLACEHOLDER)', () => {
    for (const name of ['maps-compare-demo.json', 'maps-timeline-demo.json']) {
      const result = validateDocument(read(name), context);
      assert.deepEqual(result.issues.filter((i) => i.severity === 'error'), [], name);
      assert.ok(result.composition, name);
      for (const s of result.composition!.data) {
        assert.doesNotMatch(JSON.stringify(s), /PLACEHOLDER/, s.id);
        assert.equal(s.source.publisher, 'World Bank');
      }
    }
  });

  test('every country code of the demos exists in the atlas', () => {
    for (const name of ['maps-compare-demo.json', 'maps-timeline-demo.json']) {
      for (const m of read(name).matchAll(/"(?:a|b|code)": "([A-Z]{2})"|"codes": \[([^\]]*)\]/g)) {
        const codes = m[1] ? [m[1]] : [...m[2].matchAll(/"([A-Z]{2})"/g)].map((c) => c[1]);
        for (const code of codes) assert.ok(isCountryCode(code), `${name}: ${code}`);
      }
    }
  });

  test('maps.compare takes 3–5 s per comparison and maps.timeline 1.5–3 s per keyframe', () => {
    const doc = JSON.parse(read('maps-compare-demo.json'));
    doc.scenes = [doc.scenes[0]];
    doc.scenes[0].timing = { durationFrames: 2 * 89 };
    const short = validateDocument(JSON.stringify(doc), context);
    assert.ok(short.issues.some((i) => i.severity === 'error' && i.path.startsWith('/scenes/0')), JSON.stringify(short.issues));
    const timeline = JSON.parse(read('maps-timeline-demo.json'));
    timeline.scenes = [timeline.scenes[0]];
    timeline.scenes[0].timing = { durationFrames: 8 * 91 };
    const long = validateDocument(JSON.stringify(timeline), context);
    assert.ok(long.issues.some((i) => i.severity === 'error' && i.path.startsWith('/scenes/0')), JSON.stringify(long.issues));
  });

  test('a country code must have two letters (validators); the timeline source is required', () => {
    const timeline = JSON.parse(read('maps-timeline-demo.json'));
    timeline.scenes = [timeline.scenes[0]];
    timeline.scenes[0].props.keyframes[0].codes[0] = 'BRA';
    delete timeline.scenes[0].props.source;
    const result = validateDocument(JSON.stringify(timeline), context);
    const paths = result.issues.filter((i) => i.severity === 'error').map((i) => i.path);
    assert.ok(paths.some((p) => p.includes('/keyframes/0/codes/0')), JSON.stringify(paths));
    assert.ok(paths.some((p) => p.endsWith('/source') || p.endsWith('/props')), JSON.stringify(paths));
  });
});

describe('mapas na tela deitada', () => {
  const box = { left: 0, top: 0, right: 1920, bottom: 728 };

  test('país comprido e país largo cabem inteiros, com as ilhas de perto e a mesma proporção', () => {
    for (const code of ['CL', 'IT', 'RU', 'BR', 'JP']) {
      const shape = (area: typeof box) => ringsBounds(projectedRings(fitProjection('azimuthal-equal-area', [code], area, 56, 'islands'), mainlandAndIslands(countryFeature(code))));
      const wide = shape(box);
      assert.ok(wide.left >= 55.5 && wide.top >= 55.5 && wide.right <= 1864.5 && wide.bottom <= 672.5, code);
      const tall = shape(STAGE);
      const ratio = (b: typeof box) => (b.right - b.left) / (b.bottom - b.top);
      assert.ok(Math.abs(ratio(wide) / ratio(tall) - 1) < 0.01, code);
    }
  });

  test('o mundo deitado deixa a Antártida de fora e ganha altura', () => {
    const world = fitProjection('equal-earth', [], box, 56, 'islands');
    assert.ok(world.scale() > fitProjection('equal-earth', [], box, 56, 'globe').scale() * 1.1);
    const land = ringsBounds(projectedRings(world, mainland(countryFeature('CL'))));
    assert.ok(land.bottom <= 672.5);
  });

  test('o que fica longe não entra no enquadramento', () => {
    const parts = (code: string) => (mainlandAndIslands(countryFeature(code)).geometry.coordinates as unknown[]).length;
    assert.equal(parts('IT'), 3); // Sicily and Sardinia
    assert.equal(parts('FR'), 2); // Corsica, without French Guiana
    assert.equal(parts('US'), 1); // neither Alaska nor Hawaii
  });

  test('a comparação abre lugar para os rótulos sem mudar a escala de nenhum país', () => {
    const codes = ['RU', 'PT', 'BR', 'DE'];
    const labels = [220, 300, 230, 300];
    const plain = compareLayout(codes);
    const layout = labeledLayout(codes, labels, 1624, 500);
    assert.deepEqual(layout.shapes.map((s) => s.code), ['PT', 'DE', 'BR', 'RU']);
    layout.shapes.forEach((s, i) => {
      assert.equal(s.area, plain.shapes[i].area);
      assert.ok(Math.abs(s.bounds.right - s.bounds.left - (plain.shapes[i].bounds.right - plain.shapes[i].bounds.left)) < 1e-6);
    });
    const camera = fitCamera(layout.row, { left: 0, top: 0, right: 1624, bottom: 500 }, 1);
    const center = (s: (typeof layout.shapes)[number]) => ((s.bounds.left + s.bounds.right) / 2) * camera.zoom;
    for (let i = 1; i < layout.shapes.length; i++) {
      const [a, b] = [layout.shapes[i - 1], layout.shapes[i]];
      assert.ok(center(b) - center(a) >= (labels[a.index] + labels[b.index]) / 2 - 0.5, `${a.code} e ${b.code}`);
    }
  });
});
