import assert from 'node:assert/strict'
import test from 'node:test'
import { readTitle } from '../src/sequence/base/sequenceFinishForm.ts'

function form(changes: Record<string, string> = {}) {
  const data = new FormData()
  const fields = {
    titleId: 'a', titleText: '\r\nPrimeira\r\nSegunda ', titleStart: '15', titleEnd: '105', titleFadeIn: '0', titleFadeOut: '0',
    titleFont: 'sans', titleSize: '76', titleColor: '#ffffff', titleAlign: 'center', titleOutline: '2', titleShadow: '0',
    titleTracking: '0', titleX: '540', titleY: '420', ...changes,
  }
  for (const [key, value] of Object.entries(fields)) data.append(key, value)
  return data
}

test('a timed title sends only what was chosen', () => {
  const title = readTitle(form())
  assert.equal(title.text, 'Primeira\nSegunda')
  assert.deepEqual([title.startFrame, title.endFrame], [15, 105])
  for (const optional of ['lineColors', 'fadeInFrames', 'fadeOutFrames']) assert.ok(!(optional in title), optional)
})

test('line colours follow the lines and a fade goes along', () => {
  const data = form({ titleLineColors: 'on', titleFadeOut: '12' })
  data.append('titleLineColor', '#ffffff')
  data.append('titleLineColor', '#ffe800')
  const title = readTitle(data)
  assert.deepEqual(title.lineColors, ['#ffffff', '#ffe800'])
  assert.equal(title.fadeOutFrames, 12)
})
