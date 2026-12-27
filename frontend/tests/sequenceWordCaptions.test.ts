import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readWordCaptions } from '../src/sequence/captions/sequenceCaptionForms.ts'
import { readFinishing } from '../src/sequence/base/sequenceFinishForm.ts'

const form = (fields: Record<string, string>) => {
  const data = new FormData()
  for (const [name, value] of Object.entries(fields)) data.set(name, value)
  return data
}

test('word captions send only what was chosen', () => {
  const base = { transcriptRevisionId: 'r', contentHash: 'h', maxWords: '3' }
  assert.deepEqual(readWordCaptions(form(base), 's', false),
    { op: 'word-captions', segmentId: 's', transcriptRevisionId: 'r', contentHash: 'h', maxWords: 3 })
  const chosen = readWordCaptions(form({ ...base, startWordIndex: '4', endWordIndex: '9', wordPlacement: 'on', wordX: '540', wordY: '700' }), 's', true)
  assert.deepEqual([chosen.startWordIndex, chosen.endWordIndex, chosen.position], [4, 9, { x: 540, y: 700 }])
  assert.throws(() => readWordCaptions(form({}), 's', false))
})

test('highlight and extra weight are absent until someone asks for them', () => {
  const caption = { customCaptions: 'on', captionFont: 'sans', captionSize: '64', captionColor: '#ffffff' }
  const plain = readFinishing('finish-text', 's', form(caption))
  assert.ok(plain.op === 'finish-text' && plain.settings?.captionStyle && !('highlight' in plain.settings) && !('weight' in plain.settings.captionStyle))
  const chosen = readFinishing('finish-text', 's', form({ ...caption, captionHeavy: 'on', highlight: 'on', highlightColor: '#ffd400', highlightScale: '115' }))
  assert.ok(chosen.op === 'finish-text')
  assert.deepEqual(chosen.settings?.highlight, { color: '#ffd400', scale: 1.15 })
  assert.equal(chosen.settings?.captionStyle?.weight, 'heavy')
})
