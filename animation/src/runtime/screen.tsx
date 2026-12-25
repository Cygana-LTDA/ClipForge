/**
 * The screen an element is drawn on. <Composition> gives it, so the renderer, the Studio and the reference frames all
 * agree (docs/index.html#animacao-runtime). An element that takes both sizes asks here and never writes 1080 or 1920.
 */

import { createContext, useContext, type ReactNode } from 'react';
import { frameFormat, frameFormatForSize, type FrameArea, type FrameFormat, type FrameFormatName } from '../frame-formats.ts';
import { LINT_RULERS, type Margins } from '../lint/math.ts';

export interface Screen {
  format: FrameFormatName;
  /** For the arrangement: `horizontal ? <side by side> : <one above the other>`. */
  horizontal: boolean;
  width: number;
  height: number;
  /** Where critical text fits without a warning of the lint. */
  textArea: FrameArea;
  /** Where a caption fits. In the vertical, the widest place the lint takes: each caption keeps its own band there. */
  captionArea: FrameArea;
}

/** The vertical has no area common to every module (docs/index.html#formato-video): there, the two are the ruler of the lint. */
export function screenOf({ name, width, height, textArea, captionArea }: FrameFormat): Screen {
  const inside = ({ left, top, right, bottom }: Margins): FrameArea => ({ left, top, right: width - right, bottom: height - bottom });
  const { conservative, caption } = LINT_RULERS[name];
  return { format: name, horizontal: name === 'horizontal', width, height, textArea: textArea ?? inside(conservative), captionArea: captionArea ?? inside(caption) };
}

const VERTICAL = screenOf(frameFormat());
const ScreenContext = createContext<Screen>(VERTICAL);

export function ScreenProvider({ width, height, children }: { width: number; height: number; children?: ReactNode }) {
  const format = frameFormatForSize(width, height);
  if (!format) throw new Error(`runtime.composition_unsupported: ${width} × ${height} não é um formato de vídeo`);
  return <ScreenContext.Provider value={format.name === 'vertical' ? VERTICAL : screenOf(format)}>{children}</ScreenContext.Provider>;
}

/** The vertical when there is no <Composition> around, which is how a test draws one element alone. */
export function useScreen(): Screen {
  return useContext(ScreenContext);
}
