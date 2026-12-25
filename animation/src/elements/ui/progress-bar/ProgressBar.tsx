import { useColor } from '../../../runtime/environment.tsx';
import { FullFrameSvg, useSvgId } from '../../map/MapCommon.tsx';
import { useTracks } from '../../shared/tracks.ts';
import type { ProgressBarProps } from './manifest.ts';

const TOWARDS: Record<ProgressBarProps['direction'], readonly [number, number]> = { right: [1, 0], left: [-1, 0], down: [0, 1], up: [0, -1] };

/**
 * ui.progress-bar v1. The full part is the whole bar coming in from behind the edge: its tip keeps its shape, at 0 there is
 * nothing and at 1 it is exactly the bar. A fraction of a pixel is a paler edge, so that a slow bar does not go in steps.
 */
export function ProgressBar({ props }: { props: ProgressBarProps }) {
  const { at } = useTracks();
  const { x, y, width, height } = props;
  const [color, trackColor] = [useColor(props.color), useColor(props.trackColor)];
  const clip = useSvgId('progress-bar');
  const missing = 1 - at(props.progress, 'progress');
  const [dx, dy] = TOWARDS[props.direction];
  const bar = { width, height, rx: Math.min(props.radius, width / 2, height / 2) };
  return (
    <FullFrameSvg>
      <defs>
        <clipPath id={clip}>
          <rect x={x} y={y} {...bar} />
        </clipPath>
      </defs>
      {props.trackOpacity > 0 && <rect x={x} y={y} {...bar} fill={trackColor} opacity={props.trackOpacity} />}
      {missing < 1 && (
        <g clipPath={`url(#${clip})`}>
          <rect x={(x - dx * missing * width).toFixed(2)} y={(y - dy * missing * height).toFixed(2)} {...bar} fill={color} />
        </g>
      )}
    </FullFrameSvg>
  );
}
