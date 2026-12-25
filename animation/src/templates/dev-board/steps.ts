/**
 * Pure logic of the dev-board steps (no React): how long each kind of step
 * takes by itself, where it starts, the local frame it sees, and where the
 * pencil is. Everything is a function of the scene frame and of the
 * transcript words of the composition.
 */

import type { ResolvedWord } from '../../composition/types.ts';
import { drawProgress, headOfLatest } from '../../elements/diagram/draw.ts';
import { bitDuration, bitEvents, bitChars, bitLayout, highlightProblem, type BitArea } from '../../elements/diagram/bit-boxes/layout.ts';
import { curvePath } from '../../elements/diagram/curved-arrow/geometry.ts';
import { flowArea, flowDuration, flowEvents, flowLayout } from '../../elements/diagram/flowchart/layout.ts';
import { annotationDrawing } from '../../elements/diagram/hand-annotation/geometry.ts';
import { iconDrawing } from '../../elements/diagram/icon-draw/icons.ts';
import { lineLayers, linePath } from '../../elements/diagram/line.ts';
import type { PointOn, Pt } from '../../elements/diagram/path.ts';
import { gridSequence, tableArea, tableDuration, tableGeometry } from '../../elements/diagram/table-draw/layout.ts';
import { treeArea, treeDuration, treeHead, treeLayout } from '../../elements/diagram/tree/layout.ts';
import { penOpacity } from '../../elements/diagram/pen-cursor/geometry.ts';
import { typewriterDuration, wordCount } from '../../elements/text/typewriter/typewriter.ts';
import { menuDuration } from '../../elements/ui/menu-cursor/timeline.ts';
import { terminalDuration } from '../../elements/ui/terminal/timeline.ts';
import { CANVAS, PEN_FADE_FRAMES, PEN_HOLD_FRAMES, toFrameX, toFrameY } from './layout.ts';
import { STEP_PAYLOAD, type DevBoardStep } from './manifest.ts';

/** Default width of a step: from its x to the right edge of the canvas (a menu is narrower). */
export function stepWidth(step: DevBoardStep): number {
  return step.width ?? (step.kind === 'menu' ? 520 : CANVAS.width - step.x);
}

/** Which payload a step reads and whether it is there; a problem is a message, never a repair. */
export function stepProblem(step: DevBoardStep): string | null {
  const name = STEP_PAYLOAD[step.kind];
  if (step.kind !== 'circle' && step.kind !== 'underline' && step.kind !== 'scribble' && (step as unknown as Record<string, unknown>)[name] === undefined) {
    return `o tipo "${step.kind}" exige a prop "${name}".`;
  }
  if ((step.kind === 'circle' || step.kind === 'underline' || step.kind === 'scribble') && (step.width === undefined || step.height === undefined)) {
    return `o tipo "${step.kind}" exige width e height (a caixa do alvo).`;
  }
  return null;
}

/** Natural length of a step's own animation, frames (what it takes at its normal speed). */
export function naturalDuration(step: DevBoardStep): number {
  const drawing = (frames: number) => Math.max(1, frames);
  switch (step.kind) {
    case 'icon':
      return drawing(step.icon!.drawFrames);
    case 'line':
      return drawing(step.line!.drawFrames);
    case 'arrow':
      return drawing(step.arrow!.drawFrames);
    case 'table': {
      const t = step.table!;
      return tableDuration(t.columns.length, t.rows.length, { drawFrames: t.drawFrames, cellFrames: t.cellFrames });
    }
    case 'tree': {
      const t = step.tree!;
      return treeDuration(t.nodes.length, { stagger: t.stagger, edgeFrames: t.edgeFrames, nodeFrames: t.nodeFrames });
    }
    case 'flowchart': {
      const f = step.flowchart!;
      const layout = flowLayout(f.nodes, f.edges, flowArea(f, 0, 0, stepWidth(step)));
      return layout.ok ? flowDuration(layout, { nodeFrames: f.nodeFrames, edgeFrames: f.edgeFrames }) : 1;
    }
    case 'bits': {
      const b = step.bits!;
      return bitDuration(bitChars(b.bits).length, b.highlights?.length ?? 0, { revealFrames: b.revealFrames });
    }
    case 'terminal':
      return terminalDuration(step.terminal!.lines, step.terminal!);
    case 'menu':
      return menuDuration(step.menu!);
    case 'text': {
      const t = step.text!;
      return typewriterDuration(wordCount(t.text), t.framesPerWord, t.underline, t.underlineFrames);
    }
    case 'circle':
    case 'underline':
    case 'scribble':
      return drawing(step.annotation.drawFrames);
  }
}

