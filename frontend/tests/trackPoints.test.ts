import assert from 'node:assert/strict'
import test from 'node:test'
import { resolveTrack, trackAt } from '../../animation/src/time/track.ts'
import type { Track } from '../../animation/src/time/track.ts'
import { layerClock, layerFrame, readTrack } from '../src/animation/layerClock.ts'
import { graphView, movementFrom, onGrid, pointAdded, pointAtFrame, pointAtValue, releaseNode, releaseWord, valueStep } from '../src/animation/trackPoints.ts'

const words = [{ index: 0, startFrame: 4 }, { index: 1, startFrame: 30 }]
const points = [
  { frame: 0, value: -300, curve: 'speed(.2,0.6)' },
  { word: 1, value: 0, curve: 'ease-out' },
  { from: 'end', frame: 9, value: 40 },
]
const timing = { durationFrames: 90, wordFrame: (word: number) => words.find(item => item.index === word)?.startFrame }
const read = (written: unknown) => {
  const { track, issues } = resolveTrack({ points: written }, timing)
  assert.deepEqual(issues, [])
  assert.ok(track?.kind === 'points')
  return track
}
const frames = read(points).points.map(point => point.frame)

test('a point is dragged in time by whole frames, between its neighbours, in the way it was written', () => {
  assert.deepEqual(frames, [0, 30, 80])
  assert.deepEqual(pointAtFrame(points, frames, 0, 12.4, 89)[0], { frame: 12, value: -300, curve: 'speed(.2,0.6)' })
  assert.deepEqual(pointAtFrame(points, frames, 0, 70, 89)[0], { frame: 29, value: -300, curve: 'speed(.2,0.6)' })
  assert.deepEqual(pointAtFrame(points, frames, 2, 84, 89)[2], { from: 'end', frame: 5, value: 40 })
  assert.deepEqual(pointAtFrame(points, frames, 2, 500, 89)[2], { from: 'end', frame: 0, value: 40 })
})

test('a point held by a word only becomes a frame when it is asked for', () => {
  assert.deepEqual(pointAtFrame(points, frames, 1, 50, 89), points)
  assert.deepEqual(pointAtValue(points, 1, 5)[1], { word: 1, value: 5, curve: 'ease-out' })
  const free = releaseWord(points, 1, frames[1])
  assert.equal(JSON.stringify(free[1]), '{"frame":30,"value":0,"curve":"ease-out"}')
  const places = (written: unknown) => read(written).points.map(({ frame, value }) => [frame, value])
  assert.deepEqual(places(free), places(points))
})

test('a point held by a node keeps the node until it is asked for', () => {
  const held = [{ frame: 0, node: 'ponte', curve: 'linear' }]
  assert.deepEqual(pointAtValue(held, 0, .7), held)
  assert.equal(JSON.stringify(releaseNode(held, 0, .5)[0]), '{"frame":0,"value":0.5,"curve":"linear"}')
})

test('a new point falls on its place in time, with the curve of the stretch it is in', () => {
  const middle = pointAdded(points, frames, 15, -120)
  assert.equal(middle.index, 1)
  assert.deepEqual(middle.points[1], { frame: 15, value: -120, curve: 'speed(.2,0.6)' })
  assert.deepEqual(pointAdded(points, frames, 88, 1).points[3], { frame: 88, value: 1 })
  read(middle.points)
})

test('a fixed value begins to move with one point, which changes nothing yet', () => {
  const track = movementFrom({ value: 7, wobble: { amount: 1, hz: 1, smooth: 1, seed: 7 } }, 7, 20)
  assert.deepEqual(track, { points: [{ frame: 20, value: 7 }], wobble: { amount: 1, hz: 1, smooth: 1, seed: 7 } })
  assert.equal(trackAt(read(track.points), 60), 7)
})

test('the grid of a drag fits what is in sight and leaves no noise in the number', () => {
  assert.deepEqual([valueStep(420), valueStep(1.4), valueStep(.2), valueStep(20), valueStep(0)], [1, .01, .01, .1, .01])
  assert.equal(onGrid(.1 + .2, .01), .3)
  assert.equal(onGrid(-.004, .01) + 0, 0)
})

test('the graph shows every point with room around it, inside what the property and the layer take', () => {
  const view = graphView(read(points), frames, null, 89, { min: -3840, max: 3840 })
  assert.ok(view.low < -300 && view.high > 40 && view.last === 89)
  assert.deepEqual(graphView({ kind: 'fixed', value: 1 } as Track, [0], null, 600, { min: 0, max: 1 }), { first: 0, last: 11, low: .5, high: 1 })
})

test('the clock of a layer reads words and nodes as the engine does', () => {
  const scene = { id: 's' }
  const layer = { startFrame: 10, endFrame: 100, props: { path: { nodes: [{ x: 0, y: 0 }, { id: 'meio', x: 100, y: 0 }, { x: 400, y: 0 }] } } }
  const composition = { scenes: [{ id: 's', startFrame: 50 }], words: [{ index: 3, startFrame: 80 }] }
  const clock = layerClock(scene, layer, { composition: composition as never, frame: 75, onSeek() {} })
  assert.equal(layerFrame(clock), 15)
  const track = readTrack({ points: [{ frame: 0, value: 0 }, { word: 3, node: 'meio' }] }, clock)
  assert.deepEqual(track?.kind === 'points' && track.points.map(({ frame, value }) => [frame, value]), [[0, 0], [20, .25]])
  // Without the narration a word has no frame, and that is not an error of the document.
  assert.equal(readTrack({ points: [{ word: 3, value: 1 }] }, layerClock(scene, layer, { composition: null, frame: 0, onSeek() {} })), null)
})
