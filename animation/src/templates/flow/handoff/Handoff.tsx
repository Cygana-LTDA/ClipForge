import type { CSSProperties } from 'react';
import { FullFrameGuard, StrokeLayer, type SvgPath } from '../../../elements/diagram/StrokeLayer.tsx';
import { toPathData } from '../../../elements/diagram/path.ts';
import { useAssetUrl, useEnvironment, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { TemplateCaptionView } from '../../shared/Backdrop.tsx';
import { handoffModel, wordClock, type ImageItem, type StrokeItem, type TextItem } from './logic.ts';
import type { HandoffProps } from './manifest.ts';

const HEX = /^#[0-9a-fA-F]{6}$/;

const n = (value: number) => Number(value.toFixed(3));

function strokesOf(items: readonly StrokeItem[]): SvgPath[] {
  return items.map((item) => ({ d: toPathData(item.strokes.map((s) => s.map((p) => ({ x: n(p.x), y: n(p.y) })))), color: item.color, width: item.width, opacity: n(item.opacity), fill: item.fill }));
}

function Label({ item, family }: { item: TextItem; family: string }) {
  const shift = item.align === 'center' ? '-50%' : item.align === 'right' ? '-100%' : '0%';
  const style: CSSProperties = {
    position: 'absolute',
    left: n(item.x),
    top: n(item.y),
    transform: `translate(${shift}, -50%) rotate(${n(item.rotate)}deg) scale(${n(item.scale)})`,
    transformOrigin: item.align === 'center' ? '50% 50%' : item.align === 'right' ? '100% 50%' : '0% 50%',
    color: item.color,
    fontFamily: family,
    fontSize: n(item.size),
    fontWeight: item.weight,
    letterSpacing: item.spacing === 0 ? undefined : `${item.spacing}em`,
    lineHeight: 1.1,
    whiteSpace: 'pre',
    ...(item.chip
      ? { background: item.chip.fill, border: `3px solid ${item.chip.border}`, borderRadius: n(item.chip.radius), padding: `${n(item.chip.padY)}px ${n(item.chip.padX)}px` }
      : {}),
  };
  return (
    <div {...textMark(item.mark)} style={style}>
      {item.text}
      {item.strike && (
        <span
          aria-hidden="true"
          style={{ position: 'absolute', left: item.chip ? n(item.chip.padX) : 0, top: '50%', height: 4, width: `calc((100% - ${item.chip ? n(item.chip.padX * 2) : 0}px) * ${n(item.strike.progress)})`, background: item.strike.color }}
        />
      )}
    </div>
  );
}

function Picture({ item }: { item: ImageItem }) {
  const url = useAssetUrl(item.asset);
  return <img alt="" src={url} style={{ position: 'absolute', left: n(item.x), top: n(item.y), width: n(item.w), height: n(item.h), objectFit: 'contain' }} />;
}

function Backdrop({ asset, color }: { asset?: string; color: string }) {
  return (
    <div style={{ position: 'absolute', inset: 0, background: color }}>
      {asset && <BackdropImage asset={asset} />}
    </div>
  );
}

function BackdropImage({ asset }: { asset: string }) {
  const url = useAssetUrl(asset);
  return <img alt="" src={url} style={{ position: 'absolute', inset: 0, width: 1080, height: 1920, objectFit: 'cover' }} />;
}

/**
 * flow.handoff v1: paints the display list of logic.ts (`handoffModel`) in
 * fixed layers. Every text carries its `textMark` from the model; the strokes
 * go through StrokeLayer (full-frame SVG with the frame guard), and an extra
 * FullFrameGuard makes frames that only change HTML re-raster the whole frame
 * (references/new-template.md, "Armadilhas").
 */
export function Handoff({ props, captionVersion = 1, iconVersion = 1 }: { props: HandoffProps; captionVersion?: number; iconVersion?: number }) {
  const { frame, durationInFrames, absoluteFrame } = useFrameInfo();
  const { colors } = useEnvironment();
  const words = useNarrationWords();
  const fonts = { display: useFontFamily('display'), body: useFontFamily('body'), mono: useFontFamily('mono') };
  const color = (token: string) => {
    if (HEX.test(token)) return token.toUpperCase();
    const value = colors[token];
    if (value === undefined) throw new Error(`runtime.render_failed: token de cor "${token}" fora da marca`);
    return value.toUpperCase();
  };
  const sceneStart = absoluteFrame - frame;
  const list = handoffModel({ props, frame, duration: durationInFrames, absoluteFrame, wordAt: wordClock(words, sceneStart, durationInFrames), color, iconVersion });
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden' }}>
      <Backdrop asset={props.backdrop} color={color(props.background)} />
      <StrokeLayer paths={strokesOf(list.back)} />
      {list.boxes.map((box, i) => (
        <div
          key={`b${i}`}
          style={{ position: 'absolute', left: n(box.x), top: n(box.y), width: n(box.w), height: n(box.h), boxSizing: 'border-box', borderRadius: n(box.radius), background: box.fill, border: `${box.borderWidth}px solid ${box.border}` }}
        />
      ))}
      <StrokeLayer paths={strokesOf(list.front)} />
      {list.images.map((item, i) => (
        <Picture key={`i${i}`} item={item} />
      ))}
      {list.texts.map((item, i) => (
        <Label key={`t${i}`} item={item} family={fonts[item.font]} />
      ))}
      <StrokeLayer paths={strokesOf(list.top)} />
      <TemplateCaptionView caption={props.caption} version={captionVersion} />
      <FullFrameGuard />
    </div>
  );
}

/** flow.handoff v2: the caption follows text.caption v5. */
export function HandoffV2({ props }: { props: HandoffProps }) {
  return <Handoff props={props} captionVersion={5} />;
}

/** flow.handoff v3: v2 with the base of the laptop closed. */
export function HandoffV3({ props }: { props: HandoffProps }) {
  return <Handoff props={props} captionVersion={5} iconVersion={2} />;
}

/** flow.handoff v4: the caption follows text.caption v7. */
export function HandoffV4({ props }: { props: HandoffProps }) {
  return <Handoff props={props} iconVersion={2} captionVersion={7} />;
}