export interface StepPlan {
  /** Scene frame at which the step starts (may be negative when its first word precedes the scene). */
  start: number;
  /** Frames the step's animation is stretched to; null = natural speed. */
  span: number | null;
  natural: number;
  /** Scene frame at which the step starts to fade out; null = it stays to the end. */
  end: number | null;
}

export type PlanResult = { ok: true; plans: StepPlan[] } | { ok: false; reason: string };

/** Scene frame at which a step is removed (`until` or the start of `untilWord`); null when it stays. */
function resolveEnd(step: DevBoardStep, words: readonly ResolvedWord[], sceneStartFrame: number, at: string): { ok: true; end: number | null } | { ok: false; reason: string } {
  if (step.until !== undefined && step.untilWord !== undefined) return { ok: false, reason: `${at}: informe until OU untilWord, não os dois.` };
  if (step.until !== undefined) return { ok: true, end: step.until };
  if (step.untilWord === undefined) return { ok: true, end: null };
  const word = words.find((w) => w.index === step.untilWord);
  if (!word) return { ok: false, reason: `${at}: a palavra ${step.untilWord} (untilWord) não existe na narração desta composição (${words.length} palavras).` };
  return { ok: true, end: word.startFrame - sceneStartFrame };
}

/**
 * Resolves every step's start and span. Word timing reads the transcript words
 * of the composition (the temporal authority) and converts them to scene
 * frames; there is no time in the props. Contradictions are reported with the
 * step index (the prop schema cannot compare fields).
 */
export function planSteps(steps: readonly DevBoardStep[], words: readonly ResolvedWord[], sceneStartFrame: number): PlanResult {
  const plans: StepPlan[] = [];
  for (const [i, step] of steps.entries()) {
    const at = `passo ${i} ("${step.kind}")`;
    const problem = stepProblem(step);
    if (problem) return { ok: false, reason: `${at}: ${problem}` };
    const natural = naturalDuration(step);
    const byWord = step.wordStart !== undefined;
    if (byWord === (step.from !== undefined)) {
      return { ok: false, reason: `${at}: informe from (quadro da cena) OU wordStart (palavra da narração), um dos dois.` };
    }
    if (step.wordEnd !== undefined && !byWord) return { ok: false, reason: `${at}: wordEnd só vale junto de wordStart.` };
    if (step.wordEnd !== undefined && step.frames !== undefined) return { ok: false, reason: `${at}: wordEnd e frames estendem o passo de duas formas; use um.` };
    const ending = resolveEnd(step, words, sceneStartFrame, at);
    if (!ending.ok) return ending;
    if (!byWord) {
      if (ending.end !== null && ending.end <= step.from!) return { ok: false, reason: `${at}: until (${ending.end}) precisa ser depois do início (${step.from}).` };
      plans.push({ start: step.from!, span: step.frames ?? null, natural, end: ending.end });
      continue;
    }
    const first = words.find((w) => w.index === step.wordStart);
    if (!first) return { ok: false, reason: `${at}: a palavra ${step.wordStart} não existe na narração desta composição (${words.length} palavras).` };
    const start = first.startFrame - sceneStartFrame;
    if (ending.end !== null && ending.end <= start) return { ok: false, reason: `${at}: o passo some (quadro ${ending.end}) antes de começar (quadro ${start}).` };
    if (step.wordEnd === undefined) {
      plans.push({ start, span: step.frames ?? null, natural, end: ending.end });
      continue;
    }
    if (step.wordEnd < step.wordStart!) return { ok: false, reason: `${at}: wordEnd ${step.wordEnd} vem antes de wordStart ${step.wordStart}.` };
    const last = words.find((w) => w.index === step.wordEnd);
    if (!last) return { ok: false, reason: `${at}: a palavra ${step.wordEnd} não existe na narração desta composição (${words.length} palavras).` };
    plans.push({ start, span: Math.max(1, last.endFrame - sceneStartFrame - start), natural, end: ending.end });
  }
  return { ok: true, plans };
}

/**
 * Frame of the step's own animation at a scene frame: negative before it
 * starts; a stretched step sees its natural timeline scaled to its span.
 */
export function localFrame(sceneFrame: number, plan: StepPlan): number {
  const elapsed = sceneFrame - plan.start;
  if (elapsed < 0) return elapsed;
  return plan.span === null ? elapsed : (elapsed * plan.natural) / plan.span;
}

/** Frames the step occupies in the scene (its span, or its natural length). */
export function sceneSpan(plan: StepPlan): number {
  return plan.span ?? plan.natural;
}

