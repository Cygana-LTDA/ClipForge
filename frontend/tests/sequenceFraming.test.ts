import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { fitCurve } from '../../animation/src/time/curve.ts'
import { editingCurve, progress } from '../src/sequence/base/sequenceEasing.ts'
import { framedPicture, framingWindow, grabWindow, holdWindow, placePoint, regionBetween } from '../src/sequence/framing/sequenceFraming.ts'
import type { FramingWindow, SourceFraming } from '../src/sequence/framing/sequenceFraming.ts'
import { readFinishing } from '../src/sequence/base/sequenceFinishForm.ts'

type Case = { name: string; source: [number, number]; framing: SourceFraming; windows: (FramingWindow & { frame: number })[] }
const cases = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/source-framing.json', import.meta.url), 'utf8')) as Case[]

test('the browser frames the source exactly as the render plan', () => {
  assert.ok(cases.length > 0)
  for (const { name, source, framing, windows } of cases)
    for (const { frame, ...expected } of windows) {
      const actual = framingWindow(framing, frame, ...source)
      for (const key of ['left', 'top', 'width', 'height'] as const)
        assert.ok(Math.abs(actual[key] - expected[key]) < 1e-5, `${name}, quadro ${frame}, ${key}`)
    }
})

test('the drawing of a curve is the movement the preview of Edição makes', () => {
  for (const curve of ['linear', 'hold', 'ease-in', 'ease-out', 'ease-in-out', 'speed(0.2,0.6)', 'bezier(0.16,1,0.3,1)', 'elastic(2,0.1)']) {
    const drawn = editingCurve(curve)
    assert.ok(drawn.ok)
    for (let step = 1; step < 60; step++) assert.equal(fitCurve(drawn.curve, 60).at(step / 60), progress(curve, step / 60, 60), curve)
    assert.equal(drawn.curve.at(1), 1)
  }
  assert.equal(editingCurve('speed(0.2,)').ok, false)
})

test('a 9:16 window covers the canvas and a 9:8 one takes half of it', () => {
  assert.deepEqual(framedPicture(.5625, false), { width: 1080, height: 1920 })
  assert.deepEqual(framedPicture(1.125, false), { width: 1080, height: 960 })
  assert.deepEqual(framedPicture(1.125, true), { width: 2160, height: 1920 })
})

test('placing a point replaces the one on that frame and keeps the order and the curve', () => {
  const points = [{ frame: 0, x: .5, y: .5, curve: 'ease-out' }, { frame: 20, x: .7, y: .5, curve: 'linear' }]
  assert.deepEqual(placePoint(points, 8, .2, .4)[1], { frame: 8, x: .2, y: .4, curve: 'ease-out' })
  assert.deepEqual(placePoint(points, 20, .1, .4).map(point => point.x), [.5, .1])
})

test('the form sends the framing or the edges, never both', () => {
  const data = new FormData()
  for (const [key, value] of Object.entries({ fit: 'fill', background: 'black', blur: '0', finishKeys: '{}' })) data.set(key, value)
  const framing = cases[0].framing
  data.set('framing', JSON.stringify(framing))
  const moving = readFinishing('finish-video', 'a', data)
  assert.ok(moving.op === 'finish-video' && moving.settings)
  assert.deepEqual(moving.settings.framing, framing)
  assert.equal('crop' in moving.settings, false)
  data.delete('framing')
  data.set('left', '.1')
  // Repetition and tremble come from an agent: saving the form keeps them, unless the box is cleared.
  const live = { x: { wobble: { amount: 8, hz: 0.7, smooth: 0.8, seed: 11 }, frames: 90 } }
  data.set('live', JSON.stringify(live))
  const shaken = readFinishing('finish-video', 'a', data)
  assert.ok(shaken.op === 'finish-video')
  assert.deepEqual(shaken.settings?.live, live)
  data.delete('live')
  const edges = readFinishing('finish-video', 'a', data)
  assert.ok(edges.op === 'finish-video' && edges.settings)
  assert.deepEqual(edges.settings.crop, { left: .1, top: 0, right: 0, bottom: 0 })
  assert.equal('framing' in edges.settings, false)
})

test('the window is dragged from where it was held and stops with the picture', () => {
  const picture = { width: 1000, height: 500 }
  const window = { left: 200, top: 0, width: 200, height: 500 }
  // Held 50 pixels to the right of the centre: the centre stays 50 pixels behind the finger.
  const grip = grabWindow({ x: .35, y: .5 }, window, picture)
  assert.ok(Math.abs(grip.x + .05) < 1e-9 && grip.y === 0)
  assert.deepEqual(grabWindow({ x: .8, y: .5 }, window, picture), { x: 0, y: 0 })
  assert.deepEqual(holdWindow({ x: 1.4, y: .1 }, window, picture), { x: .9, y: .5 })
  assert.deepEqual(holdWindow({ x: .5, y: .5 }, window, picture), { x: .5, y: .5 })
})

test('a box drawn from any corner gives the numbers of the fields and never leaves the picture', () => {
  assert.deepEqual(regionBetween({ x: .8, y: .9 }, { x: .5, y: .25 }), { x: 50, y: 25, width: 30, height: 65 })
  assert.equal(regionBetween({ x: .5, y: .5 }, { x: .505, y: .9 }), null)
  for (let left = 0; left < 1; left += .0137) {
    const box = regionBetween({ x: left, y: 0 }, { x: 1, y: 1 })
    if (box) assert.ok(box.x / 100 + box.width / 100 <= 1 + 1e-9)
  }
})
