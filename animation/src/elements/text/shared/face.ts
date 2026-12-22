import { useBrand } from '../../../runtime/environment.tsx';
import type { TypeFace } from './glyphs.ts';

/** Title face of the document's brand, as the glyph table names it. */
export function useTitleFace(): TypeFace {
  const { fonts, look } = useBrand();
  const display = fonts.find((font) => font.token === 'display');
  if (!display) throw new Error('runtime.render_failed: a marca não tem fonte display');
  return { family: display.family, weight: look.title.weight };
}
