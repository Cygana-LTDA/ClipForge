/** One `layerRef` prop of a layers scene: the layer that names, the prop and the lowercase id it names. */
export interface LayerRefUse {
  path: string;
  target: string;
}

export interface HostingLayer {
  id: string;
  /** Element id. */
  element: string;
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
      ...(content !== undefined && !SQUASH_ELEMENTS.includes(content) ? [`content seja um ícone (${SQUASH_ELEMENTS.join(' ou ')})`] : []),
      ...(!Array.isArray(y?.points) || y.repeat !== undefined || !y.points.slice(0, -1).some((point) => typeof point?.curve === 'string' && point.curve.startsWith('bounce(')) ? ['y tenha um trecho com a curva bounce, sem repetição'] : []),
      ...(typeof props.pivotY !== 'number' ? ['pivotY fique na base do ícone'] : []),
    ];
    return lacks.length > 0 ? [{ path: `${path}/props/squash`, lacks }] : [];
  });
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
