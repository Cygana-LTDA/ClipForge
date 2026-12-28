import { Fragment } from 'react';
import { useColor, useDiagramFont } from '../../../runtime/environment.tsx';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { textMark, type TextMark } from '../../../runtime/text-marks.ts';
import { caretOn, revealedWords, typewriterTokens, underlineProgress, wordCount } from './typewriter.ts';
import type { TypewriterContentProps, TypewriterProps } from './manifest.ts';

const ALIGN_TRANSLATE = { left: '0%', center: '-50%', right: '-100%' } as const;
const UNDERLINE_HEIGHT = 5;

export interface TypewriterViewProps {
  props: TypewriterContentProps;
  x: number;
  y: number;
  /** Frame relative to the moment the first word appears (negative: hidden). */
  frame: number;
  color: string;
  caretColor: string;
  underlineColor: string;
  fontFamily: string;
  /** Whether y is the vertical center of the block (the element) or its top edge (the template, which lays boxes out from their top). */
  anchor?: 'center' | 'top';
  mark?: TextMark;
}

/** The text with the words shown at `frame`; the rest keeps its place, hidden. */
export function TypewriterView({ props, x, y, frame, color, caretColor, underlineColor, fontFamily, anchor = 'center', mark }: TypewriterViewProps) {
  const tokens = typewriterTokens(props.text);
  const total = wordCount(props.text);
  const shown = revealedWords(frame, total, props.framesPerWord);
  const underline = props.underline ? underlineProgress(frame, total, props.framesPerWord, props.underlineFrames) : 0;
  return (
    <div style={{ position: 'absolute', left: x, top: y, transform: `translate(${ALIGN_TRANSLATE[props.align]}, ${anchor === 'top' ? '0%' : '-50%'})`, maxWidth: props.maxWidth, width: 'max-content' }}>
      <div
        {...textMark(mark)}
        style={{
          position: 'relative',
          color,
          fontFamily,
          fontSize: props.size,
          fontWeight: props.weight,
          lineHeight: 1.15,
          textAlign: props.align,
        }}
      >
        {tokens.map((token, i) => {
          if (token.kind === 'break') return <br key={`b${i}`} />;
          return (
            <Fragment key={`w${i}`}>
              <span style={{ visibility: token.index < shown ? 'visible' : 'hidden' }}>{token.text}</span>
              {props.caret && token.index === shown - 1 && (
                // Zero-width anchor: the caret never moves the words that are still hidden.
                <span style={{ display: 'inline-block', width: 0, position: 'relative' }}>
                  <span style={{ position: 'absolute', left: 6, top: '0.12em', width: 5, height: '0.85em', background: caretColor, visibility: caretOn(frame) ? 'visible' : 'hidden' }} />
                </span>
              )}
              {' '}
            </Fragment>
          );
        })}
        {underline > 0 && (
          <span
            aria-hidden="true"
            style={{
              position: 'absolute',
              left: 0,
              bottom: -Math.round(props.size * 0.12),
              width: '100%',
              height: UNDERLINE_HEIGHT,
              background: `repeating-linear-gradient(90deg, ${underlineColor} 0px, ${underlineColor} 22px, transparent 22px, transparent 36px)`,
              clipPath: `inset(0 ${((1 - underline) * 100).toFixed(3)}% 0 0)`,
            }}
          />
        )}
      </div>
    </div>
  );
}

/** text.typewriter v1. */
export function Typewriter({ props }: { props: TypewriterProps }) {
  return (
    <TypewriterView
      props={props}
      x={props.x}
      y={props.y}
      frame={useFrame()}
      color={useColor(props.color)}
      caretColor={useColor(props.caretColor)}
      underlineColor={useColor(props.underlineColor)}
      fontFamily={useDiagramFont(props.font)}
      mark={{ prop: '/text', place: '/y', maxLines: 4 }}
    />
  );
}
