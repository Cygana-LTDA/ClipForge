import { MOTION_V1 } from '../../../brand/motion-v1.ts';
import { useFontFamily } from '../../../runtime/environment.tsx';
import { useFillOn, useTextOn } from '../../text-on.ts';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { spring } from '../../../time/spring.ts';
import { textMark } from '../../../runtime/text-marks.ts';
import { numberBadgeEntry, type NumberBadgeProps } from './manifest.ts';

// Part of v1's visual behaviour: changing the spring changes existing frames.
const POP_SPRING = MOTION_V1.spring;

/** Scale of the badge at a frame (pure; exported for tests). */
export function badgeScale(frame: number, fps: number, pop: boolean): number {
  return pop ? spring({ frame, fps, from: 0.6, to: 1, config: POP_SPRING }) : 1;
}

/** Font size by length: short numbers fill more of the badge. */
export function badgeFontSize(text: string, size: number): number {
  const length = [...text].length;
  return Math.max(24, Math.round(size * (length <= 2 ? 0.5 : length <= 3 ? 0.4 : 0.3)));
}

/** text.number-badge v1 and v2 (colors by the ground). */
export function NumberBadge({ props }: { props: NumberBadgeProps }) {
  const { frame, fps } = useFrameInfo();
  const background = useFillOn(props.background);
  const textColor = useTextOn(background, props.textColor);
  const family = useFontFamily('display');
  const scale = badgeScale(frame, fps, props.pop);
  return (
    <div
      {...textMark({ prop: '/text', maxLines: numberBadgeEntry.props.text.maxLines })}
      style={{
        position: 'absolute',
        left: props.x - props.size / 2,
        top: props.y - props.size / 2,
        width: props.size,
        height: props.size,
        borderRadius: props.shape === 'circle' ? '50%' : Math.round(props.size * 0.22),
        background,
        color: textColor,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontFamily: family,
        fontSize: badgeFontSize(props.text, props.size),
        fontWeight: 900,
        lineHeight: 1,
        whiteSpace: 'nowrap',
        transform: `scale(${scale.toFixed(5)})`,
      }}
    >
      {props.text}
    </div>
  );
}
