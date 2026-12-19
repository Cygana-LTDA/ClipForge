/**
 * Numbers of maps.compare (pure). The multiplier N of "A = B × N" is computed
 * from the two sourced data series (last point of each), never typed in the
 * document: the template only shows numbers that come from `data[]` with a
 * `source` (docs/index.html#animacao-catalogo, template 6, data with sources).
 */

import type { DataSource, ResolvedDataSeries } from '../../../composition/types.ts';
import { formatNumber, type NumberLocale } from '../../../elements/data/format.ts';

/** Largest swarm the template draws (the data.sprite-swarm limit). */
export const MAX_SPRITES = 2000;

/** Last point of a series (x is strictly increasing after validation). */
export function latest(series: ResolvedDataSeries): { x: number; value: number } {
  const [x, value] = series.points[series.points.length - 1];
  return { x, value };
}

/** A / B from the latest values; throws when B is not positive (a data bug, never drawn as ∞). */
export function ratioOf(a: ResolvedDataSeries, b: ResolvedDataSeries): number {
  const top = latest(a).value;
  const bottom = latest(b).value;
  if (!(bottom > 0) || !(top >= 0)) throw new Error(`runtime.render_failed: maps.compare precisa de valores positivos (${a.id} = ${top}, ${b.id} = ${bottom})`);
  return top / bottom;
}

/**
 * The multiplier as written: one decimal when the final ratio is below 10
 * ("2,0" is written "2"), integer from 10 up ("92"); locale separators from
 * format.ts. `final` picks the rule while a counter runs up to it, so the
 * counter never changes format on its last frame.
 */
export function multiplierText(value: number, locale: NumberLocale, final: number = value): string {
  const decimals = final < 10 ? 1 : 0;
  const text = formatNumber(value, { locale, notation: 'plain', decimals });
  return decimals === 1 ? text.replace(/[.,]0$/, '') : text;
}

/** Sprites drawn for a ratio: the rounded ratio, at least 1, at most MAX_SPRITES. */
export function spriteCount(ratio: number): number {
  return Math.min(MAX_SPRITES, Math.max(1, Math.round(ratio)));
}

function sourceKey(source: DataSource): string {
  return `${source.publisher}|${source.title ?? ''}`;
}

/**
 * Source line of a comparison: "Fonte: World Bank — Surface area (sq. km), 2023".
 * Both series are cited; a shared publisher and title are written once.
 */
export function sourceLine(a: ResolvedDataSeries, b: ResolvedDataSeries, locale: NumberLocale): string {
  const word = locale === 'pt-BR' ? 'Fonte' : 'Source';
  const cite = (s: ResolvedDataSeries) => `${s.source.publisher}${s.source.title ? ` — ${s.source.title}` : ''}`;
  const yearA = latest(a).x;
  const yearB = latest(b).x;
  if (sourceKey(a.source) === sourceKey(b.source)) {
    return `${word}: ${cite(a)}, ${yearA === yearB ? yearA : `${yearA}/${yearB}`}`;
  }
  return `${word}: ${cite(a)}, ${yearA}; ${cite(b)}, ${yearB}`;
}
