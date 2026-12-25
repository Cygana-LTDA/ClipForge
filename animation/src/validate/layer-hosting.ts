import { MAX_COPIES, resolvePattern } from '../time/pattern.ts';

/** One `layerRef` prop of a layers scene: the layer that names, the prop and the lowercase id it names. */
export interface LayerRefUse {
  path: string;
  target: string;
}

export interface HostingLayer {
  id: string;
  /** Element id. */
  element: string;
  version: number;
  startFrame: number;
  endFrame: number;
  refs: readonly LayerRefUse[];
  /** Pointer of the layer. */
  path?: string;
  /** Props as written, without the defaults. */
  props?: Record<string, unknown>;
}

/**
 * Grounds: elements whose component declares `surface`, so the scene takes its inks from them. Hosted, a ground stops
 * counting (runtime/composition.tsx) and the texts of the other layers would change color.
 */
export const GROUND_ELEMENTS: readonly string[] = ['texture.brand-ground'];
/** Hosts that refuse a ground. The older ones accept it, and a saved document may do it. */
export const GROUND_REFUSING_HOSTS: readonly string[] = ['motion.move', 'motion.path', 'map.route'];

/** The refs of those hosts that name a ground. Twin of AnimationLayerHosting.Grounds. */
export function hostedGrounds(layers: readonly HostingLayer[]): LayerRefUse[] {
  const grounds = new Set(layers.filter((layer) => GROUND_ELEMENTS.includes(layer.element)).map((layer) => layer.id));
  return layers.filter((layer) => GROUND_REFUSING_HOSTS.includes(layer.element)).flatMap((layer) => layer.refs.filter((ref) => grounds.has(ref.target)));
}

/**
 * What motion.move may squash on the beats of a bounce: icons, drawn as one thing. Squashed letters are hard to read, and a
 * drawing with parts, or with other layers inside, would come apart.
 */
export const SQUASH_ELEMENTS: readonly string[] = ['diagram.icon-draw', 'data.ghost-icon'];

/** Every `squash` that cannot be done, with what it lacks. Twin of AnimationLayerHosting.Squashes. */
export function wrongSquashes(layers: readonly HostingLayer[]): { path: string; lacks: string[] }[] {
  return layers.flatMap(({ element, path, props = {}, refs }) => {
    if (element !== 'motion.move' || typeof props.squash !== 'number' || props.squash <= 0) return [];
    const y = props.y as { points?: { curve?: unknown }[]; repeat?: unknown } | undefined;
    const content = layers.find((layer) => layer.id === refs[0]?.target)?.element;
    const lacks = [
      ...(refs.length > 1 ? ['content tenha uma camada só'] : []),
      ...(content !== undefined && !SQUASH_ELEMENTS.includes(content) ? [`content seja um ícone (${SQUASH_ELEMENTS.join(' ou ')})`] : []),
      ...(!Array.isArray(y?.points) || y.repeat !== undefined || !y.points.slice(0, -1).some((point) => typeof point?.curve === 'string' && point.curve.startsWith('bounce(')) ? ['y tenha um trecho com a curva bounce, sem repetição'] : []),
      ...(typeof props.pivotY !== 'number' ? ['pivotY fique na base do ícone'] : []),
    ];
    return lacks.length > 0 ? [{ path: `${path}/props/squash`, lacks }] : [];
  });
}

/**
 * What motion.pattern may repeat, at any depth. A copy plays in another time and has the ids of the others: what says the
 * narration (captions), what plays a file and a drawing that points to a part of itself by id are out.
 */
export const REPEATABLE_ELEMENTS: readonly string[] = [
  'basic.block', 'basic.text', 'data.ghost-icon', 'data.pagination-dots', 'data.progress-ring', 'data.stat-card', 'diagram.arrow',
  'diagram.bit-boxes', 'diagram.curved-arrow', 'diagram.icon-draw', 'diagram.line-draw', 'label.chip', 'label.speed-badge',
  'media.image', 'motion.move', 'text.number-badge', 'text.pill',
];

export interface WrongPattern {
  code: 'pattern.content' | 'pattern.time' | 'pattern.count';
  path: string;
  message: string;
}

