// Bundled by tests/helpers/bundle.ts for the data element/template tests:
// renders a frame to static HTML (react-dom/server) through the bare
// <Composition>, which itself provides data[] to dataRef props (no wrapper
// here on purpose: the tests prove the runtime path the renderer uses).
import { renderToStaticMarkup } from 'react-dom/server';
import type { ResolvedComposition } from '../../src/composition/types.ts';
import { components } from '../../src/catalog/components.ts';
import { useDataSeries } from '../../src/runtime/data.tsx';
import { Composition } from '../../src/runtime/composition.tsx';
import { environmentFor } from './render-entry.tsx';

export { components };

export function renderFrame(composition: ResolvedComposition, frame: number): string {
  return renderToStaticMarkup(<Composition composition={composition} frame={frame} environment={environmentFor(composition.brand)} components={components} />);
}

function Probe({ id }: { id: string }) {
  return <i>{useDataSeries(id).label}</i>;
}

/** A dataRef hook used outside any <Composition> (must fail with an explicit code). */
export function renderOutsideComposition(id: string): string {
  return renderToStaticMarkup(<Probe id={id} />);
}
