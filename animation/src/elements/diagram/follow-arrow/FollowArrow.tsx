import { useColor } from '../../../runtime/environment.tsx';
import { useTracks } from '../../shared/tracks.ts';
import { StrokeLayer } from '../StrokeLayer.tsx';
import { followArrow } from './geometry.ts';
import type { FollowArrowProps } from './manifest.ts';

const line = (places: readonly (readonly [number, number])[]) => places.map(([x, y], i) => `${i === 0 ? 'M' : 'L'}${x.toFixed(2)} ${y.toFixed(2)}`).join('');

/** diagram.follow-arrow v1. */
export function FollowArrow({ props }: { props: FollowArrowProps }) {
  const { at } = useTracks();
  const color = useColor(props.color);
  const { shaft, head, outline } = followArrow(at(props.x, 'x'), at(props.y, 'y'), at(props.side, 'side'), props.gap + at(props.away, 'away'), props.length, props.thickness);
  const tip = `${line(head)}Z`;
  return <StrokeLayer paths={[{ d: line(shaft), color, width: props.thickness }, { d: tip, color, width: props.thickness, fill: true }, { d: tip, color, width: outline }]} />;
}
