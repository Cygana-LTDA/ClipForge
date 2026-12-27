import assert from 'node:assert/strict'
import test from 'node:test'
import { parseCurve } from '../../animation/src/time/curve.ts'
import { changeCurve, curveKind, curveNames, curveNumbers, curveOfKind, readCurve, shapedKinds } from '../src/shared/sequenceCurves.ts'

const announced = ['bezier(x1,y1,x2,y2)', 'speed(a,b)', 'elastic(n,força)', 'bounce(n,altura)']

test('every curve with numbers starts as one the API takes, with a name and a field for each number', () => {
  assert.deepEqual(shapedKinds(announced), ['bezier', 'speed', 'elastic', 'bounce'])
  for (const kind of shapedKinds(announced)) {
    const curve = curveOfKind(kind)
    assert.ok(parseCurve(curve).ok, curve)
    assert.ok(curveNames[kind])
    assert.equal(curveNumbers[kind].length, readCurve(curve).length)
  }
  // A shape announced by a newer API stays out of the list until it has fields.
  assert.deepEqual(shapedKinds(['spring(n,s)']), [])
})

test('changing one number keeps the others and what is still being typed', () => {
  assert.equal(changeCurve('bezier(0.16,1,0.3,1)', 1, '-0.5'), 'bezier(0.16,-0.5,0.3,1)')
  const typing = changeCurve('speed(0.2,0.6)', 0, '')
  assert.deepEqual([typing, readCurve(typing), curveKind(typing)], ['speed(,0.6)', ['', '0.6'], 'speed'])
  assert.deepEqual(readCurve('ease-in'), [])
  assert.equal(curveOfKind('ease-in'), 'ease-in')
})
