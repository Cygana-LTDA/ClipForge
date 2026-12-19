import { textMark, type TextMark } from '../../../runtime/text-marks.ts';

/**
 * Tiny source line. The box is 130 px in from both sides, so even a centered
 * two-line footnote stays inside the minimum safe margins (48 left, 130
 * right; docs/index.html#animacao-lint). Two lines at most: longer text is cut
 * with an ellipsis (the full source stays in the document and the Studio).
 */
export function FootnoteView({ text, top, size, color, fontFamily, mark }: { text: string; top: number; size: number; color: string; fontFamily: string; mark?: TextMark }) {
  return (
    <div
      {...textMark(mark)}
      style={{
        position: 'absolute',
        left: 130,
        right: 130,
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
