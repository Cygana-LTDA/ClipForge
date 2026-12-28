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
import { FullFrameGuard } from '../diagram/StrokeLayer.tsx';
import { useAsset } from '../../runtime/environment.tsx';
import { objectMark } from '../../runtime/object-marks.ts';
import { useFrameInfo } from '../../runtime/frame-context.tsx';
import { useScreen } from '../../runtime/screen.tsx';
import { kenBurnsState, kenBurnsTransform, pickVideoFrame, travelState, travelTransform, videoFrameUrl, wholeZoom, type KenBurnsParams } from './motion.ts';
import type { BrollFieldProps, KenBurnsFit, MediaRectProps, PictureFit } from './shared.ts';

/** The whole vertical frame, for the templates that only exist there. */
export const FULL_RECT: MediaRectProps = { x: 0, y: 0, width: 1080, height: 1920 };

/** A picture that fills the frame is the ground, not an object. */
const fillsFrame = ({ x, y, width, height }: MediaRectProps, screen: { width: number; height: number }) => x <= 0 && y <= 0 && x + width >= screen.width && y + height >= screen.height;

/** A rectangle that clips its picture, with an optional black dim layer on top (0–90 percent). `name`: what it is, for the lint. */
export function MediaBox({ rect, background, dim, opacity = 1, name, children }: { name?: string; rect: MediaRectProps; background?: string; dim: number; opacity?: number; children: ReactNode }) {
  const screen = useScreen();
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
    <div {...(name !== undefined && !fillsFrame(rect, screen) ? objectMark({ name }) : {})} style={style}>
      {children}
      {dim > 0 && <div style={{ position: 'absolute', inset: 0, background: '#000000', opacity: dim / 100 }} />}
    </div>
  );
}

/** The blur of the picture behind itself, px, and how far that picture goes past the box: the blur fades its edges. */
const BEHIND = { blur: 64, bleed: 160, dim: 0.45 } as const;

/** What `fit: whole` puts around the picture: itself, enlarged to fill the box, out of focus and darker. */
function PictureBehind({ url }: { url: string }) {
  const { blur, bleed, dim } = BEHIND;
  return (
    <>
      <div style={{ position: 'absolute', inset: -bleed, filter: `blur(${blur}px)` }}>
        <Picture url={url} fit="cover" focusX={50} focusY={50} />
      </div>
      <div style={{ position: 'absolute', inset: 0, background: '#000000', opacity: dim }} />
    </>
  );
}

/**
 * One picture filling its box. `transform` carries the Ken Burns state; `zoom`, only with `whole`, the one of
 * wholeZoom(), from the point where the picture sits.
 */
export function Picture({ url, fit, focusX, focusY, transform, zoom = 1 }: { url: string; fit: PictureFit; focusX: number; focusY: number; transform?: string; zoom?: number }) {
  if (fit === 'whole') {
    return (
      <>
        <PictureBehind url={url} />
        <div style={{ position: 'absolute', inset: 0, ...(zoom !== 1 && { transform: `scale(${zoom.toFixed(5)})`, transformOrigin: `${focusX}% ${focusY}%` }) }}>
          <Picture url={url} fit="contain" focusX={focusX} focusY={focusY} />
        </div>
        {/* The still picture behind is repainted in part when the one in front moves; the guard repaints all of it (StrokeLayer.tsx). */}
        <FullFrameGuard />
      </>
    );
  }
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
export function KenBurnsPicture({ url, rect, fit, focusX, focusY, params }: { url: string; rect: MediaRectProps; fit: KenBurnsFit; focusX: number; focusY: number; params: KenBurnsParams }) {
  const { frame, durationInFrames } = useFrameInfo();
  if (fit === 'whole') return <Picture url={url} fit="whole" focusX={focusX} focusY={focusY} zoom={wholeZoom(frame, durationInFrames, params)} />;
  if (fit === 'travel') {
    const { x, y, scale } = travelState(frame, durationInFrames, params);
    // The zoom grows from the point where the camera is, so it never uncovers an edge.
    return (
      <div style={{ position: 'absolute', inset: 0, ...(scale !== 1 && { transform: `scale(${scale.toFixed(5)})`, transformOrigin: `${(x * 100).toFixed(3)}% ${(y * 100).toFixed(3)}%` }) }}>
        <img
          src={url}
          alt=""
          draggable={false}
          style={{ position: 'absolute', left: 0, top: 0, width: '100%', minHeight: '100%', display: 'block', objectFit: 'cover', objectPosition: `${(x * 100).toFixed(3)}% 50%`, transform: travelTransform(y, rect.height) }}
        />
      </div>
    );
  }
  const state = kenBurnsState(frame, durationInFrames, params, rect.width, rect.height);
  return <Picture url={url} fit={fit} focusX={focusX} focusY={focusY} transform={kenBurnsTransform(state)} />;
}

/**
 * A picture under a camera that goes from edge to edge at any zoom. The same place of the picture is on the same place
 * of the box in the crop (`object-position`) and in the zoom (its origin), so at 0 and at 100 an edge is on an edge.
 */
export function CameraPicture({ url, fit, params }: { url: string; fit: KenBurnsFit; params: KenBurnsParams }) {
  const { frame, durationInFrames } = useFrameInfo();
  const { x, y, scale } = travelState(frame, durationInFrames, params);
  const place = `${(x * 100).toFixed(3)}% ${(y * 100).toFixed(3)}%`;
  return (
    <img
      src={url}
      alt=""
      draggable={false}
      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', display: 'block', objectFit: fit === 'contain' ? 'contain' : 'cover', objectPosition: place, ...(scale !== 1 && { transform: `scale(${scale.toFixed(5)})`, transformOrigin: place }) }}
    />
  );
}

/**
 * The extracted frame of a video asset for the current frame. The host must
 * have extracted the frames (renderer: animation/render/lib/video-frames.mjs);
 * without them there is nothing deterministic to draw, so this throws instead
 * of silently showing an empty box.
 */
export function VideoPicture({ assetId, startSeconds, loop, fit, focusX, focusY }: { assetId: string; startSeconds: number; loop: boolean; fit: PictureFit; focusX: number; focusY: number }) {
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
export function Broll({ broll, rect: own, background }: { broll: BrollFieldProps; rect?: MediaRectProps; background: string }) {
  const asset = useAsset(broll.asset);
  const { width, height } = useScreen();
  const rect = own ?? { x: 0, y: 0, width, height };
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
