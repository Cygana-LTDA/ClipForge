/**
 * Sonify score (docs/index.html#animacao-audio and #animacao-catalogo, DataSound): for each DataSound
 * metric, the value at the line head at every frame, normalized to [0, 1] with
 * the chart's own math (same chartFrameState, hold frames and metric slots as
 * MetricView). The API (C# AnimationSonify) turns the same levels into a tone;
 * both must agree on animation/fixtures/sonify/, the parity check between the
 * picture and the sound.
 *
 * Scale "series" (default) normalizes by the Y domain of the metric's last
 * frame, which IS the domain of the chart's `yScale: "fixed"` (fixedYDomain,
 * the template default): the pitch follows the head height as drawn on a fixed
 * chart, bit for bit. "screen" uses the `yScale: "rescale"` domain of each
 * frame, i.e. the head height as drawn on a rescaling chart (the running-max
 * rescale keeps a rising series at the top: a flat tone). The scale is a
 * document-level choice and does not read the scenes' `yScale`; the levels are
 * unchanged by the fixed-scale default (fixtures/sonify/score.json still
 * holds). "range" goes from the lowest to the highest value, without the zero. Mapping of mode "pitch" (inferred, not verified by listening):
 * f = minHz · (maxHz / minHz)^level. Pure: no DOM, no audio API.
 */

import type { ResolvedComposition, ResolvedScene, SonifyScale } from '../composition/types.ts';
import { chartFrameState, fixedYDomain } from '../elements/data/line-chart/state.ts';
import { curveOf, type CurveProp } from '../elements/data/shared-props.ts';
import { metricSlots } from '../templates/data-sound/sequence/slots.ts';
import { HOLD_FRAMES } from '../templates/data-sound/timing.ts';
import { isSonifiedTemplate } from './sonify-templates.ts';

export interface SonifySegment {
  /** Absolute frames, end exclusive. */
  startFrame: number;
  endFrame: number;
  sceneId: string;
  metricIndex: number;
  dataRef: string;
  /** One level per frame of the segment. */
  levels: number[];
}

/** Level per frame for one metric of `durationInFrames` frames. */
export function sonifyLevels(
  points: readonly (readonly [number, number])[],
  curve: 'linear' | 'step',
  durationInFrames: number,
  scale: SonifyScale,
): number[] {
  const values = points.map(([, y]) => y);
  const final = scale === 'range' ? { min: Math.min(...values), max: Math.max(...values) } : fixedYDomain(points, curve, durationInFrames, HOLD_FRAMES);
  const levels: number[] = [];
  for (let frame = 0; frame < durationInFrames; frame++) {
    const state = chartFrameState(points, curve, frame, durationInFrames, HOLD_FRAMES, 'rescale');
    const domain = scale === 'screen' ? state.domain : final;
    // Same as project().y in math.ts: the span falls back to 1 when flat.
    const span = domain.max - domain.min || 1;
    levels.push(Math.min(1, Math.max(0, (state.value - domain.min) / span)));
  }
  return levels;
}

/** `only`: one scale for every scene, whatever the document says. */
export function sonifyScore(composition: ResolvedComposition, only?: SonifyScale): SonifySegment[] {
  const segments: SonifySegment[] = [];
  for (const scene of composition.scenes) {
    if (scene.kind !== 'template' || !isSonifiedTemplate(scene.template)) continue;
    const own = composition.sonify?.scenes?.find((item) => item.scene.toLowerCase() === scene.id.toLowerCase());
    const scale = only ?? own?.scale ?? composition.sonify?.scale ?? 'series';
    if (scene.template.id === 'data-sound.metric') {
      segments.push(segment(composition, scene, 0, scene.props, scene.startFrame, scene.durationFrames, scale));
      continue;
    }
    const metrics = scene.props.metrics as Record<string, unknown>[];
    for (const slot of metricSlots(metrics.length, scene.durationFrames)) {
      segments.push(segment(composition, scene, slot.index, metrics[slot.index], scene.startFrame + slot.from, slot.durationInFrames, scale));
    }
  }
  return segments;
}

function segment(
  composition: ResolvedComposition,
  scene: ResolvedScene,
  index: number,
  metric: Record<string, unknown>,
  startFrame: number,
  frames: number,
  scale: SonifyScale,
): SonifySegment {
  const dataRef = metric.dataRef as string;
  const series = composition.data.find((s) => s.id === dataRef);
  if (!series) throw new Error(`série "${dataRef}" ausente de data[]`);
  const curve = curveOf((metric.curve as CurveProp | undefined) ?? 'series', series.curve);
  return {
    startFrame,
    endFrame: startFrame + frames,
    sceneId: scene.id,
    metricIndex: index,
    dataRef,
    levels: sonifyLevels(series.points, curve, frames, scale),
  };
}
