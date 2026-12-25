import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { repaintKey } from '../../text/shared/repaint.ts';
import { leaderProgress } from './geometry.ts';
import { LeaderLineView } from './LeaderLineView.tsx';
import { leaderLineEntry, type LeaderLineProps } from './manifest.ts';

/** label.leader-line v1. */
export function LeaderLine({ props }: { props: LeaderLineProps }) {
  const frame = useFrame();
  const progress = leaderProgress(frame, props.drawFrames);
  return (
    <LeaderLineView
      key={repaintKey(useScreen().horizontal, progress.line, progress.text)}
      text={props.text}
      anchorX={props.anchorX}
      anchorY={props.anchorY}
      labelX={props.labelX}
      labelY={props.labelY}
      size={props.size}
      color={useColor(props.color)}
      textColor={useColor(props.textColor)}
      fontFamily={useFontFamily('display')}
      line={progress.line}
      textOpacity={progress.text}
      mark={{ prop: '/text', place: '/labelX', maxLines: leaderLineEntry.props.text.maxLines }}
    />
  );
}
