import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { framedPicture, framingWindow, placePoint } from '../src/sequenceFraming.ts'
import type { FramingWindow, SourceFraming } from '../src/sequenceFraming.ts'
import { readFinishing } from '../src/sequenceFinishForm.ts'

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
  const edges = readFinishing('finish-video', 'a', data)
  assert.ok(edges.op === 'finish-video' && edges.settings)
  assert.deepEqual(edges.settings.crop, { left: .1, top: 0, right: 0, bottom: 0 })
  assert.equal('framing' in edges.settings, false)
})
