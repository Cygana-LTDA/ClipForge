import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';

/**
 * Tiny source line. The box is 130 px in from both sides, so even a centered
 * two-line footnote stays inside the minimum safe margins (48 left, 130
 * right; docs/index.html#animacao-lint). Two lines at most: longer text is cut
 * with an ellipsis (the full source stays in the document and the Studio).
 * In the horizontal the line takes the whole text area.
 */
export function FootnoteView({ text, top, size, color, fontFamily, mark }: { text: string; top: number; size: number; color: string; fontFamily: string; mark?: TextMark }) {
  const { horizontal, width, textArea } = useScreen();
  return (
    <div
      {...textMark(mark)}
      style={{
        position: 'absolute',
        left: horizontal ? textArea.left : 130,
        right: horizontal ? width - textArea.right : 130,
        top,
        fontFamily,
        fontSize: size,
        fontWeight: 500,
        lineHeight: 1.25,
        color,
        textAlign: 'center',
        overflow: 'hidden',
        display: '-webkit-box',
        WebkitBoxOrient: 'vertical',
        WebkitLineClamp: 2,
        overflowWrap: 'anywhere',
      }}
    >
      {text}
    </div>
  );
}

/** Width of the note alone in the horizontal: what is left of the strip is for the @handle in the other corner. */
const WIDE_NOTE = 1300;
const WIDE_LINE_HEIGHT = 1.2;

/**
 * The note alone in the horizontal: on the left, under the caption area. The place of two lines is always kept and the
 * text sits on its floor, so a note of one line, the usual one, is far from the caption.
 */
export function WideFootnote({ text, top, size, color, fontFamily, mark }: { text: string; top: number; size: number; color: string; fontFamily: string; mark?: TextMark }) {
  const { textArea } = useScreen();
  return (
    <div style={{ position: 'absolute', left: textArea.left, top, width: WIDE_NOTE, height: 2 * WIDE_LINE_HEIGHT * size, display: 'flex', alignItems: 'flex-end' }}>
      <div
        {...textMark(mark)}
        style={{ fontFamily, fontSize: size, fontWeight: 500, lineHeight: WIDE_LINE_HEIGHT, color, overflow: 'hidden', display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 2, overflowWrap: 'anywhere' }}
      >
        {text}
      </div>
    </div>
  );
}
