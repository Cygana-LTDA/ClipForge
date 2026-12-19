import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { handleWatermarkEntry, type HandleWatermarkProps, type WatermarkAlign } from './manifest.ts';

/** Horizontal translate that puts the text's left edge, center or right edge on the anchor x. */
export function watermarkTranslateX(align: WatermarkAlign): string {
  return align === 'left' ? '0%' : align === 'right' ? '-100%' : '-50%';
}

export interface HandleViewProps {
  handle: string;
  x: number;
  y: number;
  align: WatermarkAlign;
  size: number;
  /** 0–1. */
  opacity: number;
  color: string;
  fontFamily: string;
  mark?: TextMark;
}

/**
 * The mark itself; templates draw it too (`handle` prop). No text-shadow: translucent text with a shadow drew
 * different antialiasing depending on the seek order in chrome-headless-shell (docs/index.html#animacao-pacote).
 */
export function HandleView({ handle, x, y, align, size, opacity, color, fontFamily, mark }: HandleViewProps) {
  return (
    <div
      {...textMark(mark)}
      style={{
        position: 'absolute',
        left: x,
        top: y,
        color,
        opacity,
        fontFamily,
        fontSize: size,
        fontWeight: 700,
        lineHeight: 1,
        letterSpacing: '0.02em',
        whiteSpace: 'nowrap',
        transform: `translate(${watermarkTranslateX(align)}, -50%)`,
      }}
    >
      {handle}
    </div>
  );
}

/** label.handle-watermark v1. */
export function HandleWatermark({ props }: { props: HandleWatermarkProps }) {
  return (
    <HandleView
      handle={props.handle}
      x={props.x}
      y={props.y}
      align={props.align}
      size={props.size}
      opacity={props.opacity / 100}
      color={useColor(props.color)}
      fontFamily={useFontFamily('display')}
      mark={{ prop: '/handle', place: '/y', role: 'decorative', maxLines: handleWatermarkEntry.props.handle.maxLines }}
    />
  );
}
