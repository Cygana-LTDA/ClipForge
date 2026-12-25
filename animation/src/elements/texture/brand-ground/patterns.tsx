/**
 * The textures of texture.brand-ground, one entry per GroundPattern. The kit chooses which
 * (`look.ground`) and the surface how strong and in which color; nothing here knows a brand. To add one: a new name in GroundPattern
 * (src/brand/types.ts), an entry here and a new version of the element's manifest.
 */
import type { ReactNode } from 'react';
import type { ResolvedSurface } from '../../../brand/surfaces.ts';
import type { GroundPattern } from '../../../brand/types.ts';
import { frameFormat, type FrameFormatName } from '../../../frame-formats.ts';
import { toPathData, type Pt } from '../../diagram/path.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { alphaHex } from '../../shared/card.tsx';
import { BENCH, CELL, convergingCurves, DESK, DESK_SEAM, GRID_LEFT, PATH_ROUTES } from './logic.ts';

const routes = (lines: readonly (readonly Pt[])[], { texture: { color, alpha } }: ResolvedSurface) => (
  <StrokeLayer paths={lines.map((line) => ({ d: toPathData([line]), color, width: 3, opacity: alpha }))} />
);

export const PATTERNS: Readonly<Record<GroundPattern, (surface: ResolvedSurface, progress: number, format: FrameFormatName) => ReactNode>> = {
  none: () => null,
  grid: ({ texture: { color, alpha } }, _, format) => {
    const { width, height } = frameFormat(format);
    const line = `${color}${alphaHex(alpha)}`;
    return (
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: 0,
          width,
          height,
          backgroundImage: `linear-gradient(90deg, ${line} 2px, ${color}00 2px), linear-gradient(180deg, ${line} 2px, ${color}00 2px)`,
          backgroundSize: `${CELL}px ${CELL}px`,
          ...(GRID_LEFT[format] === 0 ? {} : { backgroundPosition: `${GRID_LEFT[format]}px 0` }),
        }}
      />
    );
  },
  paths: (surface, _, format) => routes(PATH_ROUTES[format], surface),
  curves: (surface, progress, format) => routes(convergingCurves(progress, format), surface),
  // Table top seen from above, in large tiles: a dark seam and the light on the edge of the next tile.
  desk: ({ texture: { color, alpha } }, _, format) => (
    <>
      {[...DESK[format].columns.map((left) => ({ left, top: 0, width: DESK_SEAM, height: frameFormat(format).height })), ...DESK[format].rows.map((top) => ({ left: 0, top, width: frameFormat(format).width, height: DESK_SEAM }))].map((seam, i) => (
        <div key={i} style={{ position: 'absolute', ...seam, background: `${color}${alphaHex(alpha)}`, ...(seam.width === DESK_SEAM ? { borderRight: `3px solid #FFFFFF${alphaHex(alpha)}` } : { borderBottom: `3px solid #FFFFFF${alphaHex(alpha)}` }) }} />
      ))}
    </>
  ),
  // Workbench in diagonal, with the slanted blades of the brand behind it.
  bench: ({ plane, ink }, _, format) => (
    <StrokeLayer
      paths={[
        { d: toPathData([[...BENCH[format].edge, { x: frameFormat(format).width + 20, y: frameFormat(format).height + 20 }, { x: -20, y: frameFormat(format).height + 20 }]]), color: plane, width: 0, fill: true },
        { d: toPathData([BENCH[format].edge]), color: '#FFFFFF', width: 6, opacity: 0.6 },
        ...BENCH[format].blades.map((blade) => ({ d: toPathData([blade]), color: ink, width: 0, fill: true })),
      ]}
    />
  ),
};
