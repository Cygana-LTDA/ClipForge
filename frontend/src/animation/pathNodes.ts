import { MAX_PATH_COORDINATE, nodeShare, pathHandles, resolvePath } from '../../../animation/src/time/path.ts'
import type { MotionPath, PathPoint } from '../../../animation/src/time/path.ts'
import { asArr, asObj } from './documentModel.ts'
import type { Obj } from './documentModel.ts'
import type { StageView } from './layerClock.ts'

/**
 * Changes to the nodes of a path, as they are written in the document (animation/src/time/path.ts). The line and the
 * handles are always the ones the engine gives; here only the numbers of the nodes change.
 */

export type Side = 'in' | 'out'
export type Handles = { in?: PathPoint; out?: PathPoint }
/** auto: from the neighbours. corner: none. free: written in the node. */
export type NodeKind = 'auto' | 'corner' | 'free'

const within = (value: number) => Math.max(-MAX_PATH_COORDINATE, Math.min(MAX_PATH_COORDINATE, value))
/** A drag goes by whole pixels; what is computed to keep a shape needs a little more. */
const whole = (value: number) => within(Math.round(value)) + 0
const fine = (value: number) => within(Math.round(value * 10) / 10) + 0

export const nodesOf = (path: Obj) => asArr(path.nodes).map(asObj)
export const placeOf = ({ x, y }: Obj): PathPoint | null => (typeof x === 'number' && typeof y === 'number' ? { x, y } : null)
export const kindOf = (node: Obj): NodeKind => (node.corner === true ? 'corner' : 'in' in node || 'out' in node ? 'free' : 'auto')

const put = (path: Obj, index: number, node: Obj): Obj => ({ ...path, nodes: asArr(path.nodes).map((old, at) => (at === index ? node : old)) })
const pair = (handle: PathPoint, round = whole) => [round(handle.x), round(handle.y)]

/** `index` null takes the whole path. The handles are relative to the node, so they go along. */
export function moved(path: Obj, index: number | null, by: PathPoint): Obj {
  return { ...path, nodes: asArr(path.nodes).map((raw, at) => {
    const node = asObj(raw)
    const place = placeOf(node)
    return place && (index === null || index === at) ? { ...node, x: whole(place.x + by.x), y: whole(place.y + by.y) } : raw
  }) }
}

/** The two sides in one line: the path passes the node without a corner. */
export function aligned({ in: a, out: b }: Handles): boolean {
  if (!a || !b) return false
  const lengths = Math.sqrt((a.x * a.x + a.y * a.y) * (b.x * b.x + b.y * b.y))
  return lengths > 0 && Math.abs(a.x * b.y - a.y * b.x) <= lengths * .03 && a.x * b.x + a.y * b.y < 0
}

/** `from`: the handles when it was taken. With `together` the other side turns too, and keeps its length. */
export function pulled(path: Obj, index: number, side: Side, to: PathPoint, from: Handles, together: boolean): Obj {
  const { corner: _, ...node } = asObj(asArr(path.nodes)[index])
  const next: Obj = { ...node, [side]: pair(to) }
  const other = side === 'in' ? 'out' : 'in'
  const back = from[other]
  const size = Math.sqrt(to.x * to.x + to.y * to.y)
  if (together && back && size > 0) {
    const share = -Math.sqrt(back.x * back.x + back.y * back.y) / size
    next[other] = pair({ x: to.x * share, y: to.y * share }, fine)
  }
  return put(path, index, next)
}

/** From a corner or an automatic node, `free` begins with the handles the neighbours give. */
export function withKind(path: Obj, index: number, kind: NodeKind): Obj {
  const { corner: _, in: __, out: ___, ...bare } = asObj(asArr(path.nodes)[index])
  const auto = put(path, index, bare)
  if (kind === 'auto') return auto
  if (kind === 'corner') return put(path, index, { ...bare, corner: true })
  const handles = pathHandles(auto)?.[index]
  return handles ? put(path, index, { ...bare, ...written(handles) }) : path
}

