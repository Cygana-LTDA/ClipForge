import { useBrand, useColor, useFontFamily } from '../../../runtime/environment.tsx';
import { useTextOn } from '../../text-on.ts';
import { useFrame } from '../../../runtime/frame-context.tsx';
import { joinPointer, textMark } from '../../../runtime/text-marks.ts';
import type { TerminalContentProps, TerminalProps } from './manifest.ts';
import { activeLine, BAR_HEIGHT, BODY_PADDING, cursorVisible, lineHeight, lineVisible, lineWindows, terminalHeight, typedChars, windowOpacity } from './timeline.ts';

/** macOS traffic-light colors (decorative: they carry no text). */
const LIGHTS = ['#FF5F57', '#FEBC2E', '#28C840'] as const;
const WINDOW_BACKGROUND = '#0E0E10';
const BAR_BACKGROUND = '#1C1C20';
const WINDOW_BORDER = '#34343A';
const OUTPUT_COLOR = '#C9C9CF';
const TITLE_COLOR = '#9A9AA2';

export interface TerminalViewProps {
  props: TerminalContentProps;
  x: number;
  y: number;
  width: number;
  frame: number;
  textColor: string;
  promptColor: string;
  errorColor: string;
  fontFamily: string;
  /** Pointer of the props that hold the terminal ('' for the element, '/steps/5/terminal' in the template). */
  base: string;
}

/** The window with the lines typed so far. */
export function TerminalView({ props, x, y, width, frame, textColor, promptColor, errorColor, fontFamily, base }: TerminalViewProps) {
  const windows = lineWindows(props.lines, props);
  const active = activeLine(frame, windows);
  const showCursor = props.cursor && cursorVisible(frame, windows, props.lines);
  const rowHeight = lineHeight(props.fontSize);
  return (
    <div
      style={{
        position: 'absolute',
        left: x,
        top: y,
        width,
        height: terminalHeight(props.lines.length, props.fontSize),
        boxSizing: 'border-box',
        background: WINDOW_BACKGROUND,
        border: `3px solid ${WINDOW_BORDER}`,
        borderRadius: 22,
        overflow: 'hidden',
        opacity: windowOpacity(frame, props.enterFrames),
      }}
    >
      <div style={{ position: 'relative', height: BAR_HEIGHT, background: BAR_BACKGROUND }}>
        {LIGHTS.map((color, i) => (
          <span key={color} aria-hidden="true" style={{ position: 'absolute', left: 26 + i * 34, top: (BAR_HEIGHT - 20) / 2, width: 20, height: 20, borderRadius: '50%', background: color }} />
        ))}
        {props.title !== undefined && (
          <div
            {...textMark({ prop: joinPointer(base, 'title'), maxLines: 1, role: 'secondary' })}
            style={{ position: 'absolute', left: 0, right: 0, top: 0, height: BAR_HEIGHT, display: 'flex', alignItems: 'center', justifyContent: 'center', color: TITLE_COLOR, fontFamily, fontSize: 24, fontWeight: 500, whiteSpace: 'nowrap' }}
          >
            {props.title}
          </div>
        )}
      </div>
      <div style={{ position: 'relative', padding: BODY_PADDING, fontFamily, fontSize: props.fontSize, lineHeight: `${rowHeight}px`, whiteSpace: 'pre', fontWeight: 500 }}>
        {props.lines.map((line, k) => {
          if (!lineVisible(frame, windows[k])) return <div key={k} style={{ height: rowHeight }} />;
          const typed = [...line.text].slice(0, typedChars(frame, line, windows[k], props.charFrames)).join('');
          const color = line.kind === 'error' ? errorColor : line.kind === 'output' ? OUTPUT_COLOR : textColor;
          return (
            <div key={k} style={{ height: rowHeight, display: 'flex', alignItems: 'center' }}>
              {line.kind === 'command' && <span style={{ color: promptColor, marginRight: '0.6em' }}>{props.prompt}</span>}
              <span {...textMark({ prop: joinPointer(base, 'lines', k, 'text'), maxLines: 1, role: 'secondary' })} style={{ color }}>
                {typed}
              </span>
              {showCursor && k === active && (
                <span aria-hidden="true" style={{ display: 'inline-block', width: '0.6em', height: '1.05em', marginLeft: 2, background: textColor, opacity: 0.85 }} />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function TerminalLayer({ props, textColor, promptColor, errorColor }: { props: TerminalProps; textColor: string; promptColor: string; errorColor: string }) {
  return (
    <TerminalView
      props={props}
      x={props.x}
      y={props.y}
      width={props.termWidth}
      frame={useFrame()}
      textColor={textColor}
      promptColor={promptColor}
      errorColor={errorColor}
      fontFamily={useFontFamily('mono')}
      base=""
    />
  );
}

/** ui.terminal v1. */
export function Terminal({ props }: { props: TerminalProps }) {
  return <TerminalLayer props={props} textColor={useColor('fg')} promptColor={useColor('data.green')} errorColor={useColor('data.red')} />;
}

/** ui.terminal v2. A kit without the data colors (Cygana) has the prompt in the ink of the window and the errors in its light accent. */
export function TerminalV2({ props }: { props: TerminalProps }) {
  const { colors } = useBrand();
  const text = useTextOn(WINDOW_BACKGROUND, undefined);
  return <TerminalLayer props={props} textColor={text} promptColor={colors['data.green'] ?? text} errorColor={colors['data.red'] ?? colors.accentHi} />;
}
