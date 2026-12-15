import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { chipEntrance } from './chip.ts';
import { ChipView } from './ChipView.tsx';
import { chipEntry, type ChipProps } from './manifest.ts';

/** label.chip v1. */
export function Chip({ props }: { props: ChipProps }) {
  const frame = useFrame();
  const entrance = chipEntrance(frame, props.enterFrames);
  return (
    <ChipView
      text={props.text}
      x={props.x}
      y={props.y}
      align={props.align}
      size={props.size}
      dotColor={useColor(props.dotColor)}
      background={useColor(props.background)}
      textColor={useColor(props.textColor)}
      fontFamily={useFontFamily('display')}
      opacity={entrance.opacity}
      dy={entrance.dy}
      mark={{ prop: '/text', maxLines: chipEntry.props.text.maxLines }}
    />
  );
}
