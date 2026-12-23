import { MOTION_V1 } from '../../../brand/motion-v1.ts';
import { useFontFamily } from '../../../runtime/environment.tsx';
import { useFillOn, useTextOn } from '../../text-on.ts';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { spring } from '../../../time/spring.ts';
import { chevronOpacity } from './pulse.ts';
import { speedBadgeEntry, type SpeedBadgeProps } from './manifest.ts';

const CHEVRONS = 3;

function Chevron({ size, color, opacity }: { size: number; color: string; opacity: number }) {
  return (
    <svg width={size * 0.5} height={size * 0.8} viewBox="0 0 10 16" aria-hidden="true" fill="none" stroke={color} strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none', opacity }}>
      <path d="M2 2l6 6-6 6" />
    </svg>
  );
}

/** label.speed-badge v1, v2 (brand color, text by contrast) and v3 (fill by the ground). */
export function SpeedBadge({ props }: { props: SpeedBadgeProps }) {
  const { frame, fps } = useFrameInfo();
  const background = useFillOn(props.background);
  const textColor = useTextOn(background, props.textColor);
  const family = useFontFamily('display');
  const scale = props.pop ? spring({ frame, fps, from: 0.6, to: 1, config: MOTION_V1.spring }) : 1;
  const size = props.size;
  return (
    <div
      style={{
        position: 'absolute',
        left: props.x,
        top: props.y,
        display: 'flex',
        alignItems: 'center',
        gap: Math.round(size * 0.22),
        padding: `${Math.round(size * 0.2)}px ${Math.round(size * 0.5)}px`,
        borderRadius: 999,
        background,
        whiteSpace: 'nowrap',
        transform: `translate(-50%, -50%) scale(${scale.toFixed(5)})`,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center' }}>
        {Array.from({ length: CHEVRONS }, (_, i) => (
          <Chevron key={i} size={size} color={textColor} opacity={chevronOpacity(frame, i)} />
        ))}
      </div>
      <span
        {...textMark({ prop: '/text', maxLines: speedBadgeEntry.props.text.maxLines })}
        style={{ color: textColor, fontFamily: family, fontSize: size, fontWeight: 900, lineHeight: 1, letterSpacing: '-0.01em' }}
      >
        {props.text}
      </span>
    </div>
  );
}
