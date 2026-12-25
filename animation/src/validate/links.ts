/**
 * The links to another layer (time/link.ts) of a layers scene: what they name, and circles. Where a layer is depends on the
 * layers that carry it, so links and hosting make one graph (docs/index.html#animacao-vinculo). Twin of AnimationLinks in
 * ClipForge.Core.
 */
import type { OtherSource } from '../time/link.ts';
import type { HostingLayer } from './layer-hosting.ts';

export interface LinkUse {
  /** Pointer of the value. */
  path: string;
  /** Pointer of the layer it is in. */
  owner: string;
  source: OtherSource;
}

/** What says where each of these puts the layers it carries. Another host draws them in a place the document does not tell. */
export const CARRIERS: Readonly<Record<string, readonly string[]>> = {
  'motion.move': ['x', 'y', 'scale', 'rotation'],
  'motion.path': ['progress'],
  'map.route': ['progress'],
};

export interface WrongLink {
  code: 'track.link' | 'track.link_circle';
  path: string;
  message: string;
}

/** `siblings`: every layer of the scene, good or not. `tracksOf`: animated values at the top of the props of an element. */
export function wrongLinks(uses: readonly LinkUse[], layers: readonly HostingLayer[], siblings: ReadonlySet<string>, tracksOf: (layer: HostingLayer) => readonly string[]): WrongLink[] {
  const byId = new Map(layers.map((layer) => [layer.id, layer]));
  const wrong: WrongLink[] = [];
  /** Values, as pointers, that a link depends on. */
  const needs = new Map<string, string[]>();
  for (const { path, owner, source } of uses) {
    const id = source.of.toLowerCase();
    const [target, viewer] = [byId.get(id), layers.find((layer) => layer.path === owner)];
    const report = (key: string, message: string) => void wrong.push({ code: 'track.link', path: `${path}/${key}`, message });
    if (id === viewer?.id || !siblings.has(id)) {
      report('of', `"${source.of}" não é o id de outra camada desta cena.`);
      continue;
    }
    // The error of that layer explains it.
    if (!target || !viewer) continue;
    if (source.kind === 'other.value') {
      const names = tracksOf(target);
      if (names.includes(source.prop)) needs.set(path, [`${target.path}/props/${source.prop}`]);
      else report('prop', `"${source.prop}" não é um valor animado de ${target.element}. ${names.length > 0 ? `Os que existem: ${names.join(', ')}.` : 'Ele não tem nenhum.'}`);
      continue;
    }
    const own = [...(target.element === 'motion.move' ? [{ host: target, child: target }] : []), ...carriers(layers, target)];
    const theirs = carriers(layers, viewer);
    // What carries both changes nothing between them. In a queue each layer has its own place.
    const same = (one: Carrier, other: Carrier) => one.host === other.host && (one.host.element === 'motion.move' || one.child === other.child);
    const between = [...own.filter((one) => !theirs.some((other) => same(one, other))), ...theirs.filter((one) => !own.some((other) => same(one, other)))];
    const unknown = between.find(({ host }) => !Object.hasOwn(CARRIERS, host.element));
    if (unknown) report('of', `Não dá para saber onde está uma camada desenhada dentro de ${unknown.host.element}. Siga a camada que o leva, ou tire a camada de lá.`);
    else needs.set(path, between.flatMap(({ host }) => CARRIERS[host.element].map((prop) => `${host.path}/props/${prop}`)));
  }
  for (const { path } of uses) {
    const reached = new Set<string>();
    const pending = [...(needs.get(path) ?? [])];
    while (pending.length > 0) {
      const next = pending.pop()!;
      if (reached.has(next)) continue;
      reached.add(next);
      pending.push(...(needs.get(next) ?? []));
    }
    if (reached.has(path)) wrong.push({ code: 'track.link_circle', path: `${path}/of`, message: 'Este valor acaba dependendo dele mesmo: o que ele segue, ou quem leva essa camada, segue ele de volta.' });
  }
  return wrong;
}

interface Carrier {
  host: HostingLayer;
  child: HostingLayer;
}

/** Everything that carries a layer at some time, from the inside out. */
function carriers(layers: readonly HostingLayer[], layer: HostingLayer): Carrier[] {
  const found: Carrier[] = [];
  const pending = [layer];
  for (let child = pending.shift(); child; child = pending.shift()) {
    for (const host of layers) {
      if (!host.refs.some(({ target }) => target === child!.id) || found.some((carrier) => carrier.host === host && carrier.child === child)) continue;
      found.push({ host, child });
      pending.push(host);
    }
  }
  return found;
}
