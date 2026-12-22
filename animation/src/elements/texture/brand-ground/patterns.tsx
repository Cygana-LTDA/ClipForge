/**
 * The textures of texture.brand-ground, one entry per GroundPattern. The kit chooses which and how
 * strong (`look.ground`); nothing here knows a brand. To add one: a new name in GroundPattern
 * (src/brand/types.ts), an entry here and a new version of the element's manifest.
 */
import type { ReactNode } from 'react';
import type { GroundPattern } from '../../../brand/types.ts';
import { toPathData, type Pt } from '../../diagram/path.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { alphaHex } from '../../shared/card.tsx';
import { CELL, convergingCurves, PATH_ROUTES } from './logic.ts';

const whiteLines = (lines: readonly (readonly Pt[])[], alpha: number) => (
  <StrokeLayer paths={lines.map((line) => ({ d: toPathData([line]), color: '#FFFFFF', width: 3, opacity: alpha }))} />
);

export const PATTERNS: Readonly<Record<GroundPattern, (alpha: number, progress: number) => ReactNode>> = {
  none: () => null,
  grid: (alpha) => {
    const line = `#FFFFFF${alphaHex(alpha)}`;
    return (
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: 0,
          width: 1080,
          height: 1920,
          backgroundImage: `linear-gradient(90deg, ${line} 2px, #FFFFFF00 2px), linear-gradient(180deg, ${line} 2px, #FFFFFF00 2px)`,
          backgroundSize: `${CELL}px ${CELL}px`,
        }}
      />
    );
  },
  paths: (alpha) => whiteLines(PATH_ROUTES, alpha),
  curves: (alpha, progress) => whiteLines(convergingCurves(progress), alpha),
};
