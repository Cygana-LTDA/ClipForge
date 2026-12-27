import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { readHighlight } from '../src/sequence/base/sequenceFinishForm.ts'
import { entranceScale, placeWords } from '../src/sequence/captions/sequenceWordBox.ts'
import type { WordHighlight } from '../src/sequence/captions/sequenceWordBox.ts'

type Case = { from: number; scale: number; overshoot: number; moveFrames: number; scales: number[] }
const cases = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/word-box.json', import.meta.url), 'utf8')) as Case[]

test('the preview moves the word exactly as the render does', () => {
  for (const { from, scale, overshoot, moveFrames, scales } of cases)
    scales.forEach((expected, frame) => assert.ok(Math.abs(entranceScale(from, scale, overshoot, moveFrames, frame) - expected) < 1e-8))
})

test('the form sends the box only when it was asked for', () => {
  const data = new FormData()
  data.set('highlightColor', '#101010')
  data.set('highlightScale', '120')
  assert.deepEqual(readHighlight(data), { color: '#101010', scale: 1.2 })
  for (const [name, value] of Object.entries({ wordBox: 'on', boxColor: '#ffd400', boxRadius: '14', boxPaddingX: '16', boxPaddingY: '4',
    boxMoveFrames: '6', boxOvershoot: '10' })) data.set(name, value)
  const box = { color: '#ffd400', radius: 14, paddingX: 16, paddingY: 4, moveFrames: 6, overshoot: .1 }
  assert.deepEqual(readHighlight(data).box, box)
  for (const [name, value] of Object.entries({ boxHollow: 'on', boxBorder: '8', boxEnter: 'on', boxEnterScale: '60' })) data.set(name, value)
  assert.deepEqual(readHighlight(data).box, { ...box, border: 8, enterScale: .6 })
})

test('no box reaches the word beside it, not even at the peak of the movement', () => {
  const context = { measureText: (text: string) => ({ width: text.length * 40 }) as TextMetrics }
  const highlight: WordHighlight = { color: '#000000', scale: 1.3, box: { color: '#ffd400', radius: 0, paddingX: 20, paddingY: 0, moveFrames: 6, overshoot: .2 } }
  const words = placeWords(context, ['um', 'avistou', 'a'], highlight, 4)
  words.forEach((word, index) => {
    const reach = 1.5 * (word.width / 2 + 20)
    const centre = word.x + word.width / 2
    if (index > 0) assert.ok(centre - reach >= words[index - 1].x + words[index - 1].width + 4)
    if (index < 2) assert.ok(centre + reach <= words[index + 1].x - 4)
  })
})
