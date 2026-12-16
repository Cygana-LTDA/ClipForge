import type { CSSProperties } from 'react';
import { CharacterShapes, ShadowGradient } from '../../../elements/character/CharacterSvg.tsx';
import type { Shape } from '../../../elements/character/rig/body.ts';
import { FullFrameGuard } from '../../../elements/diagram/StrokeLayer.tsx';
import { useEnvironment, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { useNarrationWords } from '../../../runtime/words.tsx';
import { TemplateCaptionView } from '../../shared/Backdrop.tsx';
import { counterFrame, type SceneShape, type TextItem } from './logic.ts';
import type { CounterProps } from './manifest.ts';

const HEX = /^#[0-9a-fA-F]{6}$/;
const n = (value: number) => Number(value.toFixed(2));

/**
 * Paints one layer of shapes. Glows use the warm radial gradient; everything
 * else goes through the rig painter. The guard rect keyed by the absolute frame
 * closes every full-frame SVG so the whole frame re-rasters on each seek
 * (references/new-template.md, "Armadilhas"): both seek orders give the same
 * pixels.
 */
function Layer({ shapes, ids, absoluteFrame, blur }: { shapes: readonly SceneShape[]; ids: { shadow: string; glow: string; blur: string }; absoluteFrame: number; blur?: number }) {
  const rig = (list: readonly SceneShape[]) =>
    list.map((shape, i) =>
      shape.kind === 'glow' ? (
        <ellipse key={`g${i}`} cx={n(shape.cx)} cy={n(shape.cy)} rx={n(shape.rx)} ry={n(shape.ry)} fill={`url(#${ids.glow})`} opacity={n(shape.opacity)} />
      ) : (
        <CharacterShapes key={`s${i}`} shapes={[shape as Shape]} gradientId={ids.shadow} />
      ),
    );
  return (
    <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0, overflow: 'visible' }}>
      {blur !== undefined && blur > 0 ? (
        <>
          <defs>
            <filter id={ids.blur} x="-5%" y="-5%" width="110%" height="110%">
              <feGaussianBlur stdDeviation={blur} />
            </filter>
          </defs>
          <g filter={`url(#${ids.blur})`}>{rig(shapes)}</g>
        </>
      ) : (
        rig(shapes)
      )}
      <rect key={absoluteFrame} x={0} y={0} width={1080} height={1920} fill="#000" fillOpacity={0} />
    </svg>
  );
}

function Label({ item, family }: { item: TextItem; family: string }) {
  const shift = item.align === 'center' ? '-50%' : item.align === 'right' ? '-100%' : '0%';
  const style: CSSProperties = {
    position: 'absolute',
    left: n(item.x),
    top: n(item.y),
    transform: `translate(${shift}, -50%) scale(${n(item.scale)})`,
    transformOrigin: item.align === 'center' ? '50% 100%' : item.align === 'right' ? '100% 50%' : '0% 50%',
    color: item.color,
    fontFamily: family,
    fontSize: item.size,
    fontWeight: item.weight,
    letterSpacing: item.spacing === 0 ? undefined : `${item.spacing}em`,
    lineHeight: 1.1,
    whiteSpace: 'pre',
    ...(item.box
      ? { background: item.box.fill, border: item.box.border ? `3px solid ${item.box.border}` : undefined, borderRadius: item.box.radius, padding: `${item.box.padY}px ${item.box.padX}px` }
      : {}),
  };
  return (
    <div {...textMark(item.mark)} style={style}>
      {item.text}
    </div>
  );
}

/**
 * cast.counter v1: the 3D shop and its cast (logic.ts) painted in three SVG
 * layers — the wall (with the depth-of-field blur), the floor/counter/people
 * in painter's order, and the bubble tails/HUD — then the HTML texts (each with
 * its textMark) and the caption.
 */
export function Counter({ props }: { props: CounterProps }) {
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
  const prefix = `cc${sceneStart}`;
  const model = counterFrame({ props, frame, duration: durationInFrames, absoluteFrame, words, color, prefix });
  const ids = { shadow: `${prefix}-ao`, glow: `${prefix}-glow`, blur: `${prefix}-dof` };
  const dark = color('bg');
  return (
    <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', background: color(props.background) }}>
      <svg width={0} height={0} aria-hidden="true" style={{ position: 'absolute' }}>
        <defs>
          <ShadowGradient id={ids.shadow} color={dark} />
          {/* Lens vignette: corners and the floor's bottom sink into the kit's black (opaque color, no blend modes). */}
          <radialGradient id={`${prefix}-vig`} cx="50%" cy="42%" r="75%">
            <stop offset="55%" stopColor={dark} stopOpacity={0} />
            <stop offset="100%" stopColor={dark} stopOpacity={0.85} />
          </radialGradient>
          <radialGradient id={ids.glow} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={color('accent')} stopOpacity={0.55} />
            <stop offset="45%" stopColor={color('accentDeep')} stopOpacity={0.22} />
            <stop offset="100%" stopColor={color('accentDeep')} stopOpacity={0} />
          </radialGradient>
        </defs>
      </svg>
      <Layer shapes={model.far} ids={ids} absoluteFrame={absoluteFrame} blur={model.farBlur} />
      <Layer shapes={model.main} ids={ids} absoluteFrame={absoluteFrame} />
      <Layer shapes={model.near} ids={{ ...ids, blur: `${prefix}-dof-near` }} absoluteFrame={absoluteFrame} blur={model.nearBlur} />
      <svg width={1080} height={1920} viewBox="0 0 1080 1920" aria-hidden="true" style={{ position: 'absolute', left: 0, top: 0 }}>
        <rect x={0} y={0} width={1080} height={1920} fill={`url(#${prefix}-vig)`} />
        <rect key={absoluteFrame} x={0} y={0} width={1080} height={1920} fill="#000" fillOpacity={0} />
      </svg>
      <Layer shapes={model.top} ids={ids} absoluteFrame={absoluteFrame} />
      {model.texts.map((item, i) => (
        <Label key={`t${i}`} item={item} family={fonts[item.font]} />
      ))}
      <TemplateCaptionView caption={props.caption} />
      <FullFrameGuard />
    </div>
  );
}
