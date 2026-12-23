/**
 * `window.__clipforgeLint`: the lint hooks of the runtime bundle
 * (docs/index.html#animacao-runtime). The renderer's `lint` profile calls them
 * after each `seek(frame)` resolved; the video profiles never do.
 *
 *   measure()            texts, strokes and marked objects of the frame drawn now (JSON)
 *   tiltedNode(i, n)     text node n of texts[i] of the last measure(), when that text is tilted
 *   tiltedElement(i)     element i of the strokes of the last measure() that need their real corners
 *   setTextHidden(bool)  hide/restore every glyph for the background capture
 *
 * All are synchronous and wait on nothing: under beginFrame control no frame
 * runs unless the renderer asks for one.
 */

import type { ResolvedComposition } from '../composition/types.ts';
import { measurePage, setTextHidden, type PageMeasurement } from './measure.ts';

export const LINT_HOOKS_VERSION = 1;

export interface ClipforgeLintHooks {
  version: typeof LINT_HOOKS_VERSION;
  measure(): PageMeasurement;
  tiltedNode(index: number, node: number): Text | null;
  tiltedElement(index: number): Element | null;
  setTextHidden(hidden: boolean): void;
}

declare global {
  interface Window {
    __clipforgeLint?: ClipforgeLintHooks;
  }
}

export function installLintHooks(win: Window, composition: ResolvedComposition | null): ClipforgeLintHooks {
  let tilted = new Map<number, Text[]>();
  let elements: Element[] = [];
  const hooks: ClipforgeLintHooks = {
    version: LINT_HOOKS_VERSION,
    measure: () => {
      tilted = new Map();
      elements = [];
      return composition ? measurePage(win.document, composition, (index, nodes) => tilted.set(index, nodes), elements) : { texts: [], strokes: [], objects: [] };
    },
    tiltedNode: (index, node) => tilted.get(index)?.[node] ?? null,
    tiltedElement: (index) => elements[index] ?? null,
    setTextHidden: (hidden) => setTextHidden(win.document, hidden),
  };
  win.__clipforgeLint = hooks;
  return hooks;
}
