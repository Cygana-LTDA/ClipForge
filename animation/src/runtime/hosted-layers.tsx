/**
 * Layers drawn inside another layer (docs/index.html#animacao-runtime).
 *
 * The document keeps its layers flat. An element that frames, clips or scales others (a window, a
 * wipe) names them by layer id in text props, and its component says which with `hosts`. While the
 * host is on screen, the named layer is drawn by the host, where it calls <HostedLayer id>, and not
 * in its own place; outside the host's frames it is an ordinary layer again. Its frames stay its own:
 * being hosted changes where it is painted, never when it plays. The one exception is a host that gives a `clock`, for the
 * copies of a pattern.
 */
import { createContext, useContext, type ReactNode } from 'react';
import type { SurfaceName } from '../brand/types.ts';

/** Static of a component that hosts layers: the ids its props name. Undefined ids (optional props) are skipped. */
export type HostsLayers<P = any> = (props: P) => (string | undefined)[];

/** The frame of the layer to show at a frame of it, counted from its start; null for nothing. */
export type LayerClock = (frame: number) => number | null;

/** Draws a layer of the scene by id, on the surface of the scene or on the host's; null when it is not on screen at this frame. */
type DrawLayer = (id: string, surface?: SurfaceName, clock?: LayerClock) => ReactNode;

const HostingContext = createContext<DrawLayer | null>(null);

export function HostingProvider({ draw, children }: { draw: DrawLayer; children?: ReactNode }) {
  return <HostingContext.Provider value={draw}>{children}</HostingContext.Provider>;
}

/**
 * The layer with this id, painted here, in frame coordinates. An id that is not in the scene fails the frame.
 * `surface`: the host puts another ground under the layer (a panel), so its inks come from there.
 * `clock`: the layer, and everything it holds, plays in another time.
 */
export function HostedLayer({ id, surface, clock }: { id: string; surface?: SurfaceName; clock?: LayerClock }) {
  const draw = useContext(HostingContext);
  if (!draw) throw new Error('runtime.render_failed: elemento que hospeda camadas fora de uma cena de camadas');
  return <>{draw(id, surface, clock)}</>;
}
