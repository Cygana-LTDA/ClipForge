/**
 * Presentational pieces of the media elements, shared with the templates:
 * the clipped box with its dim layer, a picture drawn with `object-fit`, the
 * pre-extracted video frame and the B-roll that picks between them.
 *
 * Determinism notes (docs/index.html#animacao-pacote):
 * - nothing here keeps state; the picture, the zoom and the video frame are
 *   functions of the frame the host passes in;
 * - a video frame is a plain <img> whose element is RECREATED for every frame
 *   index (`key`): the runtime decodes each <img> once and a src swapped on
 *   the same element would reach the capture undecoded (src/runtime/browser.tsx);
 * - never an HTML <video>: it is not seekable deterministically (§3).
 */

import type { CSSProperties, ReactNode } from 'react';
import { useAsset } from '../../runtime/environment.tsx';
import { objectMark } from '../../runtime/object-marks.ts';
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { kenBurnsState, kenBurnsTransform, pickVideoFrame, videoFrameUrl, type KenBurnsParams } from './motion.ts';
import type { BrollFieldProps, MediaFit, MediaRectProps } from './shared.ts';

export const FULL_RECT: MediaRectProps = { x: 0, y: 0, width: 1080, height: 1920 };

/** A picture that fills the frame is the ground, not an object. */
const fillsFrame = ({ x, y, width, height }: MediaRectProps) => x <= 0 && y <= 0 && x + width >= FULL_RECT.width && y + height >= FULL_RECT.height;

/** A rectangle that clips its picture, with an optional black dim layer on top (0–90 percent). `name`: what it is, for the lint. */
export function MediaBox({ rect, background, dim, opacity = 1, name, children }: { name?: string; rect: MediaRectProps; background?: string; dim: number; opacity?: number; children: ReactNode }) {
  const style: CSSProperties = {
    position: 'absolute',
    left: rect.x,
    top: rect.y,
    width: rect.width,
    height: rect.height,
    overflow: 'hidden',
    background,
    opacity,
  };
  return (
    <div {...(name !== undefined && !fillsFrame(rect) ? objectMark({ name }) : {})} style={style}>
      {children}
      {dim > 0 && <div style={{ position: 'absolute', inset: 0, background: '#000000', opacity: dim / 100 }} />}
    </div>
  );
}

/** One picture filling its box. `transform` carries the Ken Burns state. */
export function Picture({ url, fit, focusX, focusY, transform }: { url: string; fit: MediaFit; focusX: number; focusY: number; transform?: string }) {
  return (
    <img
      src={url}
      alt=""
      draggable={false}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        display: 'block',
        objectFit: fit,
        objectPosition: `${focusX}% ${focusY}%`,
        transformOrigin: '50% 50%',
        transform,
      }}
    />
  );
}

/** An image asset with a Ken Burns zoom/pan over the duration of the current layer or scene. */
export function KenBurnsPicture({ url, rect, fit, focusX, focusY, params }: { url: string; rect: MediaRectProps; fit: MediaFit; focusX: number; focusY: number; params: KenBurnsParams }) {
  const { frame, durationInFrames } = useFrameInfo();
  const state = kenBurnsState(frame, durationInFrames, params, rect.width, rect.height);
  return <Picture url={url} fit={fit} focusX={focusX} focusY={focusY} transform={kenBurnsTransform(state)} />;
}

/**
 * The extracted frame of a video asset for the current frame. The host must
 * have extracted the frames (renderer: animation/render/lib/video-frames.mjs);
 * without them there is nothing deterministic to draw, so this throws instead
 * of silently showing an empty box.
 */
export function VideoPicture({ assetId, startSeconds, loop, fit, focusX, focusY }: { assetId: string; startSeconds: number; loop: boolean; fit: MediaFit; focusX: number; focusY: number }) {
  const { frame, fps } = useFrameInfo();
  const asset = useAsset(assetId);
  if (asset.kind !== 'video' || !asset.frames) {
    throw new Error(`runtime.render_failed: o vídeo ${assetId} não tem quadros extraídos (o renderer extrai com o FFmpeg antes do primeiro quadro)`);
  }
  const pick = pickVideoFrame(frame, startSeconds, asset.frames, fps, loop);
  // `key`: a new <img> element for every frame index (see the file header).
  return <Picture key={pick.index} url={videoFrameUrl(asset.frames, pick.index)} fit={fit} focusX={focusX} focusY={focusY} />;
}

const KEN_BURNS_OFF = { zoomFrom: 1, zoomTo: 1, fromX: 50, fromY: 50, toX: 50, toY: 50, easing: 'linear' } as const;

/** What the templates draw behind everything: a Ken Burns image, a still image or a video, dimmed. */
export function Broll({ broll, rect = FULL_RECT, background }: { broll: BrollFieldProps; rect?: MediaRectProps; background: string }) {
  const asset = useAsset(broll.asset);
  return (
    <MediaBox rect={rect} background={background} dim={broll.dim}>
      {asset.kind === 'video' ? (
        <VideoPicture assetId={broll.asset} startSeconds={broll.startSeconds} loop={broll.loop} fit="cover" focusX={broll.focusX} focusY={broll.focusY} />
      ) : (
        <KenBurnsPicture
          url={asset.url}
          rect={rect}
          fit="cover"
          focusX={broll.focusX}
          focusY={broll.focusY}
          params={broll.motion === 'static' ? KEN_BURNS_OFF : broll}
        />
      )}
    </MediaBox>
  );
}
