import type { ReactNode } from 'react';
import { BitBoxesView } from '../../elements/diagram/bit-boxes/BitBoxes.tsx';
import { useColorResolver } from '../../elements/diagram/colors.ts';
import { CurvedArrowView } from '../../elements/diagram/curved-arrow/CurvedArrow.tsx';
import { drawProgress, ramp, type DiagramFont } from '../../elements/diagram/draw.ts';
import { FlowchartView } from '../../elements/diagram/flowchart/Flowchart.tsx';
import { HandAnnotationView } from '../../elements/diagram/hand-annotation/HandAnnotation.tsx';
import { IconDrawView } from '../../elements/diagram/icon-draw/IconDraw.tsx';
import { LineDrawView } from '../../elements/diagram/line-draw/LineDraw.tsx';
import { PencilView } from '../../elements/diagram/pen-cursor/PenCursor.tsx';
import { FullFrameGuard } from '../../elements/diagram/StrokeLayer.tsx';
import { TableView } from '../../elements/diagram/table-draw/TableDraw.tsx';
import { TreeView } from '../../elements/diagram/tree/Tree.tsx';
import { ContainerCaption } from '../../elements/text/caption/Caption.tsx';
import { TypewriterView } from '../../elements/text/typewriter/Typewriter.tsx';
import { MenuView } from '../../elements/ui/menu-cursor/MenuCursor.tsx';
import { TerminalView } from '../../elements/ui/terminal/Terminal.tsx';
import { useDiagramFont, useFontFamily } from '../../runtime/environment.tsx';
import { useFrame, useScene } from '../../runtime/frame-context.tsx';
import { joinPointer, textMark } from '../../runtime/text-marks.ts';
import { useNarrationWords } from '../../runtime/words.tsx';
import { LABEL_Y, PEN_SIZE, STEP_FADE_FRAMES, TITLE_WIDTH, TITLE_Y, toFrameX, toFrameY } from './layout.ts';
import type { DevBoardProps, DevBoardStep } from './manifest.ts';
import { localFrame, penAt, planSteps, stepWidth, type StepPlan } from './steps.ts';

type Fonts = Record<DiagramFont, string>;

interface StepContext {
  resolve: (value: string) => string;
  fonts: Fonts;
  /** Version of the `diagram.icon-draw` shapes. */
  iconVersion: number;
}

const fail = (index: number, step: DevBoardStep, message: string): Error => new Error(`runtime.render_failed: dev-board: passo ${index} ("${step.kind}"): ${message}`);

