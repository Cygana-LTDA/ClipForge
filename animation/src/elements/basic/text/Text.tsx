import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { textEntry, type TextProps } from './manifest.ts';

const MARK = { prop: '/text', maxLines: textEntry.props.text.maxLines } as const;

/**
 * basic.text v1 — static text block centered on (x, y), in pixels of the document's screen.
 * Wraps inside a box limited by the minimum safe margins (48 left, 130 right); in the horizontal, by the text area.
 */
export function Text({ props }: { props: TextProps }) {
  const color = useColor(props.color);
  const body = useFontFamily('body');
  const { horizontal, width, textArea } = useScreen();
  return (
    <div
      {...textMark(MARK)}
      style={{
        position: 'absolute',
        left: props.x,
        top: props.y,
        transform: 'translate(-50%, -50%)',
        width: 'max-content',
        maxWidth: horizontal ? textArea.right - textArea.left : width - 48 - 130,
        color,
        fontFamily: body,
        fontWeight: 700,
        fontSize: props.size,
        lineHeight: 1.15,
        textAlign: props.align,
        whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere',
      }}
    >
      {props.text}
    </div>
  );
}
