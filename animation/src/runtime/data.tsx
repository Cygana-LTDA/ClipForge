/**
 * Data series of the composition (`data[]` of the document), for `dataRef`
 * props.
 *
 * The validator keeps a `dataRef` as the series id in the resolved props, so a
 * component needs the composition's `data` to draw it. <Composition> provides
 * `composition.data` here, so the renderer bundle and the Studio Player resolve
 * series the same way (never from a network or a file).
 */

import { createContext, useContext, type ReactNode } from 'react';
import type { ResolvedDataSeries } from '../composition/types.ts';

const DataSeriesContext = createContext<readonly ResolvedDataSeries[] | null>(null);

export function DataSeriesProvider({ series, children }: { series: readonly ResolvedDataSeries[]; children?: ReactNode }) {
  return <DataSeriesContext.Provider value={series}>{children}</DataSeriesContext.Provider>;
}

function lookup(series: readonly ResolvedDataSeries[] | null, id: string): ResolvedDataSeries {
  if (!series) throw new Error('runtime.render_failed: dados da composição indisponíveis (fora de uma <Composition>)');
  // The first series with the id wins, as in the validator.
  const found = series.find((s) => s.id === id);
  if (!found) throw new Error(`runtime.render_failed: série "${id}" ausente de data[]`);
  return found;
}

/**
 * Series referenced by a `dataRef` prop. A missing id throws: drawing an empty
 * chart would hide a validation bug in a delivered video.
 */
export function useDataSeries(id: string): ResolvedDataSeries {
  return lookup(useContext(DataSeriesContext), id);
}

/** Same as useDataSeries, for optional dataRef props. */
export function useOptionalDataSeries(id: string | undefined): ResolvedDataSeries | undefined {
  const series = useContext(DataSeriesContext);
  return id === undefined ? undefined : lookup(series, id);
}
