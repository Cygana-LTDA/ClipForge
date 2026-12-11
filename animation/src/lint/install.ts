/**
 * `window.__clipforgeLint`: the lint hooks of the runtime bundle
 * (docs/index.html#animacao-runtime). The renderer's `lint` profile calls them
 * after each `seek(frame)` resolved; the video profiles never do.
 *
 *   measure()            texts and strokes of the frame drawn now (JSON)
 *   setTextHidden(bool)  hide/restore every glyph for the background capture
 *
 * Both are synchronous and wait on nothing: under beginFrame control no frame
 * runs unless the renderer asks for one.
 */

import type { ResolvedComposition } from '../composition/types.ts';
import { measurePage, setTextHidden, type PageMeasurement } from './measure.ts';

export const LINT_HOOKS_VERSION = 1;

export interface ClipforgeLintHooks {
  version: typeof LINT_HOOKS_VERSION;
  measure(): PageMeasurement;
  setTextHidden(hidden: boolean): void;
}

declare global {
  interface Window {
    __clipforgeLint?: ClipforgeLintHooks;
  }
}

export function installLintHooks(win: Window, composition: ResolvedComposition | null): ClipforgeLintHooks {
  const hooks: ClipforgeLintHooks = {
    version: LINT_HOOKS_VERSION,
    measure: () => (composition ? measurePage(win.document, composition) : { texts: [], strokes: [] }),
    setTextHidden: (hidden) => setTextHidden(win.document, hidden),
  };
  win.__clipforgeLint = hooks;
  return hooks;
}
