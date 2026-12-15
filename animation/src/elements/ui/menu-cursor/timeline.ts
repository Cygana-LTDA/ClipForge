/** Pure layout and timeline of ui.menu-cursor (no React): menu rows and the cursor path, hover and click as functions of the frame. */

import { Easing } from '../../../time/easing.ts';
import { interpolate } from '../../../time/interpolate.ts';
import { ramp } from '../../diagram/draw.ts';
import type { Pt } from '../../diagram/path.ts';

export interface MenuArea {
  x: number;
  y: number;
  width: number;
  fontSize: number;
  itemCount: number;
}

export const MENU_PADDING = 12;
/** Frames the menu takes to come in, and the click ripple takes to spread. */
export const MENU_ENTER_FRAMES = 8;

export const rowHeight = (fontSize: number): number => Math.round(fontSize * 1.9);

export function menuHeight(area: Pick<MenuArea, 'fontSize' | 'itemCount'>): number {
  return area.itemCount * rowHeight(area.fontSize) + 2 * MENU_PADDING;
}

/** Top of row `k`. */
export function rowTop(area: MenuArea, k: number): number {
  return area.y + MENU_PADDING + k * rowHeight(area.fontSize);
}

export interface MenuTiming {
  moveStart: number;
  moveFrames: number;
  clickFrames: number;
}

/** Where the cursor starts (above and right of the menu, outside it) and where it ends (on the selected row). */
export function cursorEnds(area: MenuArea, selected: number): { from: Pt; to: Pt } {
  return {
    from: { x: area.x + area.width + 150, y: area.y - 120 },
    to: { x: area.x + area.width * 0.58, y: rowTop(area, selected) + rowHeight(area.fontSize) / 2 },
  };
}

/** Frame of the click: right after the cursor arrives. */
export function clickAt(timing: MenuTiming): number {
  return timing.moveStart + timing.moveFrames + 2;
}

/** Cursor tip at a frame: waits at the start, then follows a gentle arc with an ease-in-out, then rests on the row. */
export function cursorAt(frame: number, area: MenuArea, selected: number, timing: MenuTiming): Pt {
  const { from, to } = cursorEnds(area, selected);
  const t = interpolate(frame, [timing.moveStart, timing.moveStart + Math.max(1, timing.moveFrames)], [0, 1], { easing: Easing.inOut(Easing.cubic) });
  const control = { x: (from.x + to.x) / 2 + 50, y: to.y - 90 };
  const u = 1 - t;
  return { x: u * u * from.x + 2 * u * t * control.x + t * t * to.x, y: u * u * from.y + 2 * u * t * control.y + t * t * to.y };
}

/** Row under the cursor (inside the menu horizontally and vertically), or -1. */
export function hoverRow(cursor: Pt, area: MenuArea): number {
  if (cursor.x < area.x || cursor.x > area.x + area.width) return -1;
  const offset = cursor.y - (area.y + MENU_PADDING);
  const row = Math.floor(offset / rowHeight(area.fontSize));
  return offset >= 0 && row >= 0 && row < area.itemCount ? row : -1;
}

/** Click state: ring radius (px), ring opacity and cursor press scale (1 = not pressed). */
export function clickState(frame: number, timing: MenuTiming): { ring: number; ringOpacity: number; press: number; clicked: boolean } {
  const at = clickAt(timing);
  const q = frame - at;
  return {
    ring: interpolate(q, [0, Math.max(1, timing.clickFrames)], [12, 52], { easing: Easing.out(Easing.cubic) }),
    ringOpacity: q < 0 ? 0 : interpolate(q, [0, Math.max(1, timing.clickFrames)], [0.9, 0]),
    press: interpolate(q, [0, 3, 8], [1, 0.82, 1]),
    clicked: frame >= at,
  };
}

export function menuReveal(frame: number): { opacity: number; dy: number } {
  return { opacity: ramp(frame, 0, MENU_ENTER_FRAMES), dy: interpolate(frame, [0, MENU_ENTER_FRAMES], [14, 0], { easing: Easing.out(Easing.cubic) }) };
}

/** Natural length of the whole animation, frames. */
export function menuDuration(timing: MenuTiming): number {
  return clickAt(timing) + Math.max(1, timing.clickFrames) + 14;
}

/** The arrow cursor as a polygon with its tip at `tip`, scaled by `scale` about the tip (no SVG transform). */
export function cursorPolygon(tip: Pt, size: number, scale: number): Pt[] {
  const unit: [number, number][] = [
    [0, 0],
    [0, 30],
    [8, 23],
    [14, 36],
    [20, 33],
    [14, 21],
    [24, 21],
    [0, 0],
  ];
  const k = (size / 36) * scale;
  return unit.map(([x, y]) => ({ x: tip.x + x * k, y: tip.y + y * k }));
}
