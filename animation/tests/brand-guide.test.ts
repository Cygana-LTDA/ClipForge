import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { generateBrandGuidesText } from '../scripts/build-manifest.ts';
import { BRAND_GUIDE_CONTRACT, buildBrandGuides, type BrandGuideSource, type BrandGuidesFile } from '../src/brand/guide.ts';
import { brandGuideSources } from '../src/brand/guides.ts';
import { MATH_FONTS } from '../src/brand/math-fonts.ts';
import { brands, pixel } from '../src/brand/index.ts';
import { pixelGuide } from '../src/brand/pixel.guide.ts';
import { templateEntries } from '../src/catalog/entries.ts';
import { repoRoot } from './helpers/fixtures.ts';

// clipforge.animation-brand-guide v1 (docs/index.html#animacao-intercambio): the guide names tokens and the build
// resolves the values from the brand code, so the guide can never disagree with pixel.ts.
describe('brand guides', () => {
  const file = JSON.parse(generateBrandGuidesText()) as BrandGuidesFile;

  test('are deterministic and cover every brand exactly once', () => {
    assert.equal(generateBrandGuidesText(), generateBrandGuidesText());
    assert.equal(file.contract, BRAND_GUIDE_CONTRACT);
    assert.equal(file.version, 1);
    assert.deepEqual(file.brands.map((guide) => guide.brand), brands.map((brand) => brand.id).sort());
  });

  test('resolve every referenced token and template from the code (one source of truth)', () => {
    const guide = file.brands.find((entry) => entry.brand === 'pixel')!;
    for (const color of guide.colors) assert.equal(color.value, pixel.colors[color.token].toUpperCase(), color.token);
    assert.deepEqual(guide.colors.map((c) => c.token).sort(), Object.keys(pixel.colors).sort());
    for (const font of guide.fonts) {
      const declared = pixel.fonts.find((candidate) => candidate.token === font.token)!;
      assert.equal(font.family, declared.family);
      assert.deepEqual(font.weight, declared.weight);
    }
    assert.deepEqual(guide.fonts.map((f) => f.token), ['display', 'body', 'hand', 'mono', ...MATH_FONTS.map((f) => f.token)]);
    assert.deepEqual(Object.fromEntries(guide.motion.map((m) => [m.token, m.value])), pixel.motion);
    for (const template of guide.templates) {
      for (const version of template.versions) {
        assert.ok(templateEntries.some((entry) => entry.id === template.id && entry.version === version), `${template.id}@${version}`);
      }
    }
  });

  test('ground the guide on files that exist in the repository', () => {
    for (const source of pixelGuide.sources) assert.ok(existsSync(join(repoRoot, source)), source);
  });

  test('refuse unknown tokens, uncovered tokens, unknown templates and hex colors in the prose', () => {
    const broken: BrandGuideSource = {
      ...pixelGuide,
      dont: [...pixelGuide.dont, 'Nunca use #BE1622 em texto.'],
      colors: [...pixelGuide.colors.filter((c) => c.token !== 'muted'), { token: 'neon', use: 'x' }],
      fonts: [...pixelGuide.fonts, { token: 'serif', use: 'x' }],
      templates: [...pixelGuide.templates, { id: 'nope.scene', use: 'x' }, { id: 'tech-stage.scene', versions: [99], use: 'x' }],
    };
    assert.throws(() => buildBrandGuides(brands, [broken], templateEntries), (error: Error) => {
      for (const expected of ['cor desconhecida "neon"', 'a cor "muted" não tem linha de uso', 'fonte desconhecida "serif"',
        'template desconhecido "nope.scene"', 'não tem a versão 99', 'cita uma cor em hex']) {
        assert.ok(error.message.includes(expected), `${expected} em ${error.message}`);
      }
      return true;
    });
    assert.throws(() => buildBrandGuides(brands, [], templateEntries), /precisa de exatamente um guia/);
    assert.throws(() => buildBrandGuides(brands, [...brandGuideSources, { ...pixelGuide, brand: 'ghost' }], templateEntries),
      /marca que não existe/);
  });
});
