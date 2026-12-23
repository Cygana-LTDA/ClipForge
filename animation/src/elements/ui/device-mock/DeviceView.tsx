import type { CSSProperties, ReactNode } from 'react';
import { objectMark } from '../../../runtime/object-marks.ts';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { deviceGeometry, screenTextSize, type Rect } from './geometry.ts';
import type { DeviceKind } from './manifest.ts';

export interface DeviceViewProps {
  kind: DeviceKind;
  x: number;
  bottom: number;
  width: number;
  imageUrl?: string;
  screenColor: string;
  screenText?: string;
  frameColor: string;
  textColor: string;
  fontFamily: string;
  opacity: number;
  dy: number;
  mark?: TextMark;
  /** Extra content drawn over the screen (clipped to it). */
  children?: ReactNode;
}

function box(rect: Rect): CSSProperties {
  return { position: 'absolute', left: rect.left, top: rect.top, width: rect.width, height: rect.height, borderRadius: rect.radius };
}

/**
 * Device frame. No borders (the layout lint treats borders as strokes); the
 * bezel is the body showing around the screen. The placeholder screen is a
 * flat `screenColor`: a CSS gradient there (and a blurred box-shadow on the
 * body) rasterized differently depending on the previous frame drawn (seek
 * order) in chrome-headless-shell, breaking the double-render determinism of
 * docs/index.html#animacao-pacote.
 */
export function DeviceView({ kind, x, bottom, width, imageUrl, screenColor, screenText, frameColor, textColor, fontFamily, opacity, dy, mark, children }: DeviceViewProps) {
  const g = deviceGeometry(kind, width);
  return (
    <div {...objectMark({ name: 'aparelho' })} style={{ position: 'absolute', left: x - g.width / 2, top: bottom - g.height, width: g.width, height: g.height, opacity, transform: `translateY(${dy.toFixed(3)}px)` }}>
      {g.base && <div style={{ ...box(g.base), background: frameColor }} />}
      <div style={{ ...box(g.body), background: frameColor }} />
      <div
        style={{
          ...box(g.screen),
          overflow: 'hidden',
          background: imageUrl ? '#000000' : screenColor,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {imageUrl && <img src={imageUrl} alt="" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }} />}
        {!imageUrl && screenText !== undefined && (
          <div
            {...textMark(mark)}
            style={{
              color: textColor,
              fontFamily,
              fontSize: screenTextSize(g.screen.width),
              fontWeight: 800,
              lineHeight: 1.1,
              textAlign: 'center',
              padding: '0 8%',
              whiteSpace: 'pre-line',
            }}
          >
            {screenText}
          </div>
        )}
        {children}
      </div>
      {g.camera && <div style={{ ...box(g.camera), background: '#000000' }} />}
    </div>
  );
}
