import assert from 'node:assert/strict'
import test from 'node:test'
import type { FinishCapabilities } from '../src/sequenceAssembly.ts'
import { frameFormat } from '../src/frameFormats.ts'
import { boardWidth, finishingOn, framingAspects, offeredFormats, pictureChoices, pictureKey, restingCaption, sequenceScreen, tooLongToExport,
  whyRefused } from '../src/sequenceFormat.ts'
import type { ScreenLimits, SequenceFormats } from '../src/sequenceFormat.ts'
import { framedPicture } from '../src/sequenceFraming.ts'
import { readFinishing } from '../src/sequenceFinishForm.ts'

const wide = { default: 0, min: -1920, max: 1920, unit: 'px' }
const limits = {
  canvasAspect: 16 / 9, video: { x: wide }, videoPresets: { corner: { fit: 'fit' } }, title: { x: wide }, timedTitle: { x: wide },
  textPresets: { 'clean-caption': { size: 56, x: 960, y: 928 } }, audioLevel: { targetLufs: -14, toleranceLufs: 1, maxTruePeakDbtp: -1.5 },
} as unknown as ScreenLimits
const formats: SequenceFormats = {
  names: ['vertical', 'horizontal'], horizontalMaxFrames: 36_000,
  refusedInHorizontal: { operations: ['captions', 'put-caption', 'put-title'], reviews: ['reframing'], montage: ['titles'],
    reasons: { captions: 'A legenda não.', 'put-caption': 'A legenda não.', 'put-title': 'O título não.', reframing: 'A pessoa não.' } },
  // The vertical one is never read: its sequences keep the general blocks.
  screens: { vertical: {} as ScreenLimits, horizontal: limits },
  original: { fits: ['fill', 'fit'], backgrounds: ['blur', 'black'] },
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
  assert.equal(finishingOn(screen, finishing), finishing)
  assert.deepEqual([screen.limits, screen.pictures], [null, []])
})

test('what the horizontal refuses is exactly what the API lists, so a line taken out there turns on here', () => {
  const before = sequenceScreen('horizontal', formats)
  assert.deepEqual([...before.refused.operations], ['captions', 'put-caption', 'put-title'])
  assert.deepEqual([...before.refused.reviews], ['reframing'])
  assert.match(before.refused.reason, /deitado \(1920 × 1080\)/)
  const after = sequenceScreen('horizontal', { ...formats, refusedInHorizontal: { operations: ['put-title'], reviews: [], montage: [], reasons: {} } })
  assert.deepEqual([...after.refused.operations], ['put-title'])
  assert.equal(after.refused.reviews.size, 0)
})

test('a refusal says the sentence of the API, once for all that share it', () => {
  const { refused } = sequenceScreen('horizontal', formats)
  assert.equal(whyRefused(refused, ['captions', 'put-caption', 'put-title']), 'A legenda não. O título não.')
  assert.equal(whyRefused(refused, ['new-one']), 'Ainda não funciona no vídeo deitado (1920 × 1080).')
})

test('the answers for a picture of another shape are the ones the API takes', () => {
  assert.deepEqual(pictureChoices(formats).map(item => item.value),
    [{ fit: 'fill' }, { fit: 'fit', background: 'blur' }, { fit: 'fit', background: 'black' }])
  assert.deepEqual([pictureKey(), pictureKey({ fit: 'fill', background: 'blur' }), pictureKey({ fit: 'fit', background: 'black' })], ['', 'fill', 'fit-black'])
})

test('a fit nobody chose is left out for the API to take from the sequence, and a chosen one is sent as before', () => {
  const read = (fit: string, background: string) => {
    const data = new FormData()
    for (const [name, value] of Object.entries({ fit, background, blur: '0', left: '0', top: '0', right: '0', bottom: '0' })) data.set(name, value)
    return JSON.stringify(readFinishing('finish-video', 'a', data))
  }
  assert.doesNotMatch(read('', ''), /fit|background/)
  assert.match(read('fit', 'blur'), /"settings":\{"fit":"fit","background":"blur","blur":0,"keys":\{\},"crop"/)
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

test('the horizontal finishing has the limits and the presets the API gives for its screen', () => {
  const own = finishingOn(sequenceScreen('horizontal', formats), finishing)
  for (const block of ['video', 'videoPresets', 'title', 'timedTitle', 'textPresets'] as const) assert.equal(own[block], limits[block])
  assert.deepEqual(own.framing, { canvasAspect: 16 / 9, maxPoints: 64 })
})

test('a block the API does not give for the horizontal yet stays the general one', () => {
  const screen = sequenceScreen('horizontal', formats)
  const { video, videoPresets, canvasAspect } = limits
  const own = finishingOn({ ...screen, limits: { video, videoPresets, canvasAspect } as unknown as typeof limits }, finishing)
  assert.equal(own.video, video)
  assert.equal(own.textPresets, finishing.textPresets)
  assert.equal(own.title, finishing.title)
})

test('captions, cutouts and boards follow the screen', () => {
  const [standing, lying] = [frameFormat(), frameFormat('horizontal')]
  assert.deepEqual(restingCaption(standing), { x: 540, y: 1500 })
  assert.deepEqual(restingCaption(lying), { x: 960, y: 928 })
  assert.deepEqual([boardWidth(standing, 3), boardWidth(lying, 3)], [4 + 3 * 274, 4 + 3 * 484])
  for (const format of [standing, lying])
    assert.deepEqual(framedPicture(framingAspects(format)[0].value, false, format), { width: format.width, height: format.height })
  assert.deepEqual(framedPicture(framingAspects(lying)[1].value, false, lying), { width: 960, height: 1080 })
  assert.deepEqual(framedPicture(8 / 9, true, lying), { width: 1920, height: 2160 })
})
