/**
 * Text that a motion.move makes wobble too much to be read on a phone (docs/index.html#animacao-lint). A warning: a short
 * word may shake on purpose. Counted at the corner of the text farthest from the turning point, where an angle or a size
 * that wobbles goes farther than a displacement of the same number. What a link brings from another layer counts too.
 */
import type { ResolvedComposition, ResolvedLayer, ResolvedLayersScene } from '../composition/types.ts';
import { scenePlace, timingIn } from '../elements/shared/scene-tracks.ts';
import { resolveTrack } from '../time/track.ts';
import { resolvePattern } from '../time/pattern.ts';
import { copyKey } from './analyze.ts';
import { allHoldersOf } from './holders.ts';
import { union } from './math.ts';
import { LintCodes, type CopyPlace, type LintIssue, type MeasuredText } from './types.ts';

/** The letters of a caption stay readable up to here at 1080 px, measured on a phone-size screen. */
export const TEXT_WOBBLE_PX = 6;

interface Host {
  path: string;
  /** Frames of the document; the end is exclusive. */
  start: number;
  end: number;
  amount: { x: number; y: number; rotation: number; scale: number };
  pivot: { x: number; y: number };
}

export class TextWobbleLint {
  private readonly composition: ResolvedComposition;
  private readonly hosts = new Map<string, Host[]>();
  private readonly worst = new Map<string, { host: Host; reach: number; frame: number; text: string }>();
  /** Paths of the movers that some of the wobble reaches by a link: what to change is in the layer they follow. */
  private readonly linked = new Set<string>();

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
  }

  add(frame: number, texts: readonly MeasuredText[]): void {
    for (const { scene, layer, copy, lines, text } of texts) {
      const key = `${scene}/${layer}${copyKey({ copy })}`;
      if (!this.hosts.has(key)) this.hosts.set(key, layer === null ? [] : this.hostsOf(scene, layer, copy));
      const box = union(lines);
      if (!box) continue;
      const hosts = this.hosts.get(key)!.filter(({ start, end }) => frame >= start && frame < end);
      const reaches = hosts.map((host) => reachOf(host, box));
      // One group inside another: they add up, and the one that shakes the most is the one to change.
      const reach = reaches.reduce((sum, own) => sum + own, 0);
      const host = hosts[reaches.indexOf(Math.max(...reaches))];
      if (reach > TEXT_WOBBLE_PX && reach > (this.worst.get(key)?.reach ?? 0)) this.worst.set(key, { host, reach, frame, text });
    }
  }

  issues(): LintIssue[] {
    return [...this.worst.values()].map(({ host, reach, frame, text }) => ({
      severity: 'warning',
      code: LintCodes.textWobble,
      path: host.path,
      frame,
      message: `O texto «${text}» treme até ${reach.toFixed(1)} px para cada lado.`,
      expected: `até ${TEXT_WOBBLE_PX} px`,
      actual: `${reach.toFixed(1)} px`,
      hint: this.linked.has(host.path)
        ? 'O tremor chega por um vínculo: diminua o amount na camada seguida, ou o trecho to do vínculo.'
        : 'Diminua amount, ou ponha pivotX e pivotY no meio do texto: longe do ponto de giro, o mesmo ângulo anda mais.',
    }));
  }

  private hostsOf(i: number, j: number, copy?: CopyPlace): Host[] {
    const scene = this.composition.scenes[i];
    const layer = scene?.kind === 'layers' ? scene.layers[j] : undefined;
    if (scene?.kind !== 'layers' || !layer) return [];
    const pattern = copy && scene.layers[copy.layer];
    return allHoldersOf(scene, layer).filter(({ element }) => element.id === 'motion.move').map((host) => {
      const read = this.read(scene, `/scenes/${i}/layers/${scene.layers.indexOf(host)}/props`, host);
      return pattern && allHoldersOf(scene, host).includes(pattern) ? inCopy(read, scene, pattern, copy.index) : read;
    });
  }

  /**
   * How far a value of a layer wobbles to each side: its own wobble and what a link brings. Through a link it grows as
   * `to` is wider than `from` (the slope of a curve is left out), and never past half of `to`. Links make no circle.
   */
  private shake(scene: ResolvedLayersScene, layer: ResolvedLayer, prop: string, path: string): number {
    if (layer.props[prop] === undefined) return 0;
    const { track } = resolveTrack(layer.props[prop], timingIn(scenePlace(this.composition, scene), layer, prop));
    const own = track?.wobble?.amount ?? 0;
    if (track?.kind !== 'link' || !track.source) return own;
    const { source } = track;
    const target = scene.layers.find(({ id }) => id.toLowerCase() === source.of.toLowerCase());
    if (!target) return own;
    const [first, last] = track.points;
    const span = Math.abs(last.value - first.value);
    const reached = source.kind === 'other.value'
      ? this.shake(scene, target, source.prop, path)
      : this.shakeOfPoint(scene, target, source.at, layer);
    const brought = Math.min(span / 2, (reached * span) / Math.abs(last.frame - first.frame));
    if (brought > 0) this.linked.add(path);
    return own + brought;
  }

  /** The same for a point of another layer on the screen. What carries both shakes them together and changes nothing. */
  private shakeOfPoint(scene: ResolvedLayersScene, target: ResolvedLayer, [x, y]: readonly [number, number], viewer: ResolvedLayer): number {
    const shared = new Set(allHoldersOf(scene, viewer));
    return [target, ...allHoldersOf(scene, target)]
      .filter((layer) => layer.element.id === 'motion.move' && !shared.has(layer))
      .reduce((sum, layer) => sum + reachOf(this.read(scene, `/scenes/${this.composition.scenes.indexOf(scene)}/layers/${scene.layers.indexOf(layer)}/props`, layer), { left: x, right: x, top: y, bottom: y }), 0);
  }

  private read(scene: ResolvedLayersScene, path: string, host: ResolvedLayer): Host {
    const { props, startFrame, endFrame } = host;
    const amount = (prop: string) => this.shake(scene, host, prop, path);
    const pivot = (prop: string, middle: number) => (typeof props[prop] === 'number' ? props[prop] : middle);
    return {
      path,
      start: scene.startFrame + startFrame,
      end: scene.startFrame + endFrame,
      amount: { x: amount('x'), y: amount('y'), rotation: amount('rotation'), scale: amount('scale') },
      pivot: { x: pivot('pivotX', this.composition.width / 2), y: pivot('pivotY', this.composition.height / 2) },
    };
  }
}

