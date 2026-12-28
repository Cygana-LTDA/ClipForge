import { useLayoutEffect, useMemo, useRef, useState, type RefObject } from 'react';
import katex from 'katex';
import { interpolateColor } from '../../../time/interpolate.ts';
import { useColor, useSurface } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { useScreen } from '../../../runtime/screen.tsx';
import { textMark } from '../../../runtime/text-marks.ts';
import { FullFrameGuard } from '../../diagram/StrokeLayer.tsx';
import { KATEX_CSS } from './katex-css.ts';
import { LINT_RULERS } from '../../../lint/math.ts';
import { emphasisAmount, fittedSize, layoutTerms, roomAt, termEntrance, type PlacedTerm } from './logic.ts';
import type { FormulaBlockProps, FormulaTerm } from './manifest.ts';

/**
 * After the KaTeX stylesheet: `size` is the size of the letters (KaTeX enlarges its text 1.21×), and the rules of
 * fractions, overlines and underlines never get thinner than 3 px, the minimum of the layout lint.
 */
const OWN_CSS =
  '.katex{font-size:1em}' +
  '.katex .mfrac .frac-line,.katex .katex-overline .overline-line,.katex .katex-underline .underline-line' +
  '{border-bottom-width:max(.04em,3px)!important}';

/** `trust: false` keeps links and HTML commands off; a formula the grammar let through and KaTeX refuses throws. */
function typeset(tex: string, size: number): string {
  return katex.renderToString(`\\displaystyle ${tex}`, {
    output: 'html',
    throwOnError: true,
    strict: 'error',
    trust: false,
    minRuleThickness: 3 / size,
  });
}

function Term({ placed, term, props, frame }: { placed: PlacedTerm; term: FormulaTerm; props: FormulaBlockProps; frame: number }) {
  const html = useMemo(() => typeset(placed.tex, props.size), [placed.tex, props.size]);
  const normal = useColor(term.color ?? props.color);
  const emphasis = useColor(props.emphasisColor ?? useSurface().accent);
  const { opacity, dy } = termEntrance(frame, placed.at, props.enterFrames, props.size);
  return (
    <span
      {...textMark({ prop: `/terms/${placed.index}/tex` })}
      style={{
        display: 'inline-block',
        color: interpolateColor(emphasisAmount(frame, term), normal, emphasis),
        opacity,
        transform: `translateY(${dy.toFixed(3)}px)`,
      }}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

const JUSTIFY = { left: 'flex-start', center: 'center', right: 'flex-end' } as const;
/** The lines sit in a box wider than the frame, so an overflowing formula stays anchored and the lint measures it. */
const REACH_SCREENS = 2;

/** text.formula-block v1. */
export function FormulaBlock({ props }: { props: FormulaBlockProps }) {
  return <Lines props={props} />;
}

/** text.formula-block v2: as large as `size` lets it be and `maxWidth` takes. */
export function FormulaBlockV2({ props }: { props: FormulaBlockProps }) {
  const { format, width } = useScreen();
  const room = props.maxWidth ?? roomAt(props.align, props.x, LINT_RULERS[format].minimum, width);
  // Only KaTeX knows how wide its own spaces and brackets are, and only after drawing them. The fonts are loaded before
  // the first frame, and an effect of layout runs again before the frame is taken: no frame shows the first size.
  const key = `${props.terms.map(({ tex, newLine }) => `${newLine}${tex}`).join('\n')}|${props.size}|${room}`;
  const [fitted, setFitted] = useState<{ key: string; size: number } | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const size = fitted?.key === key ? fitted.size : props.size;
  useLayoutEffect(() => {
    if (fitted?.key === key) return;
    const widest = Math.max(...Array.from(box.current!.children, (line) => (line as HTMLElement).offsetWidth));
    setFitted({ key, size: fittedSize(props.size, widest, room) });
  });
  return <Lines props={size === props.size ? props : { ...props, size }} box={box} />;
}

/** A term not yet on screen keeps its place, so nothing moves when it enters. */
function Lines({ props, box }: { props: FormulaBlockProps; box?: RefObject<HTMLDivElement | null> }) {
  const frame = useFrame();
  const lines = useMemo(() => layoutTerms(props.terms, props.staggerFrames), [props.terms, props.staggerFrames]);
  const reach = useScreen().width * REACH_SCREENS;
  const left = props.align === 'left' ? props.x : props.align === 'right' ? props.x - reach : props.x - reach / 2;
  return (
    <>
      <style>{KATEX_CSS + OWN_CSS}</style>
      <div
        ref={box}
        style={{
          position: 'absolute',
          left,
          top: props.y,
          width: reach,
          height: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: JUSTIFY[props.align],
          justifyContent: 'center',
          gap: props.lineGap,
          fontFamily: 'KaTeX_Main',
          fontSize: props.size,
          lineHeight: 1.2,
          whiteSpace: 'nowrap',
        }}
      >
        {lines.map((line) => (
          <div key={line[0].index} style={{ flexShrink: 0 }}>
            {line.map((placed) => (
              <Term key={placed.index} placed={placed} term={props.terms[placed.index]} props={props} frame={frame} />
            ))}
          </div>
        ))}
      </div>
      {/* Roots and stretched delimiters are SVG: same raster in any seek order. */}
      <FullFrameGuard />
    </>
  );
}
