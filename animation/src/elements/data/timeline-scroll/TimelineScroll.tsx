import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCardStyle } from '../../shared/card.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../../text/shared/face.ts';
import { cameraAt } from './logic.ts';
import { TimelineLane } from './TimelineLane.tsx';
import type { TimelineScrollProps } from './manifest.ts';

const STEP = 320;
const CARD = 260;
const LINE_X = 92;
const LINE = 6;
const NODE = 32;
const CARD_X = 150;
const CARD_WIDTH = 730;
/** Conservative safe area: a card that does not fit whole in it is not drawn, instead of being cut. */
const TOP = 200;
const BOTTOM = 1380;

/** data.timeline-scroll v1 and v2: only v2 has `startIndex`. */
export function TimelineScroll({ props }: { props: TimelineScrollProps }) {
  const frame = useFrame();
  const { horizontal } = useScreen();
  const { motion } = useBrand();
  const surface = useSurface();
  const face = useTitleFace();
  const card = useCardStyle();
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const { outline: line, track: inactive } = surface;
  const from = Math.min(props.startIndex ?? 0, props.items.length - 1);
  const each = props.hold + props.scroll;
  const cues = useCues(props.items.length, props.cueWords, each, -from * each);
  const { position, current } = cameraAt(frame, cues, props.scroll, motion.enterCurve, from);
  if (horizontal) return <TimelineLane props={props} position={position} current={current} />;
  const centerOf = (index: number) => props.y + (index - position) * STEP;
  const clamp = (y: number) => Math.max(TOP, Math.min(BOTTOM, y));
  const lineTop = clamp(centerOf(0));
  const lineEnd = clamp(centerOf(props.items.length - 1));
  return (
    <>
      <div style={{ position: 'absolute', left: LINE_X - LINE / 2, top: lineTop, width: LINE, height: Math.max(0, lineEnd - lineTop), background: inactive }} />
      {/* The part already travelled ends where the camera is. */}
      <div style={{ position: 'absolute', left: LINE_X - LINE / 2, top: lineTop, width: LINE, height: Math.max(0, props.y - lineTop), background: line }} />
      {props.items.map((item, index) => {
        const y = centerOf(index);
        if (y - CARD / 2 < TOP || y + CARD / 2 > BOTTOM) return null;
        const active = index === current;
        const full = active && props.current === 'block';
        return (
          <div key={index}>
            <div style={{ position: 'absolute', left: LINE_X - NODE / 2, top: y - NODE / 2, width: NODE, height: NODE, borderRadius: NODE, background: index <= current ? line : inactive }} />
            <div style={{ position: 'absolute', left: CARD_X, top: y - CARD / 2, width: CARD_WIDTH, height: CARD, boxSizing: 'border-box', padding: '0 40px', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 14, ...card, ...(full ? { background: surface.block.fill } : {}) }}>
              <div {...textMark({ prop: `/items/${index}/title`, place: '/y', maxLines: 1 })} style={{ fontFamily: display, fontWeight: face.weight, fontSize: 64, lineHeight: 1.1, color: full ? surface.block.ink : active ? surface.card.accent : surface.card.ink, whiteSpace: 'nowrap' }}>
                {item.title}
              </div>
              {item.text !== undefined && (
                <div {...textMark({ prop: `/items/${index}/text`, place: '/y', maxLines: 2 })} style={{ fontFamily: body, fontWeight: 500, fontSize: 44, lineHeight: 1.2, color: full ? surface.block.ink : surface.card.inkSoft }}>
                  {item.text}
                </div>
              )}
            </div>
          </div>
        );
      })}
      <FullFrameGuard />
    </>
  );
}