/** What only the scene tells about a pattern. Twin of AnimationLayerHosting.WrongPatterns. */
export function wrongPatterns(layers: readonly HostingLayer[]): WrongPattern[] {
  let copies = 0;
  return layers.flatMap(({ element, path, refs, props }): WrongPattern[] => {
    if (element !== 'motion.pattern') return [];
    const wrong: WrongPattern[] = [];
    const inside = new Set<HostingLayer>();
    const pending = layers.filter(({ id }) => id === refs[0]?.target);
    while (pending.length > 0) {
      const layer = pending.pop()!;
      if (inside.has(layer)) continue;
      inside.add(layer);
      pending.push(...layers.filter(({ id }) => layer.refs.some(({ target }) => target === id)));
    }
    // In the order of the scene, whatever the way to each one.
    const refused = layers.find((layer) => inside.has(layer) && !REPEATABLE_ELEMENTS.includes(layer.element));
    if (refused) wrong.push({ code: 'pattern.content', path: refs[0].path, message: `${refused.element} não pode ser repetido. O que pode: ${REPEATABLE_ELEMENTS.join(', ')}.` });

    const { pattern } = resolvePattern(props?.rule);
    if (!pattern) return wrong;
    copies += pattern.copies.length;
    if (copies > MAX_COPIES) wrong.push({ code: 'pattern.count', path: `${path}/props/rule/count`, message: `A cena passa de ${MAX_COPIES} cópias, somando os padrões dela (${copies}).` });
    const content = layers.find(({ id }) => id === refs[0]?.target);
    if (!content) return wrong;
    const frames = content.endFrame - content.startFrame;
    const latest = Math.max(...pattern.copies.map(({ delay, hidden }) => (hidden ? 0 : delay)));
    const end = pattern.cycle && pattern.cycle.from + pattern.cycle.frames;
    if (end !== undefined && end > frames) {
      wrong.push({ code: 'pattern.time', path: `${path}/props/rule/time/cycle`, message: `A volta usa a camada que se repete até o quadro ${end}, e ela dura só ${frames}.` });
    } else if (end === undefined && latest >= frames) {
      wrong.push({ code: 'pattern.time', path: `${path}/props/rule`, message: `A última cópia atrasa ${latest} quadros, e a camada que se repete dura ${frames}: diminua o atraso ou aumente a duração dela.` });
    }
    return wrong;
  });
}

/** Hosts that draw several layers as one. By version: the ones that hold a single layer keep accepting what they did. */
const isGroup = ({ element, version }: HostingLayer) => element === 'motion.pattern' || (element === 'motion.move' && version >= 3);

export interface WrongMember {
  ref: LayerRefUse;
  kind: 'interval' | 'owner';
  child: HostingLayer;
  host: HostingLayer;
}

/**
 * What a layer inside a group cannot do, at any depth. Outside the time of its host a layer is loose again, in its own place:
 * it would jump out of the group when it enters or leaves. With two hosts it would be drawn twice. The second owner is the one
 * reported. Twin of AnimationLayerHosting.WrongMembers.
 */
export function wrongMembers(layers: readonly HostingLayer[]): WrongMember[] {
  const byId = new Map(layers.map((layer) => [layer.id, layer]));
  const inGroup = new Set<HostingLayer>();
  const pending = layers.filter(isGroup);
  while (pending.length > 0) {
    const host = pending.pop()!;
    if (inGroup.has(host)) continue;
    inGroup.add(host);
    for (const { target } of host.refs) if (byId.has(target)) pending.push(byId.get(target)!);
  }
  const members = new Set([...inGroup].flatMap(({ refs }) => refs.map(({ target }) => target)));
  const owners = new Map<string, HostingLayer>();
  return layers.flatMap((host) =>
    host.refs.flatMap((ref): WrongMember[] => {
      const child = byId.get(ref.target);
      if (!child || !members.has(ref.target)) return [];
      const owner = owners.get(ref.target);
      owners.set(ref.target, owner ?? host);
      // The queue of a motion.path may name a layer again: it walks twice.
      if (owner && (owner !== host || isGroup(host))) return [{ ref, kind: 'owner', child, host: owner }];
      return child.startFrame < host.startFrame || child.endFrame > host.endFrame ? [{ ref, kind: 'interval', child, host }] : [];
    }),
  );
}

/**
 * The refs that close a circle of layers on screen at the same frame, where each one would be drawn inside the other
 * and none on the frame (docs/index.html#animacao-validacao). The same circle at different times is a valid document: a
 * layer is hosted only while its host is on screen. Each circle is reported at its first layer. Twin of
 * AnimationLayerHosting in ClipForge.Core.
 */
export function hostingCycles(layers: readonly HostingLayer[]): LayerRefUse[] {
  const cycles = new Set<LayerRefUse>();
  // The set of layers on screen only grows at the start of one of them.
  for (const frame of new Set(layers.map((layer) => layer.startFrame))) {
    const visible = layers.map((layer) => layer.startFrame <= frame && frame < layer.endFrame);
    const indexOf = (id: string) => layers.findIndex((layer, index) => visible[index] && layer.id === id);
    layers.forEach((layer, first) => {
      if (!visible[first]) return;
      for (const ref of layer.refs) {
        const reached = new Set<number>();
        const pending = [indexOf(ref.target)];
        while (pending.length > 0) {
          const next = pending.pop()!;
          // A lower index means the circle has an earlier layer, which reports it.
          if (next < first || reached.has(next)) continue;
          reached.add(next);
          if (next !== first) pending.push(...layers[next].refs.map((inner) => indexOf(inner.target)));
        }
        if (reached.has(first)) cycles.add(ref);
      }
    });
  }
  return [...cycles];
}
