import { useMemo } from 'react';
import type { GeoProjection } from 'd3-geo';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { countryFeature } from '../geo/atlas.ts';
import { projectedBounds, projectedPath, type Box } from '../geo/projection.ts';
import { flagSymbolId } from '../flags/flags.ts';
import { BoxClip, FlagSymbol, FullFrameSvg, useProjection, useSvgId } from '../MapCommon.tsx';
import { boxOf } from '../shared-props.ts';
import { staggerProgress } from '../timing.ts';
import type { FlagFillProps, FlagFillReveal } from './manifest.ts';

/** Rectangle the flag covers: the country's projected bounds, cut to the map box. */
export function flagRect(projection: GeoProjection, code: string, box: Box): Box {
  const b = projectedBounds(projection, countryFeature(code));
  return { left: Math.max(b.left, box.left), top: Math.max(b.top, box.top), right: Math.min(b.right, box.right), bottom: Math.min(b.bottom, box.bottom) };
}

export interface FlagShapeProps {
  code: string;
  projection: GeoProjection;
  box: Box;
  reveal: FlagFillReveal;
  /** 0..1 of the entrance. */
  progress: number;
  silhouetteColor: string;
  outlineColor: string;
  outlineWidth: number;
}

/** A country filled with its flag inside an <svg> (shared with maps.compare). */
export function FlagShape({ code, projection, box, reveal, progress, silhouetteColor, outlineColor, outlineWidth }: FlagShapeProps) {
  const geometry = useMemo(() => ({ d: projectedPath(projection, countryFeature(code)), rect: flagRect(projection, code, box) }), [projection, code, box.left, box.top, box.right, box.bottom]);
  const shapeId = useSvgId('flag-shape');
  const wipeId = useSvgId('flag-wipe');
  const boxId = useSvgId('flag-box');
  const { rect } = geometry;
  // The country touches the box: in the horizontal the outline goes whole around it (the vertical keeps its cut).
  const over = useScreen().horizontal ? outlineWidth : 0;
  const clip = { left: box.left - over, top: box.top - over, right: box.right + over, bottom: box.bottom + over };
  const p = reveal === 'none' ? 1 : progress;
  const wipeWidth = (rect.right - rect.left) * p;
  return (
    <g>
      <defs>
        <FlagSymbol code={code} />
        <BoxClip id={boxId} box={clip} />
        <clipPath id={shapeId}>
          <path d={geometry.d} />
        </clipPath>
        {reveal === 'wipe' && (
          <clipPath id={wipeId}>
            <rect x={rect.left} y={rect.top} width={wipeWidth} height={rect.bottom - rect.top} />
          </clipPath>
        )}
      </defs>
      <g clipPath={`url(#${boxId})`}>
        <path d={geometry.d} fill={silhouetteColor} />
        <g clipPath={`url(#${shapeId})`}>
          <g clipPath={reveal === 'wipe' ? `url(#${wipeId})` : undefined} opacity={reveal === 'fade' ? p : 1}>
            <use href={`#${flagSymbolId(code)}`} x={rect.left} y={rect.top} width={rect.right - rect.left} height={rect.bottom - rect.top} />
          </g>
        </g>
        {outlineWidth > 0 && <path d={geometry.d} fill="none" stroke={outlineColor} strokeWidth={outlineWidth} strokeLinejoin="round" />}
      </g>
    </g>
  );
}

/** map.flag-fill v1. */
export function FlagFill({ props }: { props: FlagFillProps }) {
  const frame = useFrame();
  const box = boxOf(props);
  const projection = useProjection(props.projection, [props.code], box);
  const silhouette = useColor(props.silhouetteColor);
  const outline = useColor(props.outlineColor);
  return (
    <FullFrameSvg>
      <FlagShape
        code={props.code}
        projection={projection}
        box={box}
        reveal={props.reveal}
        progress={staggerProgress(frame, 0, props.startFrame, 0, props.revealFrames)}
        silhouetteColor={silhouette}
        outlineColor={outline}
        outlineWidth={props.outlineWidth}
      />
    </FullFrameSvg>
  );
}
