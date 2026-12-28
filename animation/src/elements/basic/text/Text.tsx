import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { textEntry, type TextProps } from './manifest.ts';

const MARK = { prop: '/text', maxLines: textEntry.props.text.maxLines } as const;

/**
 * basic.text v1 and v2 — static text block centered on (x, y), in pixels of the document's screen; v2 may put x on its
 * left or right edge (`anchor`). Wraps inside a box limited by the minimum safe margins (48 left, 130 right); in the
 * horizontal, by the text area. An edge at x also stops the box at the margin in front of it.
 */
export function Text({ props }: { props: TextProps }) {
  return <Block props={props} />;
}

/** basic.text v3: a width of its own, and the margins also stop a centered block that is not in the middle of the screen. */
export function TextV3({ props }: { props: TextProps }) {
  return <Block props={props} centered />;
}

function Block({ props, centered = false }: { props: TextProps; centered?: boolean }) {
  const color = useColor(props.color);
  const body = useFontFamily('body');
  const { horizontal, width, textArea } = useScreen();
  const [left, right] = horizontal ? [textArea.left, textArea.right] : [48, width - 130];
  const anchor = props.anchor ?? 'center';
  const room = anchor === 'left' ? right - props.x : anchor === 'right' ? props.x - left : centered ? 2 * Math.min(props.x - left, right - props.x) : 0;
  return (
    <div
      {...textMark(MARK)}
      style={{
        position: 'absolute',
        left: props.x,
        top: props.y,
        // Whole literals: it never moves, and lint:determinism reads a filled template as a resting animation.
        transform: anchor === 'left' ? 'translate(0, -50%)' : anchor === 'right' ? 'translate(-100%, -50%)' : 'translate(-50%, -50%)',
        width: props.width ?? 'max-content',
        // An x already past the margin leaves no room to wrap in: the full box then, and the lint names the overrun.
        maxWidth: props.width !== undefined ? undefined : room > 0 ? Math.min(room, right - left) : right - left,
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
