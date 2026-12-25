import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useTextOn } from '../../text-on.ts';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { repaintKey } from '../../text/shared/repaint.ts';
import { CHIP_FACE_V1, CHIP_FACE_V2, chipEntrance, type ChipFace } from './chip.ts';
import { ChipView } from './ChipView.tsx';
import { chipEntry, type ChipProps } from './manifest.ts';

function ChipLayer({ props, face }: { props: ChipProps; face: ChipFace }) {
  const frame = useFrame();
  const background = useColor(props.background);
  const entrance = chipEntrance(frame, props.enterFrames);
  return (
    <ChipView
      key={repaintKey(useScreen().horizontal, entrance.opacity, entrance.dy)}
      text={props.text}
      x={props.x}
      y={props.y}
      align={props.align}
      size={props.size}
      dotColor={useColor(props.dotColor)}
      background={background}
      textColor={useTextOn(background, props.textColor)}
      fontFamily={useFontFamily(face.font)}
      tracking={face.tracking}
      opacity={entrance.opacity}
      dy={entrance.dy}
      mark={{ prop: '/text', maxLines: chipEntry.props.text.maxLines, role: 'secondary' }}
    />
  );
}

/** label.chip v1: display font with wide tracking (unchanged since F2). */
export function Chip({ props }: { props: ChipProps }) {
  return <ChipLayer props={props} face={CHIP_FACE_V1} />;
}

/** label.chip v2 and v3: JetBrains Mono (brand `mono` token). */
export function ChipV2({ props }: { props: ChipProps }) {
  return <ChipLayer props={props} face={CHIP_FACE_V2} />;
}
