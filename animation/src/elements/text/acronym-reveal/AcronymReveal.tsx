import { useBrand, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { cubicBezier } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { StrokeLayer } from '../../diagram/StrokeLayer.tsx';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { useTitleFace } from '../shared/face.ts';
import { KERNING_OFF } from '../shared/glyphs.ts';
import { acronymLayout, wideAcronymLayout } from './logic.ts';
import type { AcronymRevealProps } from './manifest.ts';

const STROKE = 6;

/** text.acronym-reveal v1. */
export function AcronymReveal({ props }: { props: AcronymRevealProps }) {
  const frame = useFrame();
  const { motion, gesture } = useBrand();
  const { ink, accent, outline } = useSurface();
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const part = useGesture();
  const { horizontal, width: screen } = useScreen();
  const { items, openAt, frames } = props;
  const { size, height, wordSize, closed, open, linkLeft, linkWidth, wordLeft, wordWidth, shift } = horizontal ? wideAcronymLayout(face, items, props.y, props.size, screen / 2) : acronymLayout(face, items, props.y, props.size);
  const easing = cubicBezier(...motion.enterCurve);
  // Down first and then to the side, so that two letters never pass over each other.
  const down = interpolate(frame, [openAt, openAt + frames * 0.7], [0, 1], { easing });
  const aside = interpolate(frame, [openAt + frames * 0.35, openAt + frames], [0, 1], { easing });
  // Without narration, the first word enters when the letters arrive.
  const cues = useCues(items.length, props.cueWords, Math.max(gesture.staggerFrames, 4), openAt + frames);
  const type = { position: 'absolute', whiteSpace: 'pre', fontFamily, fontWeight: face.weight, lineHeight: `${height}px`, ...KERNING_OFF } as const;
  return (
    <>
      {items.map((item, i) => {
        const x = closed[i].x + (open[i].x - closed[i].x) * aside;
        const y = closed[i].y + (open[i].y - closed[i].y) * down;
        const start = cues[i];
        return (
          <div key={i}>
            <div {...textMark({ prop: `/items/${i}/letter`, place: '/y', maxLines: 1 })} style={{ ...type, left: Number((x - size).toFixed(3)), top: Number((y - height / 2).toFixed(3)), width: size * 2, textAlign: 'center', fontSize: size, color: accent }}>
              {item.letter}
            </div>
            {/* The word moves inside its own line, so it never passes over the stroke. */}
            <div style={{ position: 'absolute', left: wordLeft + (shift?.[i] ?? 0), top: open[i].y - height / 2, width: wordWidth, height, ...(frame < start + motion.enterFrames && { clipPath: 'inset(0)' }) }}>
              <div {...textMark({ prop: `/items/${i}/word`, place: '/y', maxLines: 1 })} style={{ ...type, left: 0, top: 0, fontSize: wordSize, color: ink, ...part(i, items.length, { start, travelPx: Math.min(gesture.travelPx, wordSize) }) }}>
                {item.word}
              </div>
            </div>
          </div>
        );
      })}
      <StrokeLayer
        paths={items.flatMap((_, i) => {
          const drawn = interpolate(frame, [cues[i], cues[i] + motion.enterFrames], [0, linkWidth], { easing });
          const from = linkLeft + (shift?.[i] ?? 0);
          return drawn <= 0 ? [] : [{ d: `M${from.toFixed(2)} ${open[i].y.toFixed(2)}H${(from + drawn).toFixed(2)}`, color: outline, width: STROKE }];
        })}
      />
    </>
  );
}
