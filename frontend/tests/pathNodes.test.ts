import assert from 'node:assert/strict'
import test from 'node:test'
import { distance, pathAt, pathHandles, resolvePath } from '../../animation/src/time/path.ts'
import { aligned, closedPath, moved, nodeAdded, nodeRemoved, nodesOf, pulled, viewOf, withKind } from '../src/animation/pathNodes.ts'

const path = { nodes: [{ x: 150, y: 980 }, { id: 'curva', x: 480, y: 620 }, { x: 820, y: 980, corner: true }, { x: 900, y: 1400, in: [-120, -90] }] }
const read = (input: unknown) => {
  const { path: line, issues } = resolvePath(input)
  assert.deepEqual(issues, [])
  return line!
}
/** The farthest the two lines get from each other, at the same share of the way. */
const apart = (a: unknown, b: unknown) => {
  const [one, two] = [read(a), read(b)]
  return Math.max(...Array.from({ length: 201 }, (_, i) => distance(pathAt(one, one.total * i / 200), pathAt(two, two.total * i / 200))))
}

test('the handles shown are the ones that draw the line', () => {
  const free = { nodes: nodesOf(path).map((node, i) => {
    const { in: a, out: b } = pathHandles(path)![i]
    const { corner: _, ...rest } = node
    return { ...rest, ...(a && { in: [a.x, a.y] }), ...(b && { out: [b.x, b.y] }) }
  }) }
  assert.deepEqual(read(free).points, read(path).points)
  assert.equal(pathHandles(path)![0].in, undefined)
  assert.equal(pathHandles({ nodes: [{ x: 1, y: 1 }] }), null)
})

test('a node goes by whole pixels and takes only its own numbers', () => {
  const next = moved(path, 1, { x: 10.4, y: -3.6 })
  assert.equal(JSON.stringify(next.nodes), JSON.stringify([path.nodes[0], { id: 'curva', x: 490, y: 616 }, ...path.nodes.slice(2)]))
  const all = nodesOf(moved(path, null, { x: 5, y: 5 }))
  assert.deepEqual(all.map(({ x, y }) => [x, y]), [[155, 985], [485, 625], [825, 985], [905, 1405]])
  assert.deepEqual(all[3].in, [-120, -90])
})

test('a new node leaves the line where it was, and after the end the line grows', () => {
  for (const line of [path, closedPath(path, true)]) for (let i = 0; i < 3; i++) {
    const next = nodeAdded(line, i)!
    assert.equal(nodesOf(next).length, 5)
    assert.ok(apart(line, next) < 1, `trecho ${i}: ${apart(line, next)}`)
  }
  assert.deepEqual(nodesOf(nodeAdded(path, 3)!)[4], { x: 940, y: 1610 })
  assert.equal(nodesOf(nodeAdded(closedPath(path, true), 3)!).length, 5)
})

test('a handle turns the other side with it only while they are together', () => {
  const handles = pathHandles(path)![1]
  assert.equal(aligned(handles), true)
  const both = pulled(path, 1, 'out', { x: 0, y: 100 }, handles, true)
  const after = pathHandles(both)![1]
  assert.equal(aligned(after), true)
  assert.ok(Math.abs(distance(after.in!, { x: 0, y: 0 }) - distance(handles.in!, { x: 0, y: 0 })) < .1)
  assert.deepEqual(nodesOf(pulled(path, 1, 'out', { x: 0, y: 100 }, handles, false))[1], { id: 'curva', x: 480, y: 620, out: [0, 100] })
})

test('a node becomes a corner, free or automatic, and automatic writes nothing', () => {
  const corner = withKind(path, 1, 'corner')
  assert.deepEqual(nodesOf(corner)[1], { id: 'curva', x: 480, y: 620, corner: true })
  assert.deepEqual(withKind(corner, 1, 'auto'), path)
  assert.ok(apart(withKind(corner, 1, 'free'), path) < .5)
})

test('without its node a point of the progress keeps its place as a number', () => {
  const props = { path, progress: { points: [{ frame: 0, value: 0 }, { frame: 40, node: 'curva', curve: 'ease-out' }] }, line: 'stay' }
  const next = nodeRemoved(props, 'path', 'progress', 1)
  const share = read(path).nodes[1].length / read(path).total
  const point = (next.progress as { points: { frame: number; value: number; curve: string }[] }).points[1]
  assert.deepEqual({ ...point, value: 0 }, { frame: 40, value: 0, curve: 'ease-out' })
  assert.ok(Math.abs(point.value - share) < .0001)
  assert.equal(nodesOf(next.path as never).length, 3)
  assert.equal(nodeRemoved(props, 'path', 'progress', 0).progress, props.progress)
})

test('the picture opens up for a node outside of the screen, in the same proportion', () => {
  const size = { width: 1080, height: 1920 }
  assert.equal(viewOf(size, path, read(path)), null)
  const out = moved(path, 0, { x: -550, y: 0 })
  const view = viewOf(size, out, read(out))!
  assert.ok(view.x < -400 && view.x + view.width > 1080 && view.y < 0 && view.y + view.height > 1920)
  assert.ok(Math.abs(view.width / view.height - 1080 / 1920) < 1e-9)
})