/** Pencil tip of a step at a local frame, in FRAME coordinates; null for kinds that do not draw strokes (terminal, menu, text) or before the start. */
export function stepHead(step: DevBoardStep, local: number, iconVersion = 1): PointOn | null {
  if (local < 0) return null;
  const at = (p: Pt): Pt => ({ x: toFrameX(p.x), y: toFrameY(p.y) });
  const shift = (points: readonly Pt[]): Pt[] => points.map(at);
  const x = toFrameX(step.x);
  const y = toFrameY(step.y);
  switch (step.kind) {
    case 'icon': {
      const p = step.icon!;
      return iconDrawing({ name: p.name, x, y, size: p.size }, drawProgress(local, p.drawFrames), iconVersion).head;
    }
    case 'line': {
      const p = step.line!;
      return lineLayers(linePath(shift(p.points), p.hand, `line:${p.seed}`), p.style, p.strokeWidth, p.arrow, drawProgress(local, p.drawFrames)).head;
    }
    case 'arrow': {
      const p = step.arrow!;
      const ends = { x1: toFrameX(p.x1), y1: toFrameY(p.y1), x2: toFrameX(p.x2), y2: toFrameY(p.y2) };
      return lineLayers(linePath(curvePath(ends, p.bend), p.hand, `arrow:${p.seed}`), p.style, p.strokeWidth, p.arrow, drawProgress(local, p.drawFrames)).head;
    }
    case 'table': {
      const t = step.table!;
      const area = tableArea(t, x, y, stepWidth(step));
      return gridSequence(tableGeometry(t.columns.length, t.rows.length, area), area, drawProgress(local, t.drawFrames)).head;
    }
    case 'tree': {
      const t = step.tree!;
      const layout = treeLayout(t.nodes, treeArea(t, x, y, stepWidth(step)));
      return layout.ok ? treeHead(layout, local, { stagger: t.stagger, edgeFrames: t.edgeFrames, nodeFrames: t.nodeFrames }) : null;
    }
    case 'flowchart': {
      const f = step.flowchart!;
      const layout = flowLayout(f.nodes, f.edges, flowArea(f, x, y, stepWidth(step)));
      return layout.ok ? headOfLatest(flowEvents(layout, { nodeFrames: f.nodeFrames, edgeFrames: f.edgeFrames }), local) : null;
    }
    case 'bits': {
      const b = step.bits!;
      const chars = bitChars(b.bits);
      if (highlightProblem(chars.length, b.highlights)) return null;
      const area: BitArea = { x, y, maxWidth: stepWidth(step), boxSize: b.boxSize, gap: b.gap, groupSize: b.groupSize, groupGap: b.groupGap };
      const { boxes } = bitLayout(chars.length, area);
      return headOfLatest(bitEvents(boxes, b.highlights ?? [], b.boxSize, { revealFrames: b.revealFrames }), local);
    }
    case 'circle':
    case 'underline':
    case 'scribble': {
      const a = step.annotation;
      return annotationDrawing(step.kind, { x, y, width: step.width ?? 0, height: step.height ?? 0 }, a.padding, a.seed, drawProgress(local, a.drawFrames)).head;
    }
    case 'terminal':
    case 'menu':
    case 'text':
      return null;
  }
}

export interface PenState {
  tip: PointOn;
  opacity: number;
  /** Index of the step whose stroke the pencil is on (used by the static pen-over-text check). */
  step: number;
}

/**
 * Where the pencil is at a scene frame: on the tip of the stroke of the step
 * that started last, held for PEN_HOLD_FRAMES after the step ends and faded
 * over PEN_FADE_FRAMES. Steps without strokes do not take the pencil (it
 * keeps following the last stroke step until its fade ends).
 */
export function penAt(steps: readonly DevBoardStep[], plans: readonly StepPlan[], sceneFrame: number, iconVersion = 1): PenState | null {
  let chosen = -1;
  steps.forEach((step, i) => {
    const local = localFrame(sceneFrame, plans[i]);
    if (local < 0) return;
    // Kinds with no pencil never claim it.
    if (step.kind === 'terminal' || step.kind === 'menu' || step.kind === 'text') return;
    if (chosen < 0 || plans[i].start >= plans[chosen].start) chosen = i;
  });
  if (chosen < 0) return null;
  const plan = plans[chosen];
  const opacity = penOpacity(sceneFrame - plan.start, sceneSpan(plan), PEN_HOLD_FRAMES, PEN_FADE_FRAMES);
  if (opacity <= 0) return null;
  const tip = stepHead(steps[chosen], localFrame(sceneFrame, plan), iconVersion);
  return tip ? { tip, opacity, step: chosen } : null;
}
