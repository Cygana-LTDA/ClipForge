/**
 * basic.title-card v1 — title over a solid background.
 *
 * Every animated value below is a pure function of useFrame(): the title is
 * fully visible on frame 0 (the hook rule wants text on the first frame) and
 * settles with a spring; the accent bar grows with a cubic-bezier. Seeking any
 * frame directly gives the same pixels as playing up to it.
 *
 * Layout uses the conservative safe area of docs/index.html#animacao-lint
 * (top 290, bottom 680, left 70, right 200 px in 1080 × 1920), so the title
 * never sits under the platform UI. In the horizontal the title takes the width, above the caption area.
 */

import type { CSSProperties } from 'react';
import { MOTION_V1 } from '../../../brand/motion-v1.ts';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { spring } from '../../../time/spring.ts';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { titleCardEntry, type TitleCardProps } from './manifest.ts';

const SAFE = { top: 290, bottom: 680, left: 70, right: 200 } as const;
const WIDE_SAFE = { top: 96, bottom: 392, left: 160, right: 160 } as const;

// Motion constants are part of v1's visual behaviour: changing them changes
// the frames of existing revisions, which needs a new template version.
const MOTION = MOTION_V1;
const ENTER_CURVE = cubicBezier(...MOTION.enterCurve);

/** Font size by length, decided from props only (no text measurement). */
export function titleFontSize(title: string): number {
  const length = [...title].length;
  if (length <= 18) return 128;
  if (length <= 36) return 104;
  if (length <= 56) return 88;
  return 76;
}

/** The same for the 1600 px of the horizontal: one or two lines, three only near the limit of characters. */
export function wideTitleFontSize(title: string): number {
  const length = [...title].length;
  if (length <= 18) return 180;
  if (length <= 36) return 148;
  if (length <= 56) return 120;
  return 104;
}

export function TitleCard({ props }: { props: TitleCardProps }) {
  const { frame, fps } = useFrameInfo();
  const { horizontal } = useScreen();
  const safe = horizontal ? WIDE_SAFE : SAFE;
  const background = useColor(props.background);
  const textColor = useColor(props.textColor);
  const accent = useColor('accent');
  const display = useFontFamily('display');

  const pop = spring({ frame, fps, from: 0.94, to: 1, config: MOTION.spring });
  const rise = interpolate(frame, [0, MOTION.enterFrames], [28, 0], { easing: ENTER_CURVE });
  const barWidth = interpolate(frame, [4, 4 + MOTION.enterFrames + 6], [0, 168], { easing: ENTER_CURVE });

  const justify = props.align === 'left' ? 'flex-start' : props.align === 'right' ? 'flex-end' : 'center';
  const box: CSSProperties = {
    position: 'absolute',
    top: safe.top,
    bottom: safe.bottom,
    left: safe.left,
    right: safe.right,
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: justify,
    gap: 36,
  };
  const title: CSSProperties = {
    margin: 0,
    color: textColor,
    fontFamily: display,
    fontWeight: 800,
    fontSize: horizontal ? wideTitleFontSize(props.title) : titleFontSize(props.title),
    lineHeight: 1.04,
    letterSpacing: '-0.01em',
    textAlign: props.align,
    whiteSpace: 'pre-wrap',
    overflowWrap: 'anywhere',
    textWrap: 'balance',
    transform: `translateY(${rise.toFixed(3)}px) scale(${pop.toFixed(5)})`,
    transformOrigin: props.align === 'left' ? 'left center' : props.align === 'right' ? 'right center' : 'center',
  };
  const bar: CSSProperties = {
    width: Number(barWidth.toFixed(3)),
    height: 10,
    borderRadius: 5,
    background: accent,
  };

  return (
    <div style={{ position: 'absolute', inset: 0, background }}>
      <div style={box}>
        <h1 {...textMark({ prop: '/title', maxLines: titleCardEntry.props.title.maxLines })} style={title}>{props.title}</h1>
        <div style={bar} />
      </div>
    </div>
  );
}