const written = (handles: Handles): Obj => ({ ...(handles.in && { in: pair(handles.in, fine) }), ...(handles.out && { out: pair(handles.out, fine) }) })
const middle = (a: PathPoint, b: PathPoint): PathPoint => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 })
const minus = (a: PathPoint, b: PathPoint): PathPoint => ({ x: a.x - b.x, y: a.y - b.y })
const plus = (a: PathPoint, b: PathPoint): PathPoint => ({ x: a.x + b.x, y: a.y + b.y })

/**
 * A node in the middle of the stretch after `index`, and the line stays the same (De Casteljau): the two around it get
 * their handles written, or the new neighbour would change them. After the end of an open path, the line grows.
 */
export function nodeAdded(path: Obj, index: number): Obj | null {
  const handles = pathHandles(path)
  if (!handles) return null
  const list = nodesOf(path)
  const next = (index + 1) % list.length
  const [a, b] = [placeOf(list[index])!, placeOf(list[next])!]
  const out = handles[index].out
  if (!out) {
    const before = placeOf(list[index - 1])!
    const end = plus(a, { x: (a.x - before.x) / 2, y: (a.y - before.y) / 2 })
    return { ...path, nodes: [...asArr(path.nodes), { x: whole(end.x), y: whole(end.y) }] }
  }
  const [c1, c2] = [plus(a, out), plus(b, handles[next].in!)]
  const [p, q, r] = [middle(a, c1), middle(c1, c2), middle(c2, b)]
  const [left, right] = [middle(p, q), middle(q, r)]
  const at = middle(left, right)
  const place = { x: whole(at.x), y: whole(at.y) }
  const keep = (node: Obj, change: Handles) => (node.corner === true ? node : { ...node, ...written(change) })
  const nodes = [...asArr(path.nodes)]
  nodes[index] = keep(list[index], { ...handles[index], out: minus(p, a) })
  nodes[next] = keep(list[next], { ...handles[next], in: minus(r, b) })
  nodes.splice(index + 1, 0, { ...place, ...written({ in: minus(left, place), out: minus(right, place) }) })
  return { ...path, nodes }
}

/** The shape changes. A point of the progress held by the node keeps the place it had, now as a number. */
export function nodeRemoved(props: Obj, name: string, along: string | undefined, index: number): Obj {
  const path = asObj(props[name])
  const id = asObj(asArr(path.nodes)[index]).id
  const next: Obj = { ...props, [name]: { ...path, nodes: asArr(path.nodes).filter((_, at) => at !== index) } }
  const track = along === undefined ? undefined : asObj(props[along])
  const line = resolvePath(path).path
  if (!line || typeof id !== 'string' || !track || !Array.isArray(track.points)) return next
  const share = Number((nodeShare(line, id) ?? 0).toFixed(4))
  const free = track.points.map(raw => {
    const point = asObj(raw)
    return point.node !== id ? raw : Object.fromEntries(Object.entries(point).map(([key, value]) => (key === 'node' ? ['value', share] : [key, value])))
  })
  return { ...next, [along!]: { ...track, points: free } }
}

export function closedPath(path: Obj, closed: boolean): Obj {
  const { closed: _, ...rest } = path
  return closed ? { closed: true, ...rest } : rest
}

/** null while everything is on the screen; otherwise the screen and what is outside of it, in the proportion of the screen. */
export function viewOf({ width, height }: { width: number; height: number }, path: Obj, line: MotionPath | null): StageView | null {
  const places = [...nodesOf(path).flatMap(node => placeOf(node) ?? []), ...(line?.points ?? [])]
  let [left, top, right, bottom] = [0, 0, width, height]
  for (const { x, y } of places) [left, top, right, bottom] = [Math.min(left, x), Math.min(top, y), Math.max(right, x), Math.max(bottom, y)]
  if (left === 0 && top === 0 && right === width && bottom === height) return null
  const scale = Math.max((right - left) / width, (bottom - top) / height) * 1.08
  const [w, h] = [width * scale, height * scale]
  return { x: (left + right - w) / 2, y: (top + bottom - h) / 2, width: w, height: h }
}
