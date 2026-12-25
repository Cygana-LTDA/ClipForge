import assert from 'node:assert/strict'
import test from 'node:test'
import type { FinishCapabilities } from '../src/sequenceAssembly.ts'
import { frameFormat } from '../src/frameFormats.ts'
import { boardWidth, finishingOn, framingAspects, offeredFormats, restingCaption, sequenceScreen, tooLongToExport } from '../src/sequenceFormat.ts'
import type { SequenceFormats } from '../src/sequenceFormat.ts'
import { framedPicture } from '../src/sequenceFraming.ts'

const formats: SequenceFormats = {
  names: ['vertical', 'horizontal'], horizontalMaxFrames: 36_000,
  refusedInHorizontal: { operations: ['zoom', 'put-title'], reviews: ['reframing'], montage: ['layout'] },
}
const range = { default: 0, min: -1080, max: 1080, unit: 'px' }
const finishing = {
  video: { x: range, y: range, opacity: { default: 1, min: 0, max: 1, unit: 'factor' } }, title: { x: range, y: range }, timedTitle: { x: range, y: range },
  textPresets: { 'clean-caption': { size: 64, x: 540, y: 1500, font: 'sans' }, 'safe-title': { size: 76, x: 450, y: 420, font: 'sans' } },
  framing: { canvasAspect: 9 / 16, maxPoints: 64 },
} as unknown as FinishCapabilities

test('a sequence that says nothing is vertical and refuses nothing', () => {
  const screen = sequenceScreen(undefined, formats)
  assert.equal(screen.format.name, 'vertical')
  assert.equal(screen.refused.operations.size + screen.refused.reviews.size, 0)
  assert.equal(tooLongToExport(screen, 1_000_000), null)
  assert.equal(finishingOn(screen.format, finishing), finishing)
})

test('what the horizontal refuses is exactly what the API lists, so a line taken out there turns on here', () => {
  const before = sequenceScreen('horizontal', formats)
  assert.deepEqual([...before.refused.operations], ['zoom', 'put-title'])
  assert.deepEqual([...before.refused.reviews], ['reframing'])
  assert.match(before.refused.reason, /deitado \(1920 × 1080\)/)
  const after = sequenceScreen('horizontal', { ...formats, refusedInHorizontal: { operations: ['zoom'], reviews: [], montage: [] } })
  assert.deepEqual([...after.refused.operations], ['zoom'])
  assert.equal(after.refused.reviews.size, 0)
})

test('only the formats of the API are offered, and without its answer only the vertical', () => {
  assert.deepEqual(offeredFormats(formats).map(format => format.name), ['vertical', 'horizontal'])
  assert.deepEqual(offeredFormats().map(format => format.name), ['vertical'])
})

test('a horizontal sequence over the limit of the API says how long it is', () => {
  const screen = sequenceScreen('horizontal', formats)
  assert.equal(tooLongToExport(screen, 36_000), null)
  assert.match(tooLongToExport(screen, 36_000 + 95 * 30)!, /no máximo 20 minutos, e este tem 21 min 35 s/)
})

test('the horizontal finishing goes to the edges of its own screen', () => {
  const lying = finishingOn(frameFormat('horizontal'), finishing)
  assert.deepEqual([lying.video.x.min, lying.video.x.max, lying.video.y.max], [-1920, 1920, 1080])
  assert.equal(lying.video.opacity, finishing.video.opacity)
  assert.deepEqual([lying.title.x.default, lying.title.x.max, lying.title.y.max], [960, 1920, 1080])
  assert.deepEqual([lying.timedTitle.x.min, lying.timedTitle.x.max, lying.timedTitle.y.max], [-1920, 3840, 2160])
  assert.deepEqual(lying.textPresets['clean-caption'], { size: 56, x: 960, y: 928, font: 'sans' })
  assert.equal(lying.framing.canvasAspect, 16 / 9)
})

test('captions, cutouts and boards follow the screen', () => {
  const [standing, lying] = [frameFormat(), frameFormat('horizontal')]
  assert.deepEqual(restingCaption(standing), { x: 540, y: 1500, size: 64 })
  assert.deepEqual([boardWidth(standing, 3), boardWidth(lying, 3)], [4 + 3 * 274, 4 + 3 * 484])
  for (const format of [standing, lying])
    assert.deepEqual(framedPicture(framingAspects(format)[0].value, false, format), { width: format.width, height: format.height })
  assert.deepEqual(framedPicture(framingAspects(lying)[1].value, false, lying), { width: 960, height: 1080 })
  assert.deepEqual(framedPicture(8 / 9, true, lying), { width: 1920, height: 2160 })
})
