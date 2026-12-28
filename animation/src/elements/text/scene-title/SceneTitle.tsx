import type { CSSProperties } from 'react';
import type { KeywordShape } from '../../../brand/types.ts';
import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useTextOn } from '../../text-on.ts';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { columnOf, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { KERNING_OFF } from '../shared/glyphs.ts';
import { lineHeightOf, SHAPE_DROP, SHAPE_HEIGHT, SHAPE_PADDING, TITLE_LINES, titleLayout } from './logic.ts';
import type { SceneTitleProps } from './manifest.ts';

/** Outline of the filled shapes, in the box of the keyword. */
const OUTLINE: Record<Exclude<KeywordShape, 'color'>, CSSProperties> = {
  key: { borderRadius: 18 },
  pill: { borderRadius: 999 },
  cut: { clipPath: 'polygon(0.16em 0, 100% 0, calc(100% - 0.16em) 100%, 0 100%)' },
  tag: { clipPath: 'polygon(0.42em 0, 100% 0, 100% 100%, 0.42em 100%, 0 50%)' },
};

/** text.scene-title v1 to v3: v1 has no `area`, and only v3 has the colors of the keyword. */
export function SceneTitle({ props }: { props: SceneTitleProps }) {
  const frame = useFrame();
  const { motion } = useBrand();
  const face = useTitleFace();
  const fontFamily = useFontFamily('display');
  const { ink, accent, ground, block, keyword: shape } = useSurface();
  const chosen = useColor(props.keywordColor ?? 'fg');
  const onChosen = useTextOn(chosen, props.keywordTextColor);
  const fill = props.keywordColor === undefined ? block.fill : chosen;
  const letters = shape === 'color' ? (props.keywordColor === undefined ? accent : chosen) : props.keywordColor === undefined && props.keywordTextColor === undefined ? block.ink : onChosen;
  const [enterAt] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.keywordAt);
  const part = useGesture();
  const { horizontal } = useScreen();
  const { size, lines } = titleLayout(face, props.text, columnOf(props.align, props.area, horizontal).width, props.size, shape, horizontal);
  const height = Math.round(size * lineHeightOf(shape));
  const shapeHeight = Math.round(size * SHAPE_HEIGHT);
  const shapeTop = (height - shapeHeight) / 2 + Math.round(size * SHAPE_DROP);
  // On screen from frame 0, the word is at rest: a hook does not start with its main word on the way.
  const moving = enterAt > 0 && frame < enterAt + motion.enterFrames;
  const entrance = enterAt > 0 ? part(0, 1, { start: enterAt }) : {};
  const placed = lines.flatMap((line, l) => line.parts.map((item) => ({ ...item, left: lineLeft(props.align, line.width, props.area, horizontal) + item.x, top: props.top + l * height })));
  const mark = textMark({ prop: '/text', place: '/top', maxLines: TITLE_LINES });
  const type = { fontFamily, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, whiteSpace: 'pre', ...KERNING_OFF } as const;
  return (
    <>
      <div {...mark} style={{ position: 'absolute', left: 0, top: 0, color: ink, ...type }}>
        {placed.map((item, i) => (item.keyword ? null : <span key={i} style={{ position: 'absolute', left: item.left, top: item.top }}>{item.text}</span>))}
      </div>
      {placed.map((item, i) =>
        item.keyword ? (
          // The word moves inside its own place, so it never passes over the words around it. Its mark is another
          // one, and without the shape: the lint reads one ink per mark and hides the marked text to see behind it.
          <div key={i} style={{ position: 'absolute', left: item.left, top: item.top, width: item.width, height: height + size * SHAPE_DROP, ...type, ...(moving && { clipPath: 'inset(0)' }) }}>
            <div style={{ position: 'absolute', left: 0, top: 0, width: item.width, height, ...entrance }}>
              {shape !== 'color' && <div style={{ position: 'absolute', left: 0, top: shapeTop, width: item.width, height: shapeHeight, background: fill, ...OUTLINE[shape] }} />}
              {shape === 'tag' && <div style={{ position: 'absolute', left: '0.38em', top: shapeTop + shapeHeight / 2 - 9, width: 18, height: 18, borderRadius: 9, background: ground }} />}
              <span {...mark} style={{ position: 'absolute', left: SHAPE_PADDING[shape].left * size, color: letters }}>{item.text}</span>
            </div>
          </div>
        ) : null,
      )}
      <FullFrameGuard />
    </>
  );
}
