import assert from 'node:assert/strict'
import test from 'node:test'
import type { CatalogEntry } from '../../animation/src/manifest/types.ts'
import { blankValue, captionFixes, enumValues, setCaptionFix, templateScene, timingLabel } from '../src/animation/documentModel.ts'

const surface = { type: 'enum', values: ['cabos', 'mesa', 'rack'], brandSurface: true } as const
const context = { dataIds: [], brandSurfaces: ['rack', 'mesa'] }

test('a field that names a surface has only the ones of the brand of the document', () => {
  assert.deepEqual(enumValues({ ...surface, values: [...surface.values] }, context), ['mesa', 'rack'])
  // Any other enum, and a manifest from before the surfaces were listed, have all the values.
  assert.deepEqual(enumValues({ type: 'enum', values: ['cabos', 'mesa'] }, context), ['cabos', 'mesa'])
  assert.deepEqual(enumValues({ ...surface, values: [...surface.values] }, { dataIds: [] }), ['cabos', 'mesa', 'rack'])
})

test('a new scene starts with a surface the brand has', () => {
  assert.equal(blankValue({ ...surface, values: [...surface.values] }, context), 'mesa')
  const entry = { id: 'test.ground', version: 1, durationRule: { kind: 'fixed', frames: 30 }, props: { surface: { ...surface, required: true } } } as unknown as CatalogEntry
  assert.deepEqual(templateScene(entry, 'Cena', context).props, { surface: 'mesa' })
})

test('a new animated value is a fixed one inside its range', () => {
  assert.deepEqual(blankValue({ type: 'track', min: -5, max: 5 }, context), { value: 0 })
  assert.deepEqual(blankValue({ type: 'track', min: 0.05, max: 4 }, context), { value: 0.05 })
})

test('the scene list shows the frames a scene stays after its last word', () => {
  assert.equal(timingLabel({ wordStart: 0, wordEnd: 4 }), 'palavras 0–4')
  assert.equal(timingLabel({ wordStart: 0, wordEnd: 4, tailFrames: 6 }), 'palavras 0–4 + 6 q')
})

test('a caption fix changes one word and leaves the other fixes and the rest of the document', () => {
  const doc = { audio: { narration: { narrationRevisionId: 'n', captionFixes: [{ word: 7, text: 'Respire' }] } } } as Record<string, unknown>
  setCaptionFix(doc, 3, null)
  setCaptionFix(doc, 7, 'Respira')
  assert.deepEqual(doc, { audio: { narration: { narrationRevisionId: 'n', captionFixes: [{ word: 3, hide: true }, { word: 7, text: 'Respira' }] } } })
  assert.deepEqual([...captionFixes(doc)], [[3, null], [7, 'Respira']])
  setCaptionFix(doc, 3, undefined)
  setCaptionFix(doc, 7, undefined)
  // Without a fix the document is the one from before the field.
  assert.deepEqual(doc, { audio: { narration: { narrationRevisionId: 'n' } } })
  assert.equal(captionFixes({}).size, 0)
})
