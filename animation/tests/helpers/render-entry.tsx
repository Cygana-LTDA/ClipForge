// Bundled by tests/helpers/bundle.ts for Node tests: everything a test needs
// to render a frame to static HTML without a DOM (react-dom/server).
import { renderToStaticMarkup } from 'react-dom/server';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { brands } from '../../src/brand/index.ts';
import { components } from '../../src/catalog/components.ts';
import { assertSupported, Composition } from '../../src/runtime/composition.tsx';
import type { RenderEnvironment } from '../../src/runtime/environment.tsx';

// `brands` is this bundle's copy: a test may give a kit a surface it does not have yet and take it back.
export { brands, components, assertSupported };

export function environmentFor(brandId: string): RenderEnvironment {
  const brand = brands.find((b) => b.id === brandId);
  if (!brand) throw new Error(`brand ${brandId}`);
  const fonts: Record<string, string> = {};
  for (const font of brand.fonts) fonts[font.token] = font.family;
  return { colors: brand.colors, fonts, assets: {} };
}

export function renderFrame(composition: ResolvedComposition, frame: number): string {
  return renderToStaticMarkup(
    <Composition composition={composition} frame={frame} environment={environmentFor(composition.brand)} components={components} />,
  );
}
