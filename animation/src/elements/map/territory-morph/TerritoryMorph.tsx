import { useMemo } from 'react';
import type { GeoProjection } from 'd3-geo';
import { useColor } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { countryFeature, mergedTerritory } from '../geo/atlas.ts';
import { projectedPath } from '../geo/projection.ts';
import { BorderLines, FeatherMask, FullFrameSvg, MAP_FEATHER, LandFill, useProjection, useSvgId } from '../MapCommon.tsx';
import { boxOf } from '../shared-props.ts';
import { morphState, type MorphState } from '../timing.ts';
import type { TerritoryKeyframe, TerritoryMorphProps } from './manifest.ts';

/**
 * Opacity of each country at a morph state: 1 when in both keyframes,
 * fading in (mix) when it joins, fading out (1 − mix) when it leaves.
 * Sorted by code so the drawing order never depends on the prop order.
 */
export function countryOpacities(keyframes: readonly { codes: readonly string[] }[], state: MorphState): [string, number][] {
  const current = new Set(keyframes[state.index].codes.map((c) => c.toUpperCase()));
  const previous = new Set(state.index > 0 ? keyframes[state.index - 1].codes.map((c) => c.toUpperCase()) : []);
  const out: [string, number][] = [];
  for (const code of [...new Set([...current, ...previous])].sort()) {
    const opacity = (current.has(code) ? state.mix : 0) + (previous.has(code) ? 1 - state.mix : 0);
    if (opacity > 0) out.push([code, Math.min(1, opacity)]);
  }
  return out;
}

export interface TerritoryLayerProps {
  projection: GeoProjection;
  keyframes: readonly TerritoryKeyframe[];
  state: MorphState;
  /** `fill` draws the countries (under the borders), `outline` the territory contour (above them). */
  part: 'fill' | 'outline';
  color: string;
  outlineColor: string;
  outlineWidth: number;
}

/** Territory countries and outline over a land base (shared with maps.timeline). */
export function TerritoryLayer({ projection, keyframes, state, part, color, outlineColor, outlineWidth }: TerritoryLayerProps) {
  const geometry = useMemo(() => {
    const countries = new Map<string, string>();
    for (const keyframe of keyframes) {
      for (const code of keyframe.codes) {
        const key = code.toUpperCase();
        if (!countries.has(key)) countries.set(key, projectedPath(projection, countryFeature(key)));
      }
    }
    const outlines = keyframes.map((k) => projectedPath(projection, mergedTerritory(k.codes)));
    return { countries, outlines };
  }, [projection, keyframes]);
  if (part === 'fill') {
    return (
      <>
        {countryOpacities(keyframes, state).map(([code, opacity]) => (
          <path key={code} d={geometry.countries.get(code)} fill={color} fillOpacity={opacity} />
        ))}
      </>
    );
  }
  return (
    <>
      {outlineWidth > 0 && state.index > 0 && state.mix < 1 && (
        <path d={geometry.outlines[state.index - 1]} fill="none" stroke={outlineColor} strokeWidth={outlineWidth} strokeLinejoin="round" strokeOpacity={1 - state.mix} />
      )}
      {outlineWidth > 0 && (
        <path d={geometry.outlines[state.index]} fill="none" stroke={outlineColor} strokeWidth={outlineWidth} strokeLinejoin="round" strokeOpacity={state.mix} />
      )}
    </>
  );
}

/** map.territory-morph v1 — keyframes share the layer duration; cross-fade between them. */
export function TerritoryMorph({ props }: { props: TerritoryMorphProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const box = boxOf(props);
  // A focused map keeps its countries clear of the feathered top and bottom edges.
  const projection = useProjection(props.projection, props.focus, box, props.focus && props.focus.length > 0 ? MAP_FEATHER : 0);
  const color = useColor(props.color);
  const outline = useColor(props.outlineColor);
  const land = useColor(props.landColor);
  const border = useColor(props.borderColor);
  const clipId = useSvgId('territory-clip');
  const state = morphState(frame, props.keyframes.length, durationInFrames, props.transitionFrames);
  return (
    <FullFrameSvg>
      <defs>
        <FeatherMask id={clipId} box={box} feather={MAP_FEATHER} />
      </defs>
      <g mask={`url(#${clipId})`}>
        <LandFill projection={projection} color={land} />
        <TerritoryLayer projection={projection} keyframes={props.keyframes} state={state} part="fill" color={color} outlineColor={outline} outlineWidth={props.outlineWidth} />
        <BorderLines projection={projection} color={border} width={props.borderWidth} />
        <TerritoryLayer projection={projection} keyframes={props.keyframes} state={state} part="outline" color={color} outlineColor={outline} outlineWidth={props.outlineWidth} />
      </g>
    </FullFrameSvg>
  );
}
