/** Pure scale of data.bar-reveal (no React). */
import type { ResolvedDataSeries } from '../../../composition/types.ts';

/**
 * Values of the bars and their share of the longest one. Bars start at zero, so a negative value has no
 * honest length here and fails; so does a label without its point.
 */
export function barShares(series: ResolvedDataSeries, labels: readonly string[]): { values: number[]; shares: number[] } {
  if (series.points.length !== labels.length) {
    throw new Error(`runtime.render_failed: a série "${series.id}" tem ${series.points.length} ponto(s) para ${labels.length} rótulo(s)`);
  }
  const values = series.points.map(([, y]) => y);
  if (values.some((value) => value < 0)) throw new Error(`runtime.render_failed: a série "${series.id}" tem valor negativo; barra começa no zero`);
  const top = Math.max(...values);
  return { values, shares: values.map((value) => (top === 0 ? 0 : value / top)) };
}
