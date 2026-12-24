import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { useTitleFace } from '../shared/face.ts';
import { KERNING_OFF } from '../shared/glyphs.ts';
import { repaintKey } from '../shared/repaint.ts';
import { POP_LINES, POP_PADDING, popLayout, popScale } from './logic.ts';
import type { TitlePopProps } from './manifest.ts';

const LINE_HEIGHT = 1.12;
const TAIL = 44;

/** text.title-pop v1. */
export function TitlePop({ props }: { props: TitlePopProps }) {
  const { frame, fps } = useFrameInfo();
  const { motion, look } = useBrand();
  const { ink, block } = useSurface();
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const { horizontal, width: screen } = useScreen();
  const [start] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.startAt);
  if (frame < start) return <FullFrameGuard />;
  const balloon = props.shape === 'balloon';
  const { size, lines, width } = popLayout(face, props.text, props.size, balloon, horizontal);
  const pad = balloon ? { x: POP_PADDING.x * size, y: POP_PADDING.y * size } : { x: 0, y: 0 };
  const box = { width: Math.ceil(width + 2 * pad.x), height: Math.ceil(lines.length * size * LINE_HEIGHT + 2 * pad.y) };
  const scale = popScale(frame - start, props.from, motion.spring, fps);
  const left = props.tail === 'left';
  // It grows from who speaks: the tip of the tail stays where it is.
  const origin = balloon ? `${left ? TAIL : box.width - TAIL}px ${box.height + TAIL}px` : '50% 50%';
  return (
    <>
      <div key={repaintKey(horizontal, scale)} style={{ position: 'absolute', left: Math.round(screen / 2 - box.width / 2), top: Math.round(props.y - box.height / 2), ...box, ...(scale !== 1 && { transform: `scale(${scale.toFixed(5)})`, transformOrigin: origin }) }}>
        {balloon && (
          <>
            <div style={{ position: 'absolute', left: 0, top: 0, ...box, background: block.fill, borderRadius: Math.min(look.pill.radius, 56, box.height / 2) }} />
            <div style={{ position: 'absolute', left: left ? TAIL : box.width - 2 * TAIL, top: box.height - 2, width: TAIL, height: TAIL, background: block.fill, clipPath: left ? 'polygon(0 0, 100% 0, 0 100%)' : 'polygon(0 0, 100% 0, 100% 100%)' }} />
          </>
        )}
        <div {...textMark({ prop: '/text', place: '/y', maxLines: POP_LINES })} style={{ position: 'absolute', left: pad.x, right: pad.x, top: pad.y, textAlign: 'center', whiteSpace: 'pre', fontFamily, fontWeight: face.weight, fontSize: size, lineHeight: LINE_HEIGHT, color: balloon ? block.ink : ink, ...KERNING_OFF }}>
          {lines.map((line) => line.words.map((word) => word.text).join(' ')).join('\n')}
        </div>
      </div>
      <FullFrameGuard />
    </>
  );
}
