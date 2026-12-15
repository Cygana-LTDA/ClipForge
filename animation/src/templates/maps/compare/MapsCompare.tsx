import { useMemo } from 'react';
import { FootnoteView } from '../../../elements/label/source-footnote/FootnoteView.tsx';
import { countryFeature } from '../../../elements/map/geo/atlas.ts';
import { projectedPath } from '../../../elements/map/geo/projection.ts';
import { flagSymbolId } from '../../../elements/map/flags/flags.ts';
import { FlagSymbol, FullFrameSvg, useProjection } from '../../../elements/map/MapCommon.tsx';
import { SwarmShape } from '../../../elements/map/sprite-swarm/SpriteSwarm.tsx';
import { keyframeAt, keyframeStart, staggerProgress, swarmProgress } from '../../../elements/map/timing.ts';
import { useDataSeries } from '../../../runtime/data.tsx';
import { useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useFrameInfo } from '../../../runtime/frame-context.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { multiplierText, ratioOf, sourceLine, spriteCount } from './math.ts';
import type { MapsCompareProps, MapsComparison } from './manifest.ts';
import { COMPARE_LAYOUT as L } from './layout.ts';

function HeaderFlag({ code, progress }: { code: string; progress: number }) {
  const scale = 0.6 + 0.4 * progress;
  return (
    <div style={{ width: L.flagWidth, height: L.flagHeight, borderRadius: 10, overflow: 'hidden', opacity: progress, transform: `scale(${scale})`, flex: 'none' }}>
      <svg width={L.flagWidth} height={L.flagHeight} viewBox={`0 0 ${L.flagWidth} ${L.flagHeight}`} style={{ display: 'block' }} aria-hidden="true">
        <defs>
          <FlagSymbol code={code} />
        </defs>
        <use href={`#${flagSymbolId(code)}`} x={0} y={0} width={L.flagWidth} height={L.flagHeight} />
      </svg>
    </div>
  );
}

/** One comparison, drawn at its local frame (0 = first frame of its slot). */
function Comparison({ item, index, local, length, props }: { item: MapsComparison; index: number; local: number; length: number; props: MapsCompareProps }) {
  const a = useDataSeries(item.aData);
  const b = useDataSeries(item.bData);
  const accent = useColor(props.accent);
  const regionColor = useColor(props.regionColor);
  const fg = useColor('fg');
  const muted = useColor('muted');
  const display = useFontFamily('display');
  const body = useFontFamily('body');
  const box = L.map;
  const projection = useProjection('azimuthal-equal-area', [item.a], box);
  const outline = useMemo(() => projectedPath(projection, countryFeature(item.a)), [projection, item.a]);
  const ratio = ratioOf(a, b);
  const count = spriteCount(ratio);
  const fillFrames = Math.max(20, length - L.swarmStart - L.endHold);
  const fill = swarmProgress(local, L.swarmStart, fillFrames);
  const regionIn = staggerProgress(local, 0, 0, 0, L.regionFrames);
  const step = (i: number) => staggerProgress(local, i, 0, L.headerStagger, L.headerFrames);
  // While the swarm fills, the multiplier counts with it; at the end it is the exact sourced ratio.
  const multiplier = multiplierText(fill >= 1 ? ratio : ratio * fill, props.lang, ratio);
  const base = `/comparisons/${index}`;
  const textStyle = { fontFamily: display, fontSize: L.equationSize, fontWeight: 800, lineHeight: 1, color: fg, whiteSpace: 'nowrap' } as const;
  return (
    <>
      <FullFrameSvg>
        <g opacity={regionIn}>
          <SwarmShape
            projection={projection}
            box={box}
            region={item.a}
            count={count}
            icon={item.icon}
            iconCode={item.b}
            color={accent}
            showRegion
            regionColor={regionColor}
            order="sweep"
            seed={item.seed}
            jitter={0.1}
            iconScale={0.84}
            progress={fill}
          />
          <path d={outline} fill="none" stroke={accent} strokeWidth={L.outlineWidth} strokeLinejoin="round" />
        </g>
      </FullFrameSvg>
      <div style={{ position: 'absolute', left: 0, right: 0, top: L.headerY - L.flagHeight / 2, height: L.flagHeight, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: L.headerGap }}>
        <HeaderFlag code={item.a} progress={step(0)} />
        <span {...textMark({ prop: `${base}/a`, maxLines: 1 })} style={{ ...textStyle, opacity: step(1) }}>=</span>
        <HeaderFlag code={item.b} progress={step(2)} />
        <span style={{ display: 'flex', alignItems: 'center', gap: Math.round(L.equationSize * 0.2), opacity: step(3), minWidth: L.multiplierWidth }}>
          {/* The × sign is drawn in the accent (decorative); the number is white for contrast. */}
          <span {...textMark({ prop: `${base}/aData`, role: 'decorative', maxLines: 1 })} style={{ ...textStyle, color: accent }}>
            ×
          </span>
          <span {...textMark({ prop: `${base}/aData`, maxLines: 1 })} style={textStyle}>
            {multiplier}
          </span>
        </span>
      </div>
      {item.subtitle !== undefined && (
        <div
          {...textMark({ prop: `${base}/subtitle`, maxLines: 1 })}
          style={{ position: 'absolute', left: 130, right: 130, top: L.subtitleTop, textAlign: 'center', fontFamily: display, fontSize: L.subtitleSize, fontWeight: 700, letterSpacing: '0.04em', textTransform: 'uppercase', color: fg, opacity: step(3), whiteSpace: 'nowrap' }}
        >
          {item.subtitle}
        </div>
      )}
      {props.footnote && (
        <FootnoteView text={sourceLine(a, b, props.lang)} top={L.footnoteTop} size={L.footnoteSize} color={muted} fontFamily={body} mark={{ prop: `${base}/aData`, role: 'secondary', maxLines: 2 }} />
      )}
    </>
  );
}

/** maps.compare v1 — comparisons share the scene duration equally; hard cut between them. */
export function MapsCompare({ props }: { props: MapsCompareProps }) {
  const { frame, durationInFrames } = useFrameInfo();
  const background = useColor(props.background);
  const count = props.comparisons.length;
  const index = keyframeAt(frame, count, durationInFrames);
  const start = keyframeStart(index, count, durationInFrames);
  const end = keyframeStart(index + 1, count, durationInFrames);
  return (
    <div style={{ position: 'absolute', inset: 0, background }}>
      {/* key: each comparison mounts fresh, so no memo of the previous one is reused. */}
      <Comparison key={index} item={props.comparisons[index]} index={index} local={frame - start} length={end - start} props={props} />
    </div>
  );
}
