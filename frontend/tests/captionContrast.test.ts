import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { formColors, medianColor, weakPairs, weakText } from '../src/sequence/captions/captionContrast.ts'
import type { CaptionColors } from '../src/sequence/captions/captionContrast.ts'

type Case = { name: string; colors: CaptionColors; video: string; weak: string[] }
const cases = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/caption-contrast.json', import.meta.url), 'utf8')) as Case[]

test('the screen warns about the same pairs as the server', () => {
  for (const { name, colors, video, weak } of cases) assert.deepEqual(weakPairs(colors, [video]).map(item => item.pair), weak, name)
})

test('a pair is said once, with the frames where it is weak', () => {
  const colors = { text: null, spoken: '#101010', box: '#ffffff', hollow: false, outline: 0 }
  const [only, ...rest] = weakPairs(colors, ['#fafafa', '#202020', '#e0e0e0'])
  assert.deepEqual([only.pair, only.frames, only.against, rest.length], ['box-video', 2, '#fafafa', 0])
  assert.match(weakText(only, 3), /^A caixa .* em 2 de 3 quadros/)
})

test('without a frame only the pair inside the caption is judged', () => {
  const colors = formColors({ color: '#ffffff', scale: 1, box: { color: '#ffee00', radius: 0, paddingX: 0, paddingY: 0, moveFrames: 0, overshoot: 0 } },
    { color: '#ffffff', outline: 0, box: false })!
  assert.deepEqual(weakPairs(colors, []).map(item => item.pair), ['spoken-box'])
  assert.equal(formColors({ color: '#ffffff', scale: 1 }, { color: '#ffffff', outline: 0, box: true }), null)
})

test('the typical colour is the median of each channel', () => {
  assert.equal(medianColor(new Uint8ClampedArray([255, 0, 10, 255, 200, 0, 10, 255, 0, 255, 10, 255])), '#c8000a')
})
