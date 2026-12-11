/**
 * Selection outline drawn around its positioned parent (no measurement: the
 * outline is `inset: -pad` of the parent box, handles sit on its corners by
 * CSS). Used by `text.selection-box` (parent = the area) and by the
 * progressive caption (parent = the keyword span), so both look the same.
 */

import type { CSSProperties } from 'react';
import { SELECTION_HANDLE, SELECTION_STROKE } from './geometry.ts';

export interface SelectionOutlineProps {
  color: string;
  pad: number;
  scale: number;
  opacity: number;
  handles: boolean;
  /** Fill of the handles (the background, so they read as hollow squares). */
  handleFill: string;
}

const CORNERS: CSSProperties[] = [
  { left: -SELECTION_HANDLE / 2, top: -SELECTION_HANDLE / 2 },
  { right: -SELECTION_HANDLE / 2, top: -SELECTION_HANDLE / 2 },
  { right: -SELECTION_HANDLE / 2, bottom: -SELECTION_HANDLE / 2 },
  { left: -SELECTION_HANDLE / 2, bottom: -SELECTION_HANDLE / 2 },
];

export function SelectionOutline({ color, pad, scale, opacity, handles, handleFill }: SelectionOutlineProps) {
  return (
    <span
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: -pad,
        border: `${SELECTION_STROKE}px solid ${color}`,
        boxSizing: 'border-box',
        opacity,
        transform: `scale(${scale.toFixed(5)})`,
        pointerEvents: 'none',
      }}
    >
      {handles &&
        CORNERS.map((corner, i) => (
          <span
            key={i}
            style={{
              position: 'absolute',
              ...corner,
              // The handle is centered on the outline's outer corner; borders are part of the box.
              margin: -SELECTION_STROKE / 2,
              width: SELECTION_HANDLE,
              height: SELECTION_HANDLE,
              boxSizing: 'border-box',
              border: `${SELECTION_STROKE}px solid ${color}`,
              background: handleFill,
            }}
          />
        ))}
    </span>
  );
}
