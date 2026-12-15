import { useMemo, type ReactNode } from 'react';
import type { GeoProjection } from 'd3-geo';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { countryFeature } from '../geo/atlas.ts';
import { projectedPath } from '../geo/projection.ts';
import { BorderLines, FeatherMask, FullFrameSvg, MAP_FEATHER, LandFill, useProjection, useSvgId } from '../MapCommon.tsx';
import { boxOf } from '../shared-props.ts';
import { drawThenFill, staggerProgress } from '../timing.ts';
import type { MapHighlight, MapRevealProps, RevealMode } from './manifest.ts';

/** Resolves a color prop inside a list item (hooks cannot run in a loop of variable length). */
function ItemColor({ value, children }: { value: string; children: (color: string) => ReactNode }) {
  return <>{children(useColor(value))}</>;
}

export interface HighlightLayerProps {
  projection: GeoProjection;
  highlights: readonly MapHighlight[];
  mode: RevealMode;
  frame: number;
  startFrame: number;
  revealFrames: number;
  stagger: number;
  strokeWidth: number;
}

/** Highlighted countries over a land base (shared with the templates). */
export function HighlightLayer({ projection, highlights, mode, frame, startFrame, revealFrames, stagger, strokeWidth }: HighlightLayerProps) {
  const paths = useMemo(() => highlights.map((h) => projectedPath(projection, countryFeature(h.code))), [projection, highlights]);
  return (
    <>
      {highlights.map((highlight, i) => {
        const p = staggerProgress(frame, i, startFrame, stagger, revealFrames);
        if (p <= 0) return null;
        const { outline, fill } = mode === 'draw' ? drawThenFill(p) : { outline: 0, fill: p };
        return (
          <ItemColor key={`${highlight.code}-${i}`} value={highlight.color}>
            {(color) => (
              <g>
                {fill > 0 && <path d={paths[i]} fill={color} fillOpacity={fill} />}
                {mode === 'draw' && outline > 0 && (
                  <path d={paths[i]} fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinejoin="round" pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - outline} />
                )}
              </g>
            )}
          </ItemColor>
        );
      })}
    </>
  );
}

/** map.reveal v1 — fixed projection; highlights enter one after the other. */
export function MapReveal({ props }: { props: MapRevealProps }) {
  const frame = useFrame();
  const box = boxOf(props);
  // A focused map keeps its countries clear of the feathered top and bottom edges.
  const projection = useProjection(props.projection, props.focus, box, props.focus && props.focus.length > 0 ? MAP_FEATHER : 0);
  const land = useColor(props.landColor);
  const border = useColor(props.borderColor);
  const clipId = useSvgId('map-reveal-clip');
  return (
    <FullFrameSvg>
      <defs>
        <FeatherMask id={clipId} box={box} feather={MAP_FEATHER} />
      </defs>
      <g mask={`url(#${clipId})`}>
        <LandFill projection={projection} color={land} />
        <HighlightLayer
          projection={projection}
          highlights={props.highlights}
          mode={props.mode}
          frame={frame}
          startFrame={props.startFrame}
          revealFrames={props.revealFrames}
          stagger={props.stagger}
          strokeWidth={Math.max(4, props.borderWidth + 1)}
        />
        <BorderLines projection={projection} color={border} width={props.borderWidth} />
      </g>
    </FullFrameSvg>
  );
}
