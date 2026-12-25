import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { bandFontSize, bandText, WIDE_BAND_TEXT, wideBandFontSize } from './band.ts';

export interface TitleBandViewProps {
  text: string;
  y: number;
  height: number;
  background: string;
  /** Band opacity, 0–1. */
  bandOpacity: number;
  textColor: string;
  fontFamily: string;
  opacity: number;
  dy: number;
  mark?: TextMark;
}

/** Full-width band centered on `y`, with the uppercase text centered in it. */
export function TitleBandView({ text, y, height, background, bandOpacity, textColor, fontFamily, opacity, dy, mark }: TitleBandViewProps) {
  const { horizontal, width } = useScreen();
  const shown = bandText(text);
  return (
    <div style={{ position: 'absolute', left: 0, top: y - height / 2, width, height, opacity, transform: `translateY(${dy.toFixed(3)}px)` }}>
      {/* The fill is its own box so only the band, not the text, takes `bandOpacity`. */}
      <div style={{ position: 'absolute', inset: 0, background, opacity: bandOpacity }} />
      <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '0 160px', boxSizing: 'border-box' }}>
        <div
          {...textMark(mark)}
          style={{
            color: textColor,
            fontFamily,
            fontSize: horizontal ? wideBandFontSize(shown) : bandFontSize(shown),
            fontWeight: 900,
            lineHeight: 1.08,
            letterSpacing: '0.01em',
            textAlign: 'center',
            textWrap: 'balance',
            maxWidth: horizontal ? WIDE_BAND_TEXT : 760,
          }}
        >
          {shown}
        </div>
      </div>
    </div>
  );
}
