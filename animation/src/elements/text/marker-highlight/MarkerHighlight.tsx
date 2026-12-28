import { useBrand, useColor, useFontFamily, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { useCues } from '../../shared/gesture.tsx';
import { columnOf, lineLeft } from '../shared/column.ts';
import { useTitleFace } from '../shared/face.ts';
import { balanced, fitParagraphs, KERNING_OFF, letters, placeParagraphs } from '../shared/glyphs.ts';
import { bandsOf, bandWidths, markedParagraphs, markedWords } from './logic.ts';
import { markerHighlightEntry, type MarkerHighlightProps } from './manifest.ts';

const LINE_HEIGHT = 1.26;
/** The band passes the letters by this much on each side, em. */
const BLEED = 0.12;
const MAX_LINES = markerHighlightEntry.props.text.maxLines;

/** text.marker-highlight v1. */
export function MarkerHighlight({ props }: { props: MarkerHighlightProps }) {
  const { words, marked } = markedWords(props.text);
  return <Marked props={props} texts={[words]} marked={marked} />;
}

/** text.marker-highlight v2: the lines of the author. */
export function MarkerHighlightV2({ props }: { props: MarkerHighlightProps }) {
  return <Marked props={props} {...markedParagraphs(props.text)} />;
}

function Marked({ props, texts, marked }: { props: MarkerHighlightProps; texts: string[][]; marked: ReadonlySet<number> }) {
  const frame = useFrame();
  const { motion } = useBrand();
  const { block } = useSurface();
  const face = useTitleFace();
  const family = useFontFamily('display');
  const color = useColor(props.textColor);
  const bandColor = useColor(props.bandColor ?? block.fill);
  const bandInk = useColor(props.bandTextColor ?? block.ink);
  const [start] = useCues(1, props.cueWord === undefined ? undefined : [props.cueWord], 0, props.startAt);
  const { horizontal } = useScreen();
  const column = columnOf(props.align, 'post', horizontal);
  const size = fitParagraphs(face, texts, column.width, horizontal ? 2 : MAX_LINES, props.size, 52);
  // Lines the author broke stay as they are.
  const even = horizontal && texts.length === 1;
  const lines = even ? balanced(column.width, (room) => placeParagraphs(face, texts, size, room)) : placeParagraphs(face, texts, size, column.width);
  const bands = bandsOf(lines, marked);
  const widths = bandWidths(bands, frame, start, props.frames, motion.enterCurve);
  const height = Math.round(size * LINE_HEIGHT);
  const top = props.y - (height * lines.length) / 2;
  const bleed = size * BLEED;
  // Each letter takes the ink of the band when the band passes its middle: the text ink may be the color of the band.
  const covered = (line: number, x: number) => bands.some((band, i) => band.line === line && widths[i] > 0 && x >= band.x && x <= band.x + widths[i]);
  return (
    <>
      {bands.map((band, i) =>
        widths[i] <= 0 ? null : (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: lineLeft(props.align, lines[band.line].width, 'post', horizontal) + band.x - bleed,
              top: top + band.line * height + height * 0.06,
              width: Number((widths[i] + 2 * bleed).toFixed(3)),
              height: height * 0.88,
              background: bandColor,
              borderRadius: 6,
            }}
          />
        ),
      )}
      <div {...textMark({ prop: '/text', place: '/y', maxLines: MAX_LINES })} style={{ position: 'absolute', left: 0, top: 0, color, fontFamily: family, fontWeight: face.weight, fontSize: size, lineHeight: `${height}px`, whiteSpace: 'pre', ...KERNING_OFF }}>
        {lines.map((line, l) => (
          <span key={l} style={{ position: 'absolute', left: lineLeft(props.align, line.width, 'post', horizontal), top: top + l * height }}>
            {line.words.map((word, w) => (
              <span key={w}>
                {marked.has(word.index) ? letters(face, word.text, size).map(({ char, middle }, c) => <span key={c} style={covered(l, word.x + middle) ? { color: bandInk } : {}}>{char}</span>) : word.text}{' '}
              </span>
            ))}
          </span>
        ))}
      </div>
      <FullFrameGuard />
    </>
  );
}
