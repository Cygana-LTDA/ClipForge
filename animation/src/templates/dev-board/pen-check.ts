/**
 * Static check of the dev-board pencil (F5, requested by the user on
 * 14/12/2026): warns BEFORE any render when the decorative pencil (`pen: true`)
 * passes over the area of a step that shows text. The rendered layout lint can
 * only catch it afterwards, and only when the overlap happens to drop the
 * measured contrast below the limit (`lint.contrast.low`, which blocks the
 * delivery); this check sees every frame from the props alone.
 *
 * Pure (no React, no DOM): it replays the same step plan and pencil position
 * the template draws (planSteps/penAt in steps.ts) and the pencil's own
 * polygons (pencilShapes). Text areas come from the props, not from measured
 * glyphs, so they are estimates: a typed text uses its step box and a line
 * count estimated from the characters; a terminal, a menu, a table and bit
 * boxes use their exact layout boxes. Trees and flowcharts are not text steps
 * here (their labels sit inside their own strokes, where the pencil draws them).
 *
 * Annotations are exempt (user decision of 15/12/2026): a `circle`,
 * `underline` or `scribble` step (diagram.hand-annotation) exists to mark a
 * text, so its pencil over that text is the point, not a mistake. The warning
 * stays for the pencil WRITING or DRAWING anything else (line, arrow, icon,
 * table, tree…) over a visible text.
 */

import type { ResolvedWord } from '../../composition/types.ts';
import { bitChars, bitLayout } from '../../elements/diagram/bit-boxes/layout.ts';
import { PENCIL_ANGLE_DEG, pencilShapes } from '../../elements/diagram/pen-cursor/geometry.ts';
import { tableArea, tableGeometry } from '../../elements/diagram/table-draw/layout.ts';
import { menuHeight } from '../../elements/ui/menu-cursor/timeline.ts';
import { terminalHeight } from '../../elements/ui/terminal/timeline.ts';
import { PEN_SIZE, STEP_FADE_FRAMES, toFrameX, toFrameY } from './layout.ts';
import type { DevBoardStep } from './manifest.ts';
import { penAt, planSteps, stepWidth, type StepPlan } from './steps.ts';

export const PEN_OVER_TEXT = 'template.dev_board.pen_over_text';

/** Kinds whose area shows text the pencil can cover. */
export const TEXT_STEP_KINDS = ['text', 'terminal', 'menu', 'table', 'bits'] as const;

/** Pencil steps that mark a text on purpose (diagram.hand-annotation kinds): never a pen_over_text warning. */
export const ANNOTATION_STEP_KINDS = ['circle', 'underline', 'scribble'] as const;

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

/** Average advance of a glyph in em, to estimate where a typed text wraps (Caveat/Exo 2 sit around 0.45–0.55). */
const AVERAGE_ADVANCE_EM = 0.55;
/** Line height of the typewriter (Typewriter.tsx). */
const TYPEWRITER_LINE_HEIGHT = 1.15;

/** Text area of a step in FRAME coordinates, or null when the kind shows no text (or its payload is missing). */
export function textArea(step: DevBoardStep): Box | null {
  const left = toFrameX(step.x);
  const top = toFrameY(step.y);
  const width = stepWidth(step);
  switch (step.kind) {
    case 'text': {
      const t = step.text;
      if (!t) return null;
      const perLine = Math.max(1, Math.floor(width / (t.size * AVERAGE_ADVANCE_EM)));
      const lines = t.text.split('\n').reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / perLine)), 0);
      return { left, top, right: left + width, bottom: top + Math.min(lines, 4) * t.size * TYPEWRITER_LINE_HEIGHT };
    }
    case 'terminal': {
      const t = step.terminal;
      if (!t) return null;
      return { left, top, right: left + width, bottom: top + terminalHeight(t.lines.length, t.fontSize) };
    }
    case 'menu': {
      const m = step.menu;
      if (!m) return null;
      return { left, top, right: left + width, bottom: top + menuHeight({ fontSize: m.fontSize, itemCount: m.items.length }) };
    }
    case 'table': {
      const t = step.table;
      if (!t) return null;
      const g = tableGeometry(t.columns.length, t.rows.length, tableArea(t, left, top, width));
      return { left, top, right: g.right, bottom: g.bottom };
    }
    case 'bits': {
      const b = step.bits;
      if (!b) return null;
      const { boxes } = bitLayout(bitChars(b.bits).length, { x: left, y: top, maxWidth: width, boxSize: b.boxSize, gap: b.gap, groupSize: b.groupSize, groupGap: b.groupGap });
      if (boxes.length === 0) return null;
      return {
        left: Math.min(...boxes.map((box) => box.left)),
        top: Math.min(...boxes.map((box) => box.top)),
        right: Math.max(...boxes.map((box) => box.left)) + b.boxSize,
        bottom: Math.max(...boxes.map((box) => box.top)) + b.boxSize,
      };
    }
    default:
      return null;
  }
}