/** How far the corner of a box farthest from the turning point goes. */
function reachOf({ amount: { x, y, rotation, scale }, pivot }: Host, box: { left: number; right: number; top: number; bottom: number }): number {
  const [dx, dy] = [Math.max(Math.abs(box.left - pivot.x), Math.abs(box.right - pivot.x)), Math.max(Math.abs(box.top - pivot.y), Math.abs(box.bottom - pivot.y))];
  return Math.sqrt(x * x + y * y) + Math.sqrt(dx * dx + dy * dy) * ((rotation * Math.PI) / 180 + scale);
}

/** What moves the text inside a copy of a motion.pattern: it turns around the same point of the drawing, where that copy has it. */
function inCopy({ path, amount, pivot }: Host, scene: ResolvedLayersScene, { props, startFrame, endFrame }: ResolvedLayer, index: number): Host {
  const { x, y, scale, rotation } = resolvePattern(props.rule).pattern!.copies[index];
  const turn = (rotation * Math.PI) / 180;
  const [dx, dy] = [(pivot.x - Number(props.anchorX)) * scale, (pivot.y - Number(props.anchorY)) * scale];
  return {
    path,
    start: scene.startFrame + startFrame,
    end: scene.startFrame + endFrame,
    amount: { ...amount, x: amount.x * scale, y: amount.y * scale },
    pivot: { x: x + dx * Math.cos(turn) - dy * Math.sin(turn), y: y + dx * Math.sin(turn) + dy * Math.cos(turn) },
  };
}
