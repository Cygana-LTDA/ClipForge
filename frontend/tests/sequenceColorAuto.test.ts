import assert from 'node:assert/strict'
import { test } from 'node:test'
import { acceptable, adopt, autoBody, basisOf, between, confidenceText, differenceText, foundOn, holds, matchBody, measureRefusal, moved, pairName, skinBody, wasChanged, withOthers } from '../src/sequenceColorAuto.ts'
import type { ColorProposal } from '../src/sequenceColorAuto.ts'
import type { ColorLayer, Grade } from '../src/sequenceColor.ts'
import type { Operation, SequenceDocument } from '../src/sequenceAssembly.ts'

const grade = (...layers: ColorLayer[]): Grade => ({ version: 1, mathVersion: 1, layers })
const mine: ColorLayer = { id: 'correcao', type: 'adjust', name: 'Minha', values: { exposure: 1 } }
const auto: ColorLayer = { id: 'auto', type: 'adjust', enabled: true, strength: 1, values: { temperature: -20 } }
const answer = (more: Partial<ColorProposal> = {}): ColorProposal => ({ segmentId: 'a', status: 'proposed', problem: null, confidence: .8, notes: [], regions: [],
  layers: [{ layer: auto, controls: [{ name: 'temperature', value: -20, reason: 'Está quente.', confidence: .8 }] }], grade: grade(auto, { ...mine, enabled: true, strength: 1 }), ...more })

test('a rectangle is drawn from any corner, stays inside the picture and never gets too small to measure', () => {
  assert.deepEqual(between({ x: .5, y: .6 }, { x: .2, y: .1 }), { x: .2, y: .1, width: .3, height: .5 })
  assert.deepEqual(between({ x: -1, y: .5 }, { x: 2, y: .5 }), { x: 0, y: .5, width: 1, height: .01 })
  for (const corner of [{ x: 1, y: 1 }, { x: 0, y: 0 }, { x: 3, y: -3 }]) {
    const { x, y, width, height } = between(corner, corner)
    assert.ok(x >= 0 && y >= 0 && width >= .01 && height >= .01 && x + width <= 1 && y + height <= 1, JSON.stringify(corner))
  }
  const box = { frame: 7, x: .2, y: .2, width: .3, height: .4 }
  assert.deepEqual(moved(box, .9, -1), { frame: 7, x: .7, y: 0, width: .3, height: .4 })
  assert.deepEqual([holds(box, { x: .3, y: .3 }), holds(box, { x: .6, y: .3 })], [true, false])
})

test('the request carries the colour that is on the screen, without the layer that nobody touched', () => {
  const shot = { segmentId: 'a', grade: grade({ id: 'x', type: 'adjust' }) }
  const skin = { frame: 3, x: 0, y: 0, width: .1, height: .1 }
  assert.deepEqual(autoBody(shot), { segments: [{ segmentId: 'a', grade: grade() }] })
  assert.deepEqual(autoBody({ segmentId: 'b', grade: grade(mine) }, { skin, neutral: undefined }), { segments: [{ segmentId: 'b', grade: grade(mine), skin }] })
  const pair = { name: 'Pele 1', subject: 'same-person' as const, reference: skin, shot: skin }
  assert.deepEqual(matchBody(shot, { segmentId: 'b', grade: grade(mine) }, [pair]), { reference: { segmentId: 'a', grade: grade() }, segments: [{ segmentId: 'b', grade: grade(mine), regions: [pair] }] })
  assert.equal('regions' in matchBody(shot, shot, []).segments[0], false)
  assert.deepEqual(skinBody(shot, { skin }, { segmentId: 'b', grade: grade(mine), skin }), { segmentId: 'a', grade: grade(), skin, person: true, reference: { segmentId: 'b', grade: grade(mine), skin } })
})

test('the skin changes in the person cut out or in the window that was chosen, and never in both without being asked', () => {
  const skin = { frame: 3, x: 0, y: 0, width: .1, height: .1 }
  const face = { id: 'rosto', type: 'ellipse', values: { x: .4 } }
  const { person, face: sent } = skinBody({ segmentId: 'a', grade: grade(mine) }, { skin }, undefined, face) as { person: boolean; face?: object }
  assert.deepEqual([person, sent], [false, face])
})

test('a proposal keeps my layers as they were written, and the new one has a name', () => {
  const adopted = adopt(grade(mine), answer())!
  assert.deepEqual(adopted.layers, [{ id: 'auto', type: 'adjust', name: 'Correção automática', values: { temperature: -20 } }, mine])
  // Measured again, the layer takes the new numbers and keeps the name the person gave it.
  assert.deepEqual(adopt(grade({ ...auto, name: 'Janela', values: { temperature: 5 } }, mine), answer())!.layers[0], { id: 'auto', type: 'adjust', name: 'Janela', values: { temperature: -20 } })
  assert.equal(foundOn(answer({ status: 'nothing', grade: grade(mine) }), grade(mine)).grade, null)
})

test('what the person changes in a proposal is seen, and the layer of the skin comes with its mask', () => {
  const mask = { parts: [{ id: 'pessoa', type: 'person' }] }
  const pele: ColorLayer = { id: 'pele', type: 'adjust', values: { saturation: 4 }, curves: { hueHue: [{ x: 0, y: 3 }] }, mask }
  const skin = { layer: pele, controls: [{ name: 'hueHue', value: 3, reason: 'Vermelha.', confidence: .5 }, { name: 'saturation', value: 4, reason: 'Pálida.', confidence: .5 }] }
  const found = foundOn(answer({ layers: [...answer().layers, skin], grade: grade(auto, pele, mine) }), grade(mine))
  assert.deepEqual(acceptable(found).map(({ id, name }) => [id, name]), [['auto', 'Correção automática'], ['pele', 'Só a pele']])
  assert.deepEqual(acceptable(found)[1].mask, mask)
  // The turn of the hue is a curve: it is not a value that is missing.
  assert.equal(wasChanged(found), false)
  assert.equal(wasChanged({ ...found, grade: grade({ ...auto, values: { temperature: -10 } }, pele, mine) }), true)
  assert.notEqual(found.basis, basisOf(grade({ ...mine, values: { exposure: 2 } })))
})

test('confidence and difference are said in words', () => {
  assert.deepEqual([.7, .45, .44].map(confidenceText), ['Confiança alta (70%)', 'Confiança média (45%)', 'Confiança baixa (44%)'])
  assert.deepEqual(differenceText({ before: 4.85, after: .82 }), { text: 'diferença de 4,9 para 0,8: mais parecida', worse: false })
  assert.deepEqual(differenceText({ before: 1, after: 2 }), { text: 'diferença de 1,0 para 2,0: piorou', worse: true })
  assert.equal(differenceText({ before: 1.01, after: 1.04 }).worse, false)
  assert.equal(pairName('same-person', ['Pele 1', 'Marca 1']), 'Pele 2')
})

test('a segment without picture or with the old controls is not measured, and the received colours count as part of the batch', () => {
  const document = { assembly: { segments: [{ input: { id: 'a' }, video: {} }, { input: { id: 'b' }, video: null }] } } as unknown as SequenceDocument
  assert.deepEqual([measureRefusal(document, 'a', false), measureRefusal(document, 'b', false)], [null, 'não tem imagem'])
  assert.match(measureRefusal(document, 'a', true)!, /antigos/)
  const batch: Operation[] = []
  assert.equal(withOthers(batch, {}, () => { throw Error() }), batch)
  assert.equal(withOthers(batch, { b: grade(mine) }, id => ({ op: 'finish-video', segmentId: id }) as unknown as Operation).length, 1)
})
