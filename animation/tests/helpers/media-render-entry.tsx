// Bundled by tests/helpers/bundle.ts: renders a frame to static HTML with the given boot assets (image URLs and
// video frames), for the F5 media tests.
import { renderToStaticMarkup } from 'react-dom/server';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { brands } from '../../src/brand/index.ts';
import { components } from '../../src/catalog/components.ts';
import { Composition } from '../../src/runtime/composition.tsx';
import type { RenderEnvironment } from '../../src/runtime/environment.tsx';

export function renderWithAssets(composition: ResolvedComposition, frame: number, assets: RenderEnvironment['assets']): string {
  const brand = brands.find((b) => b.id === composition.brand)!;
  const fonts: Record<string, string> = {};
  for (const font of brand.fonts) fonts[font.token] = font.family;
  return renderToStaticMarkup(<Composition composition={composition} frame={frame} environment={{ colors: brand.colors, fonts, assets }} components={components} />);
}
