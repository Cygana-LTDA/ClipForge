/** Pure layout and timeline of ui.terminal (no React): which characters of which lines are typed at a frame. */

import { ramp } from '../../diagram/draw.ts';

export const LINE_KINDS = ['command', 'output', 'error'] as const;
export type LineKind = (typeof LINE_KINDS)[number];

export interface TerminalLineInput {
  text: string;
  kind: LineKind;
}

export interface TerminalTiming {
  enterFrames: number;
  /** Frames per typed character of a command. */
  charFrames: number;
  /** Pause, frames, before a new command starts typing. */
  lineGap: number;
}

/** Output and error lines show up right after the previous line, with this short beat between them. */
export const OUTPUT_GAP = 4;

export const BAR_HEIGHT = 64;
export const BODY_PADDING = 28;

export const lineHeight = (fontSize: number): number => Math.round(fontSize * 1.55);

/** Window height: title bar plus padding plus one row per line. Fixed from the first frame, so the window never resizes. */
export function terminalHeight(lineCount: number, fontSize: number): number {
  return BAR_HEIGHT + 2 * BODY_PADDING + lineCount * lineHeight(fontSize);
}

export interface LineWindow {
  /** Frame at which the line appears (its prompt, for a command). */
  start: number;
  /** Frame at which its last character is typed. */
  end: number;
  /** Characters of the text (code points). */
  length: number;
}

/** When each line starts and ends typing. Commands type char by char; output and error lines appear whole. */
export function lineWindows(lines: readonly TerminalLineInput[], timing: TerminalTiming): LineWindow[] {
  const out: LineWindow[] = [];
  let cursor = timing.enterFrames;
  lines.forEach((line, k) => {
    const length = [...line.text].length;
    const start = k === 0 ? cursor : cursor + (line.kind === 'command' ? timing.lineGap : OUTPUT_GAP);
    const end = start + (line.kind === 'command' ? length * timing.charFrames : 0);
    out.push({ start, end, length });
    cursor = end;
  });
  return out;
}

/** Characters of line `k` shown at `frame`: 0 before it starts, all of them once it ends (output lines: all at their start). */
export function typedChars(frame: number, line: TerminalLineInput, window: LineWindow, charFrames: number): number {
  if (frame < window.start) return 0;
  if (line.kind !== 'command') return window.length;
  return Math.min(window.length, Math.floor((frame - window.start) / Math.max(1, charFrames)));
}

/** Whether the line is on screen (a command shows its prompt before its first character). */
export function lineVisible(frame: number, window: LineWindow): boolean {
  return frame >= window.start;
}

/** Index of the last line that started at `frame` (where the cursor sits); -1 before the first. */
export function activeLine(frame: number, windows: readonly LineWindow[]): number {
  let active = -1;
  windows.forEach((w, k) => {
    if (frame >= w.start) active = k;
  });
  return active;
}

/** Cursor blinks while idle and stays solid while a command is being typed. */
export function cursorVisible(frame: number, windows: readonly LineWindow[], lines: readonly TerminalLineInput[]): boolean {
  const k = activeLine(frame, windows);
  if (k < 0) return false;
  const typing = lines[k].kind === 'command' && frame < windows[k].end;
  return typing || Math.floor(Math.max(0, frame) / 15) % 2 === 0;
}

export function windowOpacity(frame: number, enterFrames: number): number {
  return enterFrames <= 0 ? 1 : ramp(frame, 0, enterFrames);
}

/** Natural length of the whole animation, frames. */
export function terminalDuration(lines: readonly TerminalLineInput[], timing: TerminalTiming): number {
  const windows = lineWindows(lines, timing);
  return Math.max(1, (windows[windows.length - 1]?.end ?? 0) + 10);
}
