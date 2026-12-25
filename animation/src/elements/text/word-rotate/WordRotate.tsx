import type { CSSProperties } from 'react';
import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { columnOf, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { advance, fitLines, fitSize, KERNING_OFF, textWidth } from '../shared/glyphs.ts';
import { LINE_HEIGHT, oneLineSize, swapAt, swapSlices, type SwapSlice } from './logic.ts';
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
  const { horizontal } = useScreen();
  const column = columnOf(props.align, 'post', horizontal);
  // The wide screen has room for the sentence and its last word side by side, as one reads it.
  const before = textWidth(face, props.prefix, 1) + advance(face, ' ');
  const widest = Math.max(...props.words.map((word) => textWidth(face, word, 1)));
  const oneLine = horizontal && !props.prefix.includes('\n') ? oneLineSize(before + widest, column.width, props.size) : null;
  // One size for the sentence and every word, so nothing changes size when the word turns.
  const prefixSize = fitLines(face, props.prefix.split(/\s+/), column.width, 2, props.size, 52);
  const size = oneLine ?? props.words.reduce((max, word) => fitSize(face, word, column.width, max), prefixSize);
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
  const turning = (
    <>
      {progress < 1 && current > 0 && word(current - 1, slices.previous)}
      {word(current, progress < 1 ? slices.next : null)}
    </>
  );
  if (oneLine !== null) {
    // The place of the longest word is kept, so the sentence stays still while the word turns.
    const left = lineLeft(props.align, (before + widest) * size, 'post', horizontal);
    const top = Math.round(props.y - height / 2);
    return (
      <>
        <div {...textMark({ prop: '/prefix', place: '/y', maxLines: 1 })} style={{ position: 'absolute', left, top, color, whiteSpace: 'pre', ...line }}>
          {props.prefix}
        </div>
        <div style={{ position: 'absolute', left: left + before * size, top, width: Math.ceil(widest * size), height, ...line }}>{turning}</div>
        <FullFrameGuard />
      </>
    );
  }
  return (
    <>
      <div style={{ position: 'absolute', left: column.left, top: props.y, width: column.width, transform: 'translateY(-50%)', textAlign: props.align, ...line }}>
        <div {...textMark({ prop: '/prefix', place: '/y', maxLines: 2 })} style={{ color, whiteSpace: 'pre-wrap' }}>
          {props.prefix}
        </div>
        <div style={{ position: 'relative', height }}>{turning}</div>
      </div>
      <FullFrameGuard />
    </>
  );
}
