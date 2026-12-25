import assert from 'node:assert/strict'
import test from 'node:test'
import { SIMPLE_CURVES, fitCurve, parseCurve } from '../../animation/src/time/curve.ts'
import type { MotionCurve } from '../../animation/src/time/curve.ts'
import { curveHandles, curveOutline, curveView, moveHandle } from '../src/animation/curveHandles.ts'

function curve(text: string): MotionCurve {
  const parsed = parseCurve(text)
  assert.ok(parsed.ok, text)
  return parsed.curve
}
/** Drags a handle by a distance, as the screen does. */
function drag(text: string, index: number, u: number, value = 0) {
  const handle = curveHandles(curve(text))[index]
  return moveHandle(curve(text), index, { u: handle.u + u, value: handle.value + value })
}

test('a drag writes the text an agent would write', () => {
  assert.equal(drag('speed(0.2,0.6)', 0, -.1), 'speed(0.1,0.6)')
  assert.equal(drag('speed(0.2,0.6)', 1, .104), 'speed(0.2,0.7)')
  assert.equal(drag('bezier(0.16,1,0.3,1)', 0, .1, -.5), 'bezier(0.26,0.5,0.3,1)')
  assert.equal(drag('bezier(0.16,1,0.3,1)', 1, 0, .25), 'bezier(0.16,1,0.3,1.25)')
  assert.equal(drag('elastic(2,0.08)', 0, .4, .1), 'elastic(2,0.18)')
  assert.equal(drag('bounce(2,0.25)', 0, .4, .1), 'bounce(2,0.15)')
})

test('a handle stops at the limits of its curve and the text stays one the engine takes', () => {
  assert.equal(drag('speed(0.2,0.6)', 0, 2), 'speed(0.6,0.6)')
  assert.equal(drag('speed(0.2,0.6)', 1, -2), 'speed(0.2,0.2)')
  assert.equal(drag('speed(0.2,0.3333)', 0, .3), 'speed(0.3333,0.3333)')
  assert.equal(drag('bezier(0.16,1,0.3,1)', 0, -3, -9), 'bezier(0,-1,0.3,1)')
  for (const text of ['speed(0,1)', 'speed(1,1)', 'bezier(0,0,1,1)', 'elastic(4,0)', 'elastic(1,0.5)', 'bounce(1,0)', 'bounce(4,0.5)']) {
    for (const index of curveHandles(curve(text)).keys()) {
      for (const u of [-1, -.013, 0, .013, 1]) for (const value of [-3, -.013, 0, .013, 3]) assert.ok(parseCurve(drag(text, index, u, value)).ok)
    }
  }
})

test('a number that was not dragged keeps the way it was written', () => {
  assert.equal(drag('bezier(.16,1.0,.3333,1)', 0, 0), 'bezier(.16,1.0,.3333,1)')
  assert.equal(drag('bezier(.16,1.0,.3333,1)', 0, .1), 'bezier(0.26,1.0,.3333,1)')
  assert.equal(drag('bezier(.16,1.0,.3333,1)', 1, 0, -.004), 'bezier(.16,1.0,.3333,1)')
})

test('the handles of a hit are on the drawing, also when the stretch is too short to show it', () => {
  for (const text of ['elastic(2,0.3)', 'bounce(3,0.4)']) {
    for (const frames of [1, 2, 7, 40]) {
      const fitted = fitCurve(curve(text), frames)
      const [handle] = curveHandles(fitted)
      assert.ok(handle.u >= 0 && handle.u <= 1)
      if (frames === 40) assert.ok(Math.abs(fitted.at(handle.u) - handle.value) < 1e-9)
    }
  }
})

test('the drawing is the curve of the engine, with its corners and extremes, inside the view', () => {
  for (const text of [...SIMPLE_CURVES, 'speed(0.2,0.6)', 'bezier(0.4,-0.9,0.6,1.9)', 'elastic(3,0.5)', 'bounce(3,0.5)']) {
    const shape = curve(text)
    const points = curveOutline(shape)
    const view = curveView(shape)
    for (const { u, value } of points) {
      assert.equal(value, shape.at(u))
      assert.ok(value >= view.low && value <= view.high, text)
    }
    assert.equal(Math.max(...points.map(point => point.value)), shape.max)
    for (const { value } of curveHandles(shape)) assert.ok(value >= view.low && value <= view.high)
  }
})
