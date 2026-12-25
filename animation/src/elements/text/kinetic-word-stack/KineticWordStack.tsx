import { useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues, useGesture } from '../../shared/gesture.tsx';
import { columnOf, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { balanced, fitLines, fitSize, KERNING_OFF, placeWords } from '../shared/glyphs.ts';
import type { KineticWordStackProps } from './manifest.ts';

const LINE_HEIGHT = 1.08;

/** text.kinetic-word-stack v1. */
export function KineticWordStack({ props }: { props: KineticWordStackProps }) {
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const emphasisColor = useColor(props.emphasisColor ?? useSurface().accent);
  const part = useGesture();
  const count = props.words.length;
  const cued = (props.cueWords?.length ?? 0) > 0;
  const cues = useCues(count, props.cueWords, 0);
  const { horizontal } = useScreen();
  const column = columnOf(props.align, 'post', horizontal);
  // Spoken words follow the speech; without cues the order and the stagger are the brand's.
  const entrance = (index: number) => part(index, count, { exit: props.exit, ...(cued ? { start: cues[index] } : {}) });
  if (horizontal) {
    // One word per line is the vertical: here they stand side by side, in one line or two, each with its own entrance.
    const size = fitLines(face, props.words, column.width, 2, props.size, 66);
    const lines = balanced(column.width, (room) => placeWords(face, props.words, size, room));
    const height = Math.round(size * LINE_HEIGHT);
    const top = props.y - (height * lines.length) / 2;
    return (
      <>
        {lines.map((line, l) =>
          line.words.map(({ index, text, x }) => (
            <div
              key={index}
              {...textMark({ prop: `/words/${index}`, place: '/y', maxLines: 1 })}
              style={{ position: 'absolute', left: lineLeft(props.align, line.width, 'post', horizontal) + x, top: top + l * height, fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, whiteSpace: 'pre', color: index === props.emphasis ? emphasisColor : color, ...KERNING_OFF, ...entrance(index) }}
            >
              {text}
            </div>
          )),
        )}
        <FullFrameGuard />
      </>
    );
  }
  const size = props.words.reduce((max, word) => fitSize(face, word, column.width, max), props.size);
  const height = Math.round(size * LINE_HEIGHT);
  return (
    <>
      <div style={{ position: 'absolute', left: column.left, top: props.y - (height * count) / 2, width: column.width, textAlign: props.align, fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, ...KERNING_OFF }}>
        {props.words.map((word, index) => (
          <div
            key={index}
            {...textMark({ prop: `/words/${index}`, place: '/y', maxLines: 1 })}
            style={{ color: index === props.emphasis ? emphasisColor : color, whiteSpace: 'nowrap', ...entrance(index) }}
          >
            {word}
          </div>
        ))}
      </div>
      <FullFrameGuard />
    </>
  );
}
