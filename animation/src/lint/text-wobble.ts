/**
 * Text that a motion.move makes wobble too much to be read on a phone (docs/index.html#animacao-lint). A warning: a short
 * word may shake on purpose. Counted at the corner of the text farthest from the turning point, where an angle or a size
 * that wobbles goes farther than a displacement of the same number.
 */
import type { ResolvedComposition, ResolvedLayer, ResolvedLayersScene } from '../composition/types.ts';
import { resolveTrack, wordFrameFrom } from '../time/track.ts';
import { allHoldersOf } from './holders.ts';
import { union } from './math.ts';
import { LintCodes, type LintIssue, type MeasuredText } from './types.ts';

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

  constructor(composition: ResolvedComposition) {
    this.composition = composition;
  }

  add(frame: number, texts: readonly MeasuredText[]): void {
    for (const { scene, layer, lines, text } of texts) {
      const key = `${scene}/${layer}`;
      if (!this.hosts.has(key)) this.hosts.set(key, layer === null ? [] : this.hostsOf(scene, layer));
      const box = union(lines);
      if (!box) continue;
      const hosts = this.hosts.get(key)!.filter(({ start, end }) => frame >= start && frame < end);
      const reaches = hosts.map(({ amount: { x, y, rotation, scale }, pivot }) => {
        const [dx, dy] = [Math.max(Math.abs(box.left - pivot.x), Math.abs(box.right - pivot.x)), Math.max(Math.abs(box.top - pivot.y), Math.abs(box.bottom - pivot.y))];
        return Math.sqrt(x * x + y * y) + Math.sqrt(dx * dx + dy * dy) * ((rotation * Math.PI) / 180 + scale);
      });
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
      hint: 'Diminua amount, ou ponha pivotX e pivotY no meio do texto: longe do ponto de giro, o mesmo ângulo anda mais.',
    }));
  }

  private hostsOf(i: number, j: number): Host[] {
    const scene = this.composition.scenes[i];
    const layer = scene?.kind === 'layers' ? scene.layers[j] : undefined;
    if (scene?.kind !== 'layers' || !layer) return [];
    return allHoldersOf(scene, layer).filter(({ element }) => element.id === 'motion.move').map((host) => this.read(scene, `/scenes/${i}/layers/${scene.layers.indexOf(host)}/props`, host));
  }

  private read(scene: ResolvedLayersScene, path: string, { props, startFrame, endFrame }: ResolvedLayer): Host {
    const { words } = this.composition;
    const wordFrame = words ? wordFrameFrom(words, scene.startFrame + startFrame) : undefined;
    const amount = (prop: string) => (props[prop] === undefined ? 0 : resolveTrack(props[prop], { durationFrames: endFrame - startFrame, wordFrame, prop }).track?.wobble?.amount ?? 0);
    const place = (prop: string, middle: number) => (typeof props[prop] === 'number' ? props[prop] : middle);
    return {
      path,
      start: scene.startFrame + startFrame,
      end: scene.startFrame + endFrame,
      amount: { x: amount('x'), y: amount('y'), rotation: amount('rotation'), scale: amount('scale') },
      pivot: { x: place('pivotX', this.composition.width / 2), y: place('pivotY', this.composition.height / 2) },
    };
  }
}
