/**
 * The textures of texture.brand-ground, one entry per GroundPattern. The kit chooses which
 * (`look.ground`) and the surface how strong and in which color; nothing here knows a brand. To add one: a new name in GroundPattern
 * (src/brand/types.ts), an entry here and a new version of the element's manifest.
 */
import type { ReactNode } from 'react';
import type { ResolvedSurface } from '../../../brand/surfaces.ts';
import type { GroundPattern } from '../../../brand/types.ts';
import { toPathData, type Pt } from '../../diagram/path.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { alphaHex } from '../../shared/card.tsx';
import { BENCH_BLADES, BENCH_EDGE, CELL, convergingCurves, DESK, PATH_ROUTES } from './logic.ts';

const routes = (lines: readonly (readonly Pt[])[], { texture: { color, alpha } }: ResolvedSurface) => (
  <StrokeLayer paths={lines.map((line) => ({ d: toPathData([line]), color, width: 3, opacity: alpha }))} />
);

export const PATTERNS: Readonly<Record<GroundPattern, (surface: ResolvedSurface, progress: number) => ReactNode>> = {
  none: () => null,
  grid: ({ texture: { color, alpha } }) => {
    const line = `${color}${alphaHex(alpha)}`;
    return (
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: 0,
          width: 1080,
          height: 1920,
          backgroundImage: `linear-gradient(90deg, ${line} 2px, ${color}00 2px), linear-gradient(180deg, ${line} 2px, ${color}00 2px)`,
          backgroundSize: `${CELL}px ${CELL}px`,
        }}
      />
    );
  },
  paths: (surface) => routes(PATH_ROUTES, surface),
  curves: (surface, progress) => routes(convergingCurves(progress), surface),
  // Table top seen from above, in large tiles: a dark seam and the light on the edge of the next tile.
  desk: ({ texture: { color, alpha } }) => (
    <>
      {[...DESK.columns.map((left) => ({ left, top: 0, width: DESK.seam, height: 1920 })), ...DESK.rows.map((top) => ({ left: 0, top, width: 1080, height: DESK.seam }))].map((seam, i) => (
        <div key={i} style={{ position: 'absolute', ...seam, background: `${color}${alphaHex(alpha)}`, ...(seam.width === DESK.seam ? { borderRight: `3px solid #FFFFFF${alphaHex(alpha)}` } : { borderBottom: `3px solid #FFFFFF${alphaHex(alpha)}` }) }} />
      ))}
    </>
  ),
  // Workbench in diagonal, with the slanted blades of the brand behind it.
  bench: ({ plane, ink }) => (
    <StrokeLayer
      paths={[
        { d: toPathData([[...BENCH_EDGE, { x: 1100, y: 1940 }, { x: -20, y: 1940 }]]), color: plane, width: 0, fill: true },
        { d: toPathData([BENCH_EDGE]), color: '#FFFFFF', width: 6, opacity: 0.6 },
        ...BENCH_BLADES.map((blade) => ({ d: toPathData([blade]), color: ink, width: 0, fill: true })),
      ]}
    />
  ),
};
