import { MOTION_V1 } from '../../../brand/motion-v1.ts';
import { useFontFamily } from '../../../runtime/environment.tsx';
import { useFillOn, useTextOn } from '../../text-on.ts';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { spring } from '../../../time/spring.ts';
import { ctaEndCardEntry, type CtaEndCardProps } from './manifest.ts';

/** Frames of one bob of the hand. */
const BOB_FRAMES = 24;

/** Vertical offset of the hand at `frame` (px): a triangle wave between 0 and `amplitude`. Pure. */
export function handBob(frame: number, amplitude: number): number {
  const phase = (((frame % BOB_FRAMES) + BOB_FRAMES) % BOB_FRAMES) / BOB_FRAMES;
  return amplitude * (1 - Math.abs(2 * phase - 1));
}

/** Own pointing-down hand (fist with the index finger down), 24 × 24 viewBox. */
function HandDown({ size, color, knuckle }: { size: number; color: string; knuckle: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" style={{ flex: 'none' }}>
      <rect x="5" y="1.5" width="14" height="11.5" rx="3.2" fill={color} />
      <rect x="9.6" y="9" width="4.8" height="13.5" rx="2.4" fill={color} />
      <rect x="2.6" y="5.2" width="4.4" height="6.6" rx="2.2" fill={color} />
      <path d="M9.2 3.8v4M12 3.8v4M14.8 3.8v4" stroke={knuckle} strokeWidth={1.2} strokeLinecap="round" fill="none" />
    </svg>
  );
}

/** ui.cta-end-card v1, v2 (brand color, text by contrast) and v3 (fill by the ground). */
export function CtaEndCard({ props }: { props: CtaEndCardProps }) {
  const { frame, fps } = useFrameInfo();
  const background = useFillOn(props.background);
  const textColor = useTextOn(background, props.textColor);
  const family = useFontFamily('display');
  const scale = spring({ frame, fps, from: 0.6, to: 1, config: MOTION_V1.spring });
  const size = props.size;
  return (
    <div
      style={{
        position: 'absolute',
        left: props.x,
        top: props.y,
        display: 'flex',
        alignItems: 'center',
        gap: Math.round(size * 0.4),
        padding: `${Math.round(size * 0.3)}px ${Math.round(size * 0.6)}px`,
        borderRadius: Math.round(size * 0.5),
        background,
        whiteSpace: 'nowrap',
        transform: `translate(-50%, -50%) scale(${scale.toFixed(5)})`,
      }}
    >
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: Math.round(size * 0.06) }}>
        <span
          {...textMark({ prop: '/prefix', maxLines: ctaEndCardEntry.props.prefix.maxLines })}
          style={{ color: textColor, fontFamily: family, fontSize: Math.max(24, Math.round(size * 0.5)), fontWeight: 800, lineHeight: 1, letterSpacing: '0.14em' }}
        >
          {props.prefix.toUpperCase()}
        </span>
        <span
          {...textMark({ prop: '/word', maxLines: ctaEndCardEntry.props.word.maxLines })}
          style={{ color: textColor, fontFamily: family, fontSize: size, fontWeight: 900, lineHeight: 1, letterSpacing: '-0.01em' }}
        >
          {props.word.toUpperCase()}
        </span>
      </div>
      <div style={{ transform: `translateY(${handBob(frame, size * 0.16).toFixed(3)}px)` }}>
        <HandDown size={Math.round(size * 1.15)} color={textColor} knuckle={background} />
      </div>
    </div>
  );
}
