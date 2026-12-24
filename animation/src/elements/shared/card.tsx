/** Card surface of the brand (shape from `look.card`, colors from the surface) and a box that crops hosted layers without moving them. */
import type { CSSProperties, ReactNode } from 'react';
import { useBrand, useSurface } from '../../runtime/environment.tsx';
import { useScreen } from '../../runtime/screen.tsx';
import type { Rect } from './rect.ts';

/** Opacity 0..1 as the last two digits of #RRGGBBAA. */
export function alphaHex(alpha: number): string {
  return Math.round(Math.max(0, Math.min(1, alpha)) * 255)
    .toString(16)
    .padStart(2, '0')
    .toUpperCase();
}

export function useCardStyle(): { background: string; borderRadius: number; border: string } {
  const { radius, borderWidth } = useBrand().look.card;
  const { card } = useSurface();
  return { background: card.fill, borderRadius: radius, border: `${borderWidth}px solid ${card.borderColor}${alphaHex(card.borderAlpha)}` };
}

/** The three dots of the bar of a window. */
export function WindowDots({ size, style, children }: { size: number; style?: CSSProperties; children?: ReactNode }) {
  const { track } = useSurface();
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: Math.round(size * 0.78), boxSizing: 'border-box', ...style }}>
      {[0, 1, 2].map((i) => (
        <div key={i} style={{ width: size, height: size, borderRadius: size, background: track, flex: 'none' }} />
      ))}
      {children}
    </div>
  );
}

/**
 * Shows only `rect` of its children, which keep the coordinates of the frame. The crop is `overflow`
 * and not `clip-path` because the layout lint reads it: a text cut by the box is reported.
 */
export function Crop({ rect, style, children }: { rect: Rect; style?: CSSProperties; children?: ReactNode }) {
  const { width, height } = useScreen();
  return (
    <div style={{ position: 'absolute', left: rect.x, top: rect.y, width: rect.width, height: rect.height, overflow: 'hidden', ...style }}>
      <div style={{ position: 'absolute', left: -rect.x, top: -rect.y, width, height }}>{children}</div>
    </div>
  );
}
