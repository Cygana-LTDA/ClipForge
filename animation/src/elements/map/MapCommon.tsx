/**
 * Shared drawing pieces of the map elements and templates: the full-frame
 * SVG, the land/border base, flag symbols and stable SVG ids.
 *
 * Geometry is memoized per element from props only (projection, focus, box):
 * memoizing a pure function of props keeps no animation state, so seeking in
 * any order still draws the same frame (runtime/frame-context.tsx).
 */

import { useId, useMemo, type CSSProperties, type ReactNode } from 'react';
import type { GeoProjection } from 'd3-geo';
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { borderMesh, landShape } from './geo/atlas.ts';
import { fitProjection, projectedPath } from './geo/projection.ts';
import { flagMarkup, flagSymbolId, FLAG_VIEWBOX } from './flags/flags.ts';
import type { Box, ProjectionKind } from './shared-props.ts';

/** React ids (`«r3»`, `:r3:`) made safe for `url(#…)`. Stable for a given tree, so deterministic. */
export function useSvgId(prefix: string): string {
  return `${prefix}-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;
}

/** Projection fitted to the box, memoized on its inputs (focus compared by value). */
export function useProjection(kind: ProjectionKind, focus: readonly string[] | undefined, box: Box, padding = 0): GeoProjection {
  const focusKey = (focus ?? []).map((c) => c.toUpperCase()).join(',');
  return useMemo(
    () => fitProjection(kind, focusKey === '' ? [] : focusKey.split(','), box, padding),
    // The box is compared field by field (a new object every render).
    [kind, focusKey, box.left, box.top, box.right, box.bottom, padding],
  );
}

/**
 * Full-frame SVG of a map drawing. Its last child is an invisible full-frame
 * rect keyed by the absolute frame, so React inserts a NEW element on every
 * frame and Chromium invalidates (and re-rasters) the whole frame area.
 *
 * Why: without it, a frame that changes only part of a map (a sprite popping
 * in, a counter, a fading country) is re-rastered only inside the damaged
 * rect, and Skia antialiases the static paths cut by that rect's edges
 * slightly differently from a full raster. The pixels of frame N then depend
 * on the frame drawn before it, which broke the golden double-render check
 * (both seek orders must give the same hash). A full raster per frame costs
 * the same as a scene where everything moves. Fill opacity 0 paints nothing.
 */
export function FullFrameSvg({ children, style }: { children?: ReactNode; style?: CSSProperties }) {
  const { absoluteFrame } = useFrameInfo();
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible', ...style }} aria-hidden="true">
      {children}
      <rect key={absoluteFrame} x={0} y={0} width={1080} height={1920} fill="#000" fillOpacity={0} />
    </svg>
  );
}

/** Land of the whole atlas as one fill (the caller clips it to the map box). */
export function LandFill({ projection, color }: { projection: GeoProjection; color: string }) {
  const d = useMemo(() => projectedPath(projection, landShape()), [projection]);
  return <path d={d} fill={color} />;
}

/**
 * Internal borders, drawn ABOVE the highlights so neighbors highlighted in
 * the same color stay separate countries. At least 3 px (layout lint).
 */
export function BorderLines({ projection, color, width }: { projection: GeoProjection; color: string; width: number }) {
  const d = useMemo(() => projectedPath(projection, borderMesh()), [projection]);
  return <path d={d} fill="none" stroke={color} strokeWidth={width} strokeLinejoin="round" strokeLinecap="round" />;
}

export function BoxClip({ id, box }: { id: string; box: Box }) {
  return (
    <clipPath id={id}>
      <rect x={box.left} y={box.top} width={box.right - box.left} height={box.bottom - box.top} />
    </clipPath>
  );
}

/**
 * Mask of a map band: full frame width (land runs to the frame edges, no
 * card border) and the box's height, with the top and bottom `feather` px
 * fading out on a linear gradient (no blur, so deterministic). Content to keep
 * fully visible must stay `feather` px inside the box: fit it with that padding.
 */
export function FeatherMask({ id, box, feather }: { id: string; box: Box; feather: number }) {
  const height = box.bottom - box.top;
  const f = Math.min(0.5, feather / Math.max(1, height));
  return (
    <mask id={id} maskUnits="userSpaceOnUse" x={0} y={box.top} width={1080} height={height}>
      <linearGradient id={`${id}-g`} gradientUnits="userSpaceOnUse" x1={0} y1={box.top} x2={0} y2={box.bottom}>
        <stop offset={0} stopColor="#000" />
        <stop offset={f} stopColor="#fff" />
        <stop offset={1 - f} stopColor="#fff" />
        <stop offset={1} stopColor="#000" />
      </linearGradient>
      <rect x={0} y={box.top} width={1080} height={height} fill={`url(#${id}-g)`} />
    </mask>
  );
}

/** Feather of the map bands (px) and the fit padding that keeps the focus clear of it. */
export const MAP_FEATHER = 56;

/**
 * `<symbol>` with a flag, drawn with `<use href>` (one definition, any number
 * of copies; sprite swarms reuse it hundreds of times). The flag artwork is
 * third-party (flag-icons, MIT) and pinned in the bundle; its markup is
 * inserted as-is after the build-time checks of scripts/build-map-data.ts
 * (no script, style, image or external reference). Fine strokes inside a
 * flag (coat-of-arms details) are artwork, not lines of the composition, and
 * the layout lint does not measure geometry inside <symbol>.
 */
export function FlagSymbol({ code }: { code: string }) {
  const markup = flagMarkup(code);
  return <symbol id={flagSymbolId(code)} viewBox={FLAG_VIEWBOX} preserveAspectRatio="xMidYMid slice" dangerouslySetInnerHTML={{ __html: markup }} />;
}
