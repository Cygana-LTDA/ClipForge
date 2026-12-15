import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { chipText, chipTranslateX } from './chip.ts';
import type { ChipAlign } from './manifest.ts';

export interface ChipViewProps {
  text: string;
  x: number;
  y: number;
  align: ChipAlign;
  size: number;
  dotColor: string;
  background: string;
  textColor: string;
  fontFamily: string;
  opacity: number;
  dy: number;
  mark?: TextMark;
  /** Letter spacing in em; the default is the v1 face (see ChipFace in chip.ts). */
  tracking?: number;
}

/** Dot + uppercase spaced text in a pill, anchored at (x, y) by `align`. */
export function ChipView({ text, x, y, align, size, dotColor, background, textColor, fontFamily, opacity, dy, mark, tracking = 0.16 }: ChipViewProps) {
  const dot = Math.round(size * 0.42);
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        display: 'flex',
        alignItems: 'center',
        gap: Math.round(size * 0.45),
        padding: `${Math.round(size * 0.42)}px ${Math.round(size * 0.75)}px`,
        borderRadius: 999,
        background,
        opacity,
        transform: `translate(${chipTranslateX(align)}, -50%) translateY(${dy.toFixed(3)}px)`,
        whiteSpace: 'nowrap',
      }}
    >
      <span aria-hidden="true" style={{ width: dot, height: dot, borderRadius: '50%', background: dotColor, flex: 'none' }} />
      <span
        {...textMark(mark)}
        style={{
          color: textColor,
          fontFamily,
          fontSize: size,
          fontWeight: 700,
          lineHeight: 1,
          letterSpacing: `${tracking}em`,
          fontVariantNumeric: 'tabular-nums',
          // Tracking adds space after the last glyph too; pull it back so the pill stays symmetric.
          marginRight: `-${tracking}em`,
        }}
      >
        {chipText(text)}
      </span>
    </div>
  );
}
