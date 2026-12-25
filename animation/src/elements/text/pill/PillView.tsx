/**
 * Presentational pill: rounded bar centered horizontally on the screen with one line
 * of text and an optional speaker glyph. The glyph is our own SVG instead of
 * the 🔊 emoji: an emoji would come from a system font (not from the brand
 * kit) and look different on each machine.
 */

import { useScreen } from '../../../runtime/screen.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import type { PillIcon } from './manifest.ts';

/** Font size by length (decided from props, no text measurement). */
export function pillFontSize(text: string, height: number): number {
  const length = [...text].length;
  const base = length <= 20 ? 0.52 : length <= 26 ? 0.47 : length <= 32 ? 0.42 : 0.38;
  return Math.max(24, Math.round(height * base));
}

function SoundGlyph({ size, color }: { size: number; color: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke={color} strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" style={{ flex: 'none' }}>
      <path d="M3 9.5h3.5L12 5v14l-5.5-4.5H3z" fill={color} />
      <path d="M15.5 9a4.2 4.2 0 0 1 0 6" />
      <path d="M18.5 6.2a8.2 8.2 0 0 1 0 11.6" />
    </svg>
  );
}

export function PillView({ text, icon, y, width, height, background, textColor, fontFamily, mark }: { text: string; icon: PillIcon; y: number; width: number; height: number; background: string; textColor: string; fontFamily: string; mark?: TextMark }) {
  const fontSize = pillFontSize(text, height);
  return (
    <div
      {...textMark(mark)}
      style={{
        position: 'absolute',
        left: useScreen().width / 2 - width / 2,
        top: y - height / 2,
        width,
        height,
        borderRadius: height / 2,
        background,
        color: textColor,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: Math.round(fontSize * 0.35),
        padding: `0 ${Math.round(height * 0.4)}px`,
        boxSizing: 'border-box',
        fontFamily,
        fontSize,
        fontWeight: 800,
        lineHeight: 1,
        letterSpacing: '-0.005em',
        whiteSpace: 'nowrap',
        overflow: 'hidden',
      }}
    >
      <span>{text}</span>
      {icon === 'sound' && <SoundGlyph size={Math.round(fontSize * 1.05)} color={textColor} />}
    </div>
  );
}
