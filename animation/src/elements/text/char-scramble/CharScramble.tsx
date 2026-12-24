import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { columnOf, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { advance, fitSize, graphemes, KERNING_OFF, textWidth } from '../shared/glyphs.ts';
import { scrambledChar } from './logic.ts';
import type { CharScrambleProps } from './manifest.ts';

const LINE_HEIGHT = 1.12;

/** text.char-scramble v1. */
export function CharScramble({ props }: { props: CharScrambleProps }) {
  const frame = useFrame();
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const scrambleColor = useColor(props.scrambleColor);
  const { horizontal } = useScreen();
  const { width } = columnOf(props.align, 'post', horizontal);
  const size = props.lines.reduce((max, line) => fitSize(face, line, width, max), props.size);
  const height = Math.round(size * LINE_HEIGHT);
  const top = props.y - (height * props.lines.length) / 2;
  let letter = 0;
  return (
    <>
      {props.lines.map((line, l) => (
        <div
          key={l}
          {...textMark({ prop: `/lines/${l}`, place: '/y', maxLines: 1 })}
          style={{ position: 'absolute', left: lineLeft(props.align, textWidth(face, line, size), 'post', horizontal), top: top + l * height, height, display: 'flex', fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, whiteSpace: 'pre', color, ...KERNING_OFF }}
        >
          {graphemes(line).map((final, i) => {
            const { char, settled } = scrambledChar(face, final, final === ' ' ? 0 : letter++, frame, props);
            return (
              <span key={i} style={{ width: advance(face, final) * size, display: 'flex', justifyContent: 'center', ...(settled ? {} : { color: scrambleColor }) }}>
                <span>{char}</span>
              </span>
            );
          })}
        </div>
      ))}
      <FullFrameGuard />
    </>
  );
}
