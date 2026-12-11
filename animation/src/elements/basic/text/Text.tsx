import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import type { TextProps } from './manifest.ts';

/**
 * basic.text v1 — static text block centered on (x, y), in 1080 × 1920 units.
 * Wraps inside a box limited by the minimum safe margins (48 left, 130 right).
 */
export function Text({ props }: { props: TextProps }) {
  const color = useColor(props.color);
  const body = useFontFamily('body');
  return (
    <div
      style={{
        position: 'absolute',
        left: props.x,
        top: props.y,
        transform: 'translate(-50%, -50%)',
        width: 'max-content',
        maxWidth: 1080 - 48 - 130,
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
