import assert from 'node:assert/strict'
import test from 'node:test'
import type { SequenceDocument } from '../src/sequence/base/sequenceAssembly.ts'
import { currentFade, fadeNote, readFade } from '../src/sequence/finish/sequenceFade.ts'

const document = { assembly: { tracks: [], fastFade: true, segments: [{ input: { id: 'a' }, fastFade: false }, { input: { id: 'b' } }] } } as unknown as SequenceDocument

function form(segment: string, choice: string) {
  const data = new FormData()
  data.append('fadeSegment', segment)
  data.append('fadeChoice', choice)
  return data
}

test('what the document has is what the form shows', () => {
  assert.equal(currentFade(document, ''), 'fast')
  assert.equal(currentFade(document, 'a'), 'exact')
  assert.equal(currentFade(document, 'b'), 'none')
  assert.equal(currentFade({} as SequenceDocument, ''), 'none')
})

test('the project is a null segment, and no choice takes the choice back', () => {
  assert.deepEqual(readFade(form('', 'fast')), { op: 'fast-fade', segmentId: null, fast: true })
  assert.deepEqual(readFade(form('a', 'exact')), { op: 'fast-fade', segmentId: 'a', fast: false })
  assert.deepEqual(readFade(form('a', 'none')), { op: 'fast-fade', segmentId: 'a', fast: null })
  assert.equal(fadeNote(readFade(form('', 'fast'))), ' · rápida · projeto inteiro')
  assert.equal(fadeNote(readFade(form('a', 'none'))), ' · sem escolha')
  assert.equal(fadeNote({ op: 'undo' }), '')
})