/** True when a step is on screen at a scene frame (started, and not yet faded out after `until`/`untilWord`). */
function visible(plan: StepPlan, sceneFrame: number): boolean {
  return sceneFrame >= plan.start && (plan.end === null || sceneFrame < plan.end + STEP_FADE_FRAMES);
}

/** Points along the pencil's axis (tip to eraser), enough to hit any box larger than the pencil is wide. */
function pencilSamples(tip: { x: number; y: number }): { x: number; y: number }[] {
  const points = pencilShapes(tip, PEN_SIZE, PENCIL_ANGLE_DEG).flatMap((shape) => shape.points);
  const samples = [tip, ...points];
  for (let k = 1; k <= 10; k++) {
    const a = k / 10;
    samples.push({ x: tip.x + Math.cos((PENCIL_ANGLE_DEG * Math.PI) / 180) * a * PEN_SIZE * 0.93, y: tip.y + Math.sin((PENCIL_ANGLE_DEG * Math.PI) / 180) * a * PEN_SIZE * 0.93 });
  }
  return samples;
}

const inside = (p: { x: number; y: number }, box: Box): boolean => p.x >= box.left && p.x <= box.right && p.y >= box.top && p.y <= box.bottom;

export interface PenOverText {
  /** Step whose stroke the pencil is drawing. */
  penStep: number;
  /** Text step it passes over. */
  textStep: number;
  /** First scene frame where it happens. */
  sceneFrame: number;
}

/**
 * Every (pencil step, text step) pair where the pencil, while visible, touches
 * the text area of ANOTHER visible step, with the first scene frame of each.
 * Annotation steps (ANNOTATION_STEP_KINDS) are skipped as the pencil step.
 * Nothing when the pencil is off or the steps do not plan (the render reports
 * those as runtime.render_failed).
 */
export function penOverText(props: { pen: boolean; steps?: DevBoardStep[] }, words: readonly ResolvedWord[], sceneStartFrame: number, durationFrames: number, iconVersion = 1): PenOverText[] {
  const steps = props.steps ?? [];
  if (!props.pen || steps.length === 0) return [];
  const plan = planSteps(steps, words, sceneStartFrame);
  if (!plan.ok) return [];
  const areas = steps.map((step) => ((TEXT_STEP_KINDS as readonly string[]).includes(step.kind) ? textArea(step) : null));
  if (areas.every((area) => area === null)) return [];
  const found = new Map<string, PenOverText>();
  for (let frame = 0; frame < durationFrames; frame++) {
    const pen = penAt(steps, plan.plans, frame, iconVersion);
    if (!pen || (ANNOTATION_STEP_KINDS as readonly string[]).includes(steps[pen.step].kind)) continue;
    const samples = pencilSamples(pen.tip);
    areas.forEach((area, i) => {
      if (area === null || i === pen.step || !visible(plan.plans[i], frame)) return;
      const key = `${pen.step}:${i}`;
      if (found.has(key)) return;
      if (samples.some((p) => inside(p, area))) found.set(key, { penStep: pen.step, textStep: i, sceneFrame: frame });
    });
  }
  return [...found.values()].sort((a, b) => a.penStep - b.penStep || a.textStep - b.textStep);
}