/** One step at its local frame (>= 0). Payloads are guaranteed by planSteps; the checks here only narrow the types. */
function renderStep(step: DevBoardStep, index: number, local: number, { resolve, fonts, iconVersion }: StepContext): ReactNode {
  const base = joinPointer('/steps', index);
  const x = toFrameX(step.x);
  const y = toFrameY(step.y);
  const width = stepWidth(step);
  switch (step.kind) {
    case 'icon': {
      const p = step.icon;
      if (!p) throw fail(index, step, 'falta icon.');
      return <IconDrawView props={{ ...p, x, y }} color={resolve(p.color)} fontFamily={fonts[p.font]} progress={drawProgress(local, p.drawFrames)} mark={{ prop: joinPointer(base, 'icon', 'label'), maxLines: 1 }} version={iconVersion} />;
    }
    case 'line': {
      const p = step.line;
      if (!p) throw fail(index, step, 'falta line.');
      return <LineDrawView props={{ ...p, points: p.points.map((q) => ({ x: toFrameX(q.x), y: toFrameY(q.y) })) }} color={resolve(p.color)} progress={drawProgress(local, p.drawFrames)} />;
    }
    case 'arrow': {
      const p = step.arrow;
      if (!p) throw fail(index, step, 'falta arrow.');
      return (
        <CurvedArrowView
          props={{ ...p, x1: toFrameX(p.x1), y1: toFrameY(p.y1), x2: toFrameX(p.x2), y2: toFrameY(p.y2) }}
          color={resolve(p.color)}
          counterColor={resolve(p.counterColor)}
          counterTextColor={resolve('bg')}
          fontFamily={fonts.mono}
          progress={drawProgress(local, p.drawFrames)}
          mark={{ prop: joinPointer(base, 'arrow', 'counter'), maxLines: 1 }}
        />
      );
    }
    case 'table': {
      const p = step.table;
      if (!p) throw fail(index, step, 'falta table.');
      return <TableView props={p} x={x} y={y} width={width} color={resolve(p.color)} headerColor={resolve(p.headerColor)} fontFamily={fonts[p.font]} frame={local} base={joinPointer(base, 'table')} />;
    }
    case 'tree': {
      const p = step.tree;
      if (!p) throw fail(index, step, 'falta tree.');
      return <TreeView props={p} x={x} y={y} width={width} color={resolve(p.color)} nodeColor={resolve(p.nodeColor)} fontFamily={fonts[p.font]} frame={local} base={joinPointer(base, 'tree')} />;
    }
    case 'flowchart': {
      const p = step.flowchart;
      if (!p) throw fail(index, step, 'falta flowchart.');
      return (
        <FlowchartView
          props={p}
          x={x}
          y={y}
          width={width}
          color={resolve(p.color)}
          nodeColor={resolve(p.nodeColor)}
          labelColor={resolve(p.labelColor)}
          fontFamily={fonts[p.font]}
          monoFamily={fonts.mono}
          frame={local}
          base={joinPointer(base, 'flowchart')}
        />
      );
    }
    case 'bits': {
      const p = step.bits;
      if (!p) throw fail(index, step, 'falta bits.');
      return (
        <BitBoxesView
          props={p}
          x={x}
          y={y}
          width={width}
          color={resolve(p.color)}
          highlightColors={(p.highlights ?? []).map((h) => resolve(h.color))}
          fontFamily={fonts[p.font]}
          labelFamily={fonts[p.labelFont]}
          frame={local}
          base={joinPointer(base, 'bits')}
        />
      );
    }
    case 'terminal': {
      const p = step.terminal;
      if (!p) throw fail(index, step, 'falta terminal.');
      return (
        <TerminalView
          props={p}
          x={x}
          y={y}
          width={width}
          frame={local}
          textColor={resolve('fg')}
          promptColor={resolve('data.green')}
          errorColor={resolve('data.red')}
          fontFamily={fonts.mono}
          base={joinPointer(base, 'terminal')}
        />
      );
    }
    case 'menu': {
      const p = step.menu;
      if (!p) throw fail(index, step, 'falta menu.');
      return (
        <MenuView
          props={p}
          x={x}
          y={y}
          width={width}
          frame={local}
          textColor={resolve('fg')}
          highlightColor={resolve(p.highlight)}
          cursorColor={resolve('fg')}
          cursorOutline={resolve('bg')}
          fontFamily={fonts[p.font]}
          base={joinPointer(base, 'menu')}
        />
      );
    }
    case 'text': {
      const p = step.text;
      if (!p) throw fail(index, step, 'falta text.');
      // Anchor by alignment inside the step's box: left edge, center or right edge of x..x+width.
      const anchorX = p.align === 'left' ? x : p.align === 'center' ? x + width / 2 : x + width;
      return (
        <TypewriterView
          props={{ ...p, maxWidth: width }}
          x={anchorX}
          y={y}
          anchor="top"
          frame={local}
          color={resolve(p.color)}
          caretColor={resolve(p.caretColor)}
          underlineColor={resolve(p.underlineColor)}
          fontFamily={fonts[p.font]}
          mark={{ prop: joinPointer(base, 'text', 'text'), maxLines: 4 }}
        />
      );
    }
    case 'circle':
    case 'underline':
    case 'scribble': {
      const a = step.annotation;
      return (
        <HandAnnotationView
          props={{ ...a, kind: step.kind, x, y, width: step.width ?? 0, height: step.height ?? 0 }}
          color={resolve(a.color)}
          progress={drawProgress(local, a.drawFrames)}
        />
      );
    }
  }
}

