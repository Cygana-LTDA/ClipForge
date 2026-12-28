import assert from 'node:assert/strict'
import test from 'node:test'
import { chosenAppearance, classicAppearance, clipPicture } from '../src/clip/clipAppearance.ts'
import { sameMillisecond, savedCommands } from '../src/clip/clipEdits.ts'
import type { EditDocument } from '../src/clip/clipEdits.ts'

const whole = { scale: 1, positionX: 0, positionY: 0, cropX: 0, cropY: 0, cropWidth: 1, cropHeight: 1 }

test('the classic cut fits the whole picture and the full screen one covers the canvas', () => {
  const fit = clipPicture(whole, 'blur', 1920, 1080)
  assert.deepEqual(fit.picture, { left: 0, top: 656.25, width: 1080, height: 607.5 })
  assert.deepEqual(fit.video, { left: 0, top: 0, width: 1080, height: 607.5 })
  const full = clipPicture(whole, 'full-screen', 1920, 1080)
  assert.deepEqual(full.picture, { left: 0, top: 0, width: 1080, height: 1920 })
  assert.ok(Math.abs(full.video.width - 1920 * 16 / 9) < 1e-9 && Math.abs(full.video.left + (1920 * 16 / 9 - 1080) / 2) < 1e-9)
})

test('crop, scale and position follow the order of the render', () => {
  const { picture, video } = clipPicture({ ...whole, cropX: .5, cropWidth: .5, scale: 2, positionX: .5, positionY: -.25 }, 'blur', 1920, 1080)
  // 960x1080 fits by width: 1080x1215, doubled around the centre and shifted by half of 1080 and a quarter of 960.
  assert.deepEqual(picture, { left: -540 + 270, top: (1920 - 2430) / 2 - 240, width: 2160, height: 2430 })
  assert.deepEqual(video, { left: -2160, top: 0, width: 4320, height: 2430 })
})

test('the classic look is not sent and a change of look is a layout command', () => {
  assert.equal(chosenAppearance({ ...classicAppearance }), undefined)
  const bare = { ...classicAppearance, showTitle: false }
  assert.deepEqual(chosenAppearance(bare), bare)
  const before: EditDocument = {
    schemaVersion: 1, startSeconds: 0, endSeconds: 2, layout: whole, audio: { volume: 1, fadeInSeconds: 0, fadeOutSeconds: 0 },
    captions: { enabled: false, cues: [], style: 'karaoke' },
  }
  assert.deepEqual(savedCommands(before, { ...before, appearance: bare }), ['clip-layout'])
  assert.deepEqual(savedCommands(before, { ...before, appearance: undefined }), ['save-version'])
})

test('a change of one thousandth is a change, and the digits past it are not', () => {
  // The difference of two such times is a hair under or over .001, so it cannot be compared with .001 itself.
  for (const start of [0, 12, 12.345, 83.2, 3599.999]) for (const step of [.001, -.001]) assert.equal(sameMillisecond(start, start + step), false)
  assert.equal(sameMillisecond(12.3456789, 12.346), true)
  assert.equal(sameMillisecond(83.2, 83.2), true)
})
