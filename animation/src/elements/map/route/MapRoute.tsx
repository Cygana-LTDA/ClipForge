import { useMemo, type CSSProperties } from 'react';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import type { PathPoint } from '../../../time/path.ts';
import { Travel } from '../../shared/Travel.tsx';
import { useTracks } from '../../shared/tracks.ts';
import { drawnLength, walkOf } from '../../shared/walk.ts';
import { BorderLines, FeatherMask, FullFrameSvg, LandFill, useSvgId } from '../MapCommon.tsx';
import { HighlightLayer } from '../reveal/MapReveal.tsx';
import { boxOf, MAP_FEATHER } from '../shared-props.ts';
import { mapRouteEntry, type MapRouteProps } from './manifest.ts';
import { buildRoute } from './route.ts';

const LABEL_LINES = mapRouteEntry.props.stops.of.fields.label.maxLines;

/** map.route v1: the map, the marks of the stops, the line and the layers over it, and the names on top. */
export function MapRoute({ props }: { props: MapRouteProps }) {
  const { read, frame } = useTracks();
  const { horizontal } = useScreen();
  const stopColor = useColor(props.stopColor);
  const labelColor = useColor(props.labelColor);
  const font = useFontFamily('body');
  const route = useMemo(() => buildRoute(props, horizontal), [props, horizontal]);
  const walk = walkOf(route.path, read(props.progress, 'progress'), route.length);
  // Half a pixel: the last frame of a movement may stop a rounding short of the stop.
  const reached = props.stopsShow === 'reached' ? drawnLength(walk, 'stay', frame) + 0.5 : Infinity;
  const shown = route.path.nodes.map(({ length }) => length <= reached);
  return (
    <>
      {props.land && <Land props={props} projection={route.projection} />}
      {props.stopSize > 0 && (
        <FullFrameSvg>
          {route.stops.map(({ x, y }, i) => shown[i] && <circle key={i} cx={x.toFixed(2)} cy={y.toFixed(2)} r={props.stopSize / 2} fill={stopColor} />)}
        </FullFrameSvg>
      )}
      <Travel walk={walk} props={props} frame={frame} />
      {props.stops.map(({ label, labelSide }, i) =>
        label !== undefined && shown[i] ? (
          <div key={i} {...textMark({ prop: `/stops/${i}/label`, place: `/stops/${i}/labelSide`, maxLines: LABEL_LINES })} style={{ ...labelPlace(route.stops[i], labelSide, props.stopSize / 2 + 14), color: labelColor, fontFamily: font, fontSize: props.labelSize }}>
            {label}
          </div>
        ) : null,
      )}
    </>
  );
}

MapRoute.hosts = (props: MapRouteProps) => props.layers.map((layer) => layer.content);

function Land({ props, projection }: { props: MapRouteProps; projection: ReturnType<typeof buildRoute>['projection'] }) {
  const land = useColor(props.landColor);
  const border = useColor(props.borderColor);
  const maskId = useSvgId('map-route');
  return (
    <FullFrameSvg>
      <defs>
        <FeatherMask id={maskId} box={boxOf(props)} feather={MAP_FEATHER} />
      </defs>
      <g mask={`url(#${maskId})`}>
        <LandFill projection={projection} color={land} />
        <HighlightLayer projection={projection} highlights={props.highlights} mode="fill" frame={1} startFrame={0} revealFrames={1} stagger={0} strokeWidth={props.borderWidth} />
        <BorderLines projection={projection} color={border} width={props.borderWidth} />
      </g>
    </FullFrameSvg>
  );
}

/** The name stands still, by the side of its stop that was asked for. */
const LABEL_PLACES: Record<MapRouteProps['stops'][number]['labelSide'], { away: [number, number]; style: CSSProperties }> = {
  above: { away: [0, -1], style: { transform: 'translate(-50%, -100%)' } },
  below: { away: [0, 1], style: { transform: 'translate(-50%, 0)' } },
  left: { away: [-1, 0], style: { transform: 'translate(-100%, -50%)' } },
  right: { away: [1, 0], style: { transform: 'translate(0, -50%)' } },
};

function labelPlace({ x, y }: PathPoint, side: keyof typeof LABEL_PLACES, gap: number): CSSProperties {
  const { away: [dx, dy], style } = LABEL_PLACES[side];
  return { position: 'absolute', left: Math.round(x + dx * gap), top: Math.round(y + dy * gap), ...style, whiteSpace: 'nowrap', fontWeight: 700, lineHeight: 1.15 };
}