/** dev-board.scene v1 ("Lousa dev"). */
export function DevBoard({ props, captionVersion = 1, iconVersion = 1 }: { props: DevBoardProps; captionVersion?: number; iconVersion?: number }) {
  const frame = useFrame();
  const scene = useScene();
  const words = useNarrationWords();
  const resolve = useColorResolver();
  const fonts: Fonts = { hand: useDiagramFont('hand'), mono: useFontFamily('mono'), display: useFontFamily('display'), body: useFontFamily('body') };
  const steps = props.steps ?? [];
  const plan = planSteps(steps, words, scene.startFrame);
  if (!plan.ok) throw new Error(`runtime.render_failed: dev-board: ${plan.reason}`);
  const plans: StepPlan[] = plan.plans;
  const pen = props.pen ? penAt(steps, plans, frame, iconVersion) : null;
  return (
    <div style={{ position: 'absolute', inset: 0, background: resolve(props.background) }}>
      {props.label !== undefined && (
        <div
          {...textMark({ prop: '/label', place: '/labelSize', role: 'secondary', maxLines: 1 })}
          style={{
            position: 'absolute',
            left: 0,
            right: 0,
            top: LABEL_Y,
            transform: 'translateY(-50%)',
            textAlign: 'center',
            color: resolve(props.labelColor),
            fontFamily: fonts.hand,
            fontSize: props.labelSize,
            fontWeight: 700,
            lineHeight: 1.1,
            whiteSpace: 'nowrap',
          }}
        >
          {props.label}
        </div>
      )}
      {props.title !== undefined && (
        <TypewriterView
          props={{
            text: props.title,
            align: 'center',
            maxWidth: TITLE_WIDTH,
            size: props.titleSize,
            font: 'hand',
            weight: 700,
            color: props.titleColor,
            framesPerWord: props.titleFramesPerWord,
            caret: false,
            caretColor: 'accent',
            underline: props.titleUnderline,
            underlineColor: props.labelColor,
            underlineFrames: 18,
          }}
          x={540}
          y={TITLE_Y}
          frame={frame - props.titleFrom}
          color={resolve(props.titleColor)}
          caretColor={resolve('accent')}
          underlineColor={resolve(props.labelColor)}
          fontFamily={fonts.hand}
          mark={{ prop: '/title', place: '/titleSize', maxLines: 2 }}
        />
      )}
      {steps.map((step, i) => {
        const local = localFrame(frame, plans[i]);
        if (local < 0) return null;
        // A removed step (until / untilWord) fades out over STEP_FADE_FRAMES and is then unmounted.
        const end = plans[i].end;
        const fade = end === null ? 1 : 1 - ramp(frame, end, end + STEP_FADE_FRAMES);
        if (fade <= 0) return null;
        return (
          <div key={i} style={fade < 1 ? { opacity: fade } : undefined}>
            {renderStep(step, i, local, { resolve, fonts, iconVersion })}
          </div>
        );
      })}
      {pen && (
        <PencilView
          tip={pen.tip}
          size={PEN_SIZE}
          angleDeg={-58}
          opacity={pen.opacity}
          colors={{ body: resolve('data.orange'), band: resolve('muted'), eraser: resolve('accentHi'), wood: '#E8C48F', lead: '#D8D8D8' }}
        />
      )}
      {/* Every frame is fully re-rastered, so a frame that only changes HTML (typed text, hover) is also independent of the frame drawn before it. */}
      <FullFrameGuard />
      {props.caption.mode !== 'none' && <ContainerCaption mode={props.caption.mode} props={props.caption} mark={{ prop: '/caption/mode', place: '/caption/y', role: 'caption' }} version={captionVersion} />}
    </div>
  );
}

/** dev-board.scene v2: the caption follows text.caption v5. */
export function DevBoardV2({ props }: { props: DevBoardProps }) {
  return <DevBoard props={props} captionVersion={5} />;
}

/** dev-board.scene v3: v2 with the base of the laptop icon closed. */
export function DevBoardV3({ props }: { props: DevBoardProps }) {
  return <DevBoard props={props} captionVersion={5} iconVersion={2} />;
}

/** dev-board.scene v4: the caption follows text.caption v7. */
export function DevBoardV4({ props }: { props: DevBoardProps }) {
  return <DevBoard props={props} iconVersion={2} captionVersion={7} />;
}
