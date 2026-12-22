import { useBrand, useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { COLUMN, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { advance, fitLines, KERNING_OFF, placeWords, splitGlyphs } from '../shared/glyphs.ts';
import { letterPose } from './logic.ts';
import { perLetterScatterEntry, type PerLetterScatterProps } from './manifest.ts';

const LINE_HEIGHT = 1.12;
/** What the corner of a letter adds on each side, px per degree of turn: it goes to zero with the turn, so nothing jumps at rest. */
const TURNED = 0.8;
const MAX_LINES = perLetterScatterEntry.props.text.maxLines;

/** text.per-letter-scatter v1. */
export function PerLetterScatter({ props }: { props: PerLetterScatterProps }) {
  const frame = useFrame();
  const { motion, gesture } = useBrand();
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const { width } = COLUMN[props.align];
  const words = splitGlyphs(props.text);
  const texts = words.map((word) => word.text);
  const size = fitLines(face, texts, width, MAX_LINES, props.size, 66);
  const lines = placeWords(face, texts, size, width);
  const height = Math.round(size * LINE_HEIGHT);
  const top = props.y - (height * lines.length) / 2;
  return (
    <>
      {/* No line count in the mark: loose letters are not lines, and the lint would count them as such. */}
      <div {...textMark({ prop: '/text', place: '/y' })} style={{ position: 'absolute', left: 0, top: 0, color, fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, whiteSpace: 'pre', ...KERNING_OFF }}>
        {lines.map((line, l) =>
          line.words.map((placed) => {
            let x = lineLeft(props.align, line.width) + placed.x;
            return words[placed.index].glyphs.map((glyph) => {
              const left = x;
              const glyphWidth = advance(face, glyph.char) * size;
              x += glyphWidth;
              const pose = letterPose(glyph.index, frame, props, motion.enterCurve, gesture.staggerFrames);
              // Loose letters stay on screen: the text column is the box they are thrown in.
              const corner = Math.abs(pose.turn) * TURNED;
              const dx = Math.max(COLUMN.left.left + corner - left, Math.min(COLUMN.left.left + COLUMN.left.width - corner - glyphWidth - left, pose.dx));
              const resting = pose.dx === 0 && pose.dy === 0 && pose.turn === 0;
              return (
                <span key={glyph.index} style={{ position: 'absolute', left, top: top + l * height, ...(resting ? {} : { transform: `translate(${dx.toFixed(3)}px, ${pose.dy.toFixed(3)}px) rotate(${pose.turn.toFixed(3)}deg)` }) }}>
                  {glyph.char}
                </span>
              );
            });
          }),
        )}
      </div>
      <FullFrameGuard />
    </>
  );
}
