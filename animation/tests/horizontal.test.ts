// The horizontal seen by the elements: the screen, what each one declares for it and the measures the document gets.
import { before, describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { generateManifestText } from '../scripts/build-manifest.ts';
import { defineEntry, HORIZONTAL_1080 } from '../src/catalog/define.ts';
import { elementEntries, templateEntries } from '../src/catalog/entries.ts';
import { FRAME_FORMATS, frameFormat } from '../src/frame-formats.ts';
import { LINT_RULERS } from '../src/lint/math.ts';
import { buildManifest } from '../src/manifest/build.ts';
import { entryForFormat } from '../src/manifest/entry-formats.ts';
import type { AnimationManifest, CatalogEntry } from '../src/manifest/types.ts';
import { importTsx } from './helpers/bundle.ts';

const entries: CatalogEntry[] = [...templateEntries, ...elementEntries];
const horizontal = (entry: CatalogEntry) => entry.constraints.sizes.some((size) => size.width === HORIZONTAL_1080.width && size.height === HORIZONTAL_1080.height);

describe('a tela que o elemento lê', () => {
  let screen: typeof import('./helpers/screen-entry.tsx');
  before(async () => {
    screen = await importTsx('tests/helpers/screen-entry.tsx');
  });

  test('tem as medidas e as áreas do formato; sem composição em volta, é a vertical', () => {
    for (const format of FRAME_FORMATS) assert.deepEqual(screen.readScreen(format), screen.screenOf(format));
    assert.deepEqual(screen.readScreen(), screen.screenOf(frameFormat('vertical')));
    assert.deepEqual(screen.readScreen(frameFormat('horizontal')).textArea, frameFormat('horizontal').textArea);
    assert.deepEqual(screen.readScreen().textArea, { left: 70, top: 200, right: 880, bottom: 1380 });
    assert.throws(() => screen.readScreen({ width: 1080, height: 1080 }), /1080 × 1080 não é um formato de vídeo/);
  });

  test('o texto dentro da área nunca cruza a régua do lint', () => {
    for (const format of FRAME_FORMATS) {
      const { textArea, captionArea, width, height } = screen.screenOf(format);
      for (const [area, margins] of [[textArea, LINT_RULERS[format.name].conservative], [captionArea, LINT_RULERS[format.name].caption]] as const) {
        assert.ok(area.left >= margins.left && area.top >= margins.top && width - area.right >= margins.right && height - area.bottom >= margins.bottom, format.name);
      }
    }
  });

  test('a guarda do quadro cobre a tela inteira, e a da vertical é a de sempre', () => {
    const expected = (w: number, h: number) =>
      `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true" style="position:absolute;left:0;top:0;overflow:visible"><rect x="0" y="0" width="${w}" height="${h}" fill="#000" fill-opacity="0"></rect></svg>`;
    assert.equal(screen.guardMarkup({ width: 1080, height: 1920 }), expected(1080, 1920));
    assert.equal(screen.guardMarkup({ width: 1920, height: 1080 }), expected(1920, 1080));
  });
});

describe('o que uma entrada declara para a horizontal', () => {
  const text = elementEntries.find((entry) => entry.id === 'basic.text')!;

  test('a horizontal vê os padrões e faixas dela, e a vertical a própria entrada', () => {
    assert.equal(entryForFormat(text, 'vertical'), text);
    const wide = entryForFormat(text, 'horizontal');
    assert.deepEqual(wide.props.x, { type: 'integer', required: false, default: 960, min: 0, max: 1920 });
    assert.deepEqual(wide.props.y, { type: 'integer', required: false, default: 540, min: 0, max: 1080 });
    assert.equal(wide.props.text, text.props.text);
    assert.deepEqual(wide.durationRule, { kind: 'range', minFrames: 1, maxFrames: 36_000 });
    assert.deepEqual(Object.keys(wide.props), Object.keys(text.props), 'a ordem do formulário não muda');
  });

  test('o manifesto publica a versão 2, e formats só em quem declara', () => {
    const manifest = JSON.parse(generateManifestText()) as AnimationManifest;
    assert.equal(manifest.version, 2);
    for (const entry of [...manifest.templates, ...manifest.elements]) {
      const source = entries.find(({ id, version }) => id === entry.id && version === entry.version)!;
      assert.equal('formats' in entry, source.formats !== undefined, entry.id);
      assert.deepEqual(entry.formats, source.formats, entry.id);
    }
  });

  test('uma chave que o contrato não conhece para a geração do manifesto', () => {
    const odd = defineEntry({ ...text, formats: { horizontal: { props: { x: { maximo: 3 } as object } } } });
    assert.throws(() => buildManifest({ packageName: 'p', packageVersion: '1.0.0', runtimeContractVersion: 1, brands: [], templates: [], elements: [odd] }), /maximo/);
  });

  test('posição em pixels da vertical não passa sem revisão para a horizontal', () => {
    // A default of 540 × 960 is the middle of the vertical and a corner of the horizontal: whoever adds the size must say both.
    for (const entry of entries.filter(horizontal)) {
      const { props } = entryForFormat(entry, 'horizontal');
      for (const [name, limit] of [['x', 1920], ['y', 1080]] as const) {
        const prop = props[name];
        if (prop?.type !== 'integer') continue;
        assert.ok(prop.max <= limit && (prop.default === undefined || Number(prop.default) <= limit), `${entry.id}: ${name} da horizontal`);
        const base = entry.props[name] as { default?: number };
        if (base.default === 540 || base.default === 960) assert.notEqual(prop.default, base.default, `${entry.id}: ${name} ainda tem o meio da vertical`);
      }
    }
  });
});
