/** Card surface of the brand (`look.card`) and a box that crops hosted layers without moving them. */
import type { CSSProperties, ReactNode } from 'react';
import { useBrand, useColor } from '../../runtime/environment.tsx';
import type { Rect } from './rect.ts';

/** Opacity 0..1 as the last two digits of #RRGGBBAA. */
export function alphaHex(alpha: number): string {
  return Math.round(Math.max(0, Math.min(1, alpha)) * 255)
    .toString(16)
    .padStart(2, '0')
    .toUpperCase();
}

export function useCardStyle(): { background: string; borderRadius: number; border: string } {
  const { card } = useBrand().look;
  const surface = useColor(card.surface);
  const borderColor = useColor(card.borderColor);
  return { background: surface, borderRadius: card.radius, border: `${card.borderWidth}px solid ${borderColor}${alphaHex(card.borderAlpha)}` };
}

/**
 * Shows only `rect` of its children, which keep the coordinates of the frame. The crop is `overflow`
 * and not `clip-path` because the layout lint reads it: a text cut by the box is reported.
 */
export function Crop({ rect, style, children }: { rect: Rect; style?: CSSProperties; children?: ReactNode }) {
  return (
    <div style={{ position: 'absolute', left: rect.x, top: rect.y, width: rect.width, height: rect.height, overflow: 'hidden', ...style }}>
      <div style={{ position: 'absolute', left: -rect.x, top: -rect.y, width: 1080, height: 1920 }}>{children}</div>
    </div>
  );
}
