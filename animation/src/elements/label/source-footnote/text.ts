/**
 * Text of a source footnote (pure). The publisher is mandatory in data[], so
 * a series always yields a footnote; the title is added after an em dash.
 */

import type { DataSource } from '../../../composition/types.ts';

export type FootnoteLang = 'en' | 'pt-BR';

const LABEL: Record<FootnoteLang, string> = { en: 'Source', 'pt-BR': 'Fonte' };

export function footnoteText(source: DataSource, lang: FootnoteLang): string {
  return `${LABEL[lang]}: ${source.publisher}${source.title ? ` — ${source.title}` : ''}`;
}
