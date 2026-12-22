import type { CSSProperties } from 'react';
import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { COLUMN } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { fitLines, fitSize, KERNING_OFF } from '../shared/glyphs.ts';
import { LINE_HEIGHT, swapAt, swapSlices, type SwapSlice } from './logic.ts';
import type { WordRotateProps } from './manifest.ts';

/** text.word-rotate v1. */
export function WordRotate({ props }: { props: WordRotateProps }) {
  const frame = useFrame();
  const brand = useBrand();
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const wordColor = useColor(props.wordColor ?? useSurface().accent);
  const cues = useCues(props.words.length, props.cueWords, props.hold);
  const column = COLUMN[props.align];
  // One size for the sentence and every word, so nothing changes size when the word turns.
  const prefixSize = fitLines(face, props.prefix.split(/\s+/), column.width, 2, props.size, 52);
  const size = props.words.reduce((max, word) => fitSize(face, word, column.width, max), prefixSize);
  const height = Math.round(size * LINE_HEIGHT);
  const { current, progress } = swapAt(frame, cues, brand);
  const slices = swapSlices(progress, brand.gesture.swap.px, height);

  const line: CSSProperties = { fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, ...KERNING_OFF };
  const word = (index: number, slice: SwapSlice | null) => (
    <div
      key={index}
      style={{
        position: 'absolute',
        inset: 0,
        color: wordColor,
        whiteSpace: 'nowrap',
        // The window is the line box itself: the text moves inside a clip that does not.
        ...(slice ? { clipPath: `inset(${slice.top.toFixed(3)}px -200px ${slice.bottom.toFixed(3)}px -200px)` } : {}),
      }}
    >
      <div {...textMark({ prop: `/words/${index}`, place: '/y', maxLines: 1 })} style={slice ? { transform: `translateY(${slice.dy.toFixed(3)}px)` } : {}}>
        {props.words[index]}
      </div>
    </div>
  );
  return (
    <>
      <div style={{ position: 'absolute', left: column.left, top: props.y, width: column.width, transform: 'translateY(-50%)', textAlign: props.align, ...line }}>
        <div {...textMark({ prop: '/prefix', place: '/y', maxLines: 2 })} style={{ color, whiteSpace: 'pre-wrap' }}>
          {props.prefix}
        </div>
        <div style={{ position: 'relative', height }}>
          {progress < 1 && current > 0 && word(current - 1, slices.previous)}
          {word(current, progress < 1 ? slices.next : null)}
        </div>
      </div>
      <FullFrameGuard />
    </>
  );
}
