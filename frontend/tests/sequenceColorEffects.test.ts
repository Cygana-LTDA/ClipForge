import assert from 'node:assert/strict'
import { test } from 'node:test'
import { applyStyle, effectFrom, effectLayer, effectSpecs, gradeParts, gradeText, gradeToSave, missingEffects, putEffect, setValue, styleOf } from '../src/color/sequenceColor.ts'
import type { ColorCapabilities, Grade } from '../src/color/sequenceColor.ts'

const spec = (min: number, max: number, standard: number, unit = '%') => ({ default: standard, min, max, unit })
const type = { values: {}, curves: {}, options: {}, grids: {}, first: false, takesStrength: true }
const known = { version: 1, mathVersion: 1, maxLayers: 16, types: { adjust: type, log: { ...type, first: true } },
  halation: { values: { hue: spec(0, 360, 50, 'degrees'), strength: spec(0, 100, 35), novo: spec(0, 1, 0) } }, grain: { values: { amount: spec(0, 100, 25) } } } as unknown as ColorCapabilities
const grade = (more: Partial<Grade> = {}): Grade => ({ version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust' }], ...more })

test('an effect is a colour to save also without layers, and off is not the same as absent', () => {
  assert.equal(gradeToSave(grade()), null)
  assert.deepEqual(gradeToSave(grade({ grain: { enabled: false } })), { version: 1, mathVersion: 1, layers: [], grain: { enabled: false } })
  assert.notEqual(gradeText(grade({ grain: { enabled: false } })), gradeText(grade()))
  // The server says the default and may write in another order.
  assert.equal(gradeText(grade({ halation: { values: { size: 1, hue: 2 } } })), gradeText(grade({ halation: { enabled: true, values: { hue: 2, size: 1 } } })))
  assert.deepEqual(putEffect(grade({ grain: {} }), 'grain', undefined), grade())
})

test('the controls of a layer write an effect, whose strength is a value like the others', () => {
  const layer = effectLayer('halation', { enabled: true, values: { strength: 60, hue: 10 } })
  assert.deepEqual([layer.strength, layer.values], [60, { hue: 10 }])
  const { strength } = effectSpecs(known, 'halation')
  assert.deepEqual(effectFrom(setValue(layer, 'strength', 80, strength, 0)), { enabled: true, values: { hue: 10, strength: 80 } })
  assert.deepEqual(effectFrom(setValue(effectLayer('halation', {}), 'strength', 35, strength, 0)), { enabled: true })
  // One that the screen does not know yet comes last, with its own name.
  assert.deepEqual(Object.keys(effectSpecs(known, 'halation')), ['strength', 'hue', 'novo'])
})

test('there is one grain, the one of the segment also when it is off, and the halations add up', () => {
  assert.deepEqual(missingEffects(null, [], ['halation', 'grain']), ['halation', 'grain'])
  assert.deepEqual(missingEffects(grade({ grain: { enabled: false } }), [], ['grain']), [])
  assert.deepEqual(missingEffects(grade({ grain: {} }), ['grain'], []), ['grain'])
})

test('the effects go with the layers after the conversion, so that its table is not made again', () => {
  const [first, rest] = gradeParts(grade({ layers: [{ id: 'l', type: 'log' }, { id: 'a', type: 'adjust', values: { exposure: 1 } }], halation: {}, grain: {} }), known)
  assert.deepEqual([Object.keys(first), Boolean(rest.halation && rest.grain)], [['version', 'mathVersion', 'layers'], true])
})

test('a style brings its effects, and without them only the exchange takes mine away', () => {
  const mine = grade({ halation: { values: { hue: 9 } } })
  assert.deepEqual((applyStyle(mine, grade({ layers: [], grain: {} }), 'add', 0, known) as Grade), { version: 1, mathVersion: 1, layers: [], halation: { values: { hue: 9 } }, grain: {} })
  assert.equal((applyStyle(mine, grade(), 'replace', 0, known) as Grade).halation, undefined)
  const worked = { ...mine, layers: [{ id: 'a', type: 'adjust', values: { exposure: 1 } }] }
  assert.deepEqual((styleOf(worked, 0, false, known) as Grade).halation, mine.halation)
  // Only the finishing of film is a style too, as long as it does something.
  assert.deepEqual(styleOf(mine, 0, false, known), { version: 1, mathVersion: 1, layers: [], halation: mine.halation })
  assert.match(styleOf(grade({ grain: { enabled: false } }), 0, false, known) as string, /Não há cor para guardar/)
})
