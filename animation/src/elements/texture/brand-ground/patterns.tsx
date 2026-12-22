/**
 * The textures of texture.brand-ground, one entry per GroundPattern. The kit chooses which
 * (`look.ground`) and the surface how strong and in which color; nothing here knows a brand. To add one: a new name in GroundPattern
 * (src/brand/types.ts), an entry here and a new version of the element's manifest.
 */
import type { ReactNode } from 'react';
import type { BrandSurface, GroundPattern } from '../../../brand/types.ts';
import { toPathData, type Pt } from '../../diagram/path.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { alphaHex } from '../../shared/card.tsx';
import { CELL, convergingCurves, PATH_ROUTES } from './logic.ts';

type Lines = BrandSurface['texture'];

const routes = (lines: readonly (readonly Pt[])[], { color, alpha }: Lines) => (
  <StrokeLayer paths={lines.map((line) => ({ d: toPathData([line]), color, width: 3, opacity: alpha }))} />
);

export const PATTERNS: Readonly<Record<GroundPattern, (lines: Lines, progress: number) => ReactNode>> = {
  none: () => null,
  grid: ({ color, alpha }) => {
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
  paths: (lines) => routes(PATH_ROUTES, lines),
  curves: (lines, progress) => routes(convergingCurves(progress), lines),
};
