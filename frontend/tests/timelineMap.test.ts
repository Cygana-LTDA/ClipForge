import assert from 'node:assert/strict'
import test from 'node:test'
import type { Segment } from '../src/sequence/base/sequenceAssembly.ts'
import { clockText, framesOf, lengthText, secondsOf, spanText } from '../src/sequence/base/sequenceTime.ts'
import { frameOfSource, rulerMarks, sourceOfFrame } from '../src/sequence/timeline/timelineMap.ts'

const segment = (id: string, startFrame: number, endFrame: number, from: number) =>
  ({ id, startFrame, endFrame, sourceStartSeconds: from, sourceEndSeconds: from + (endFrame - startFrame) / 30 }) as Segment
/** Out of order, with a hole between 90 and 120, and the first stretch of the recording used twice. */
const segments = [segment('a', 0, 90, 20), segment('b', 120, 180, 0), segment('c', 180, 240, 0)]

test('the point of the recording is found in the version, and a stretch used twice answers for the chosen one', () => {
  assert.equal(frameOfSource(segments, 21, null), 30)
  assert.equal(frameOfSource(segments, 1, null), 150)
  assert.equal(frameOfSource(segments, 1, null, 'c'), 210)
  assert.equal(frameOfSource(segments, 10, null), null)
  // The end of a stretch is not in it any more.
  assert.equal(frameOfSource(segments, 23, null), null)
})

test('a stretch used twice stays where the person went, also when another piece is chosen, it is divided or the video runs', () => {
  const second = sourceOfFrame(segments, 210)!
  assert.equal(frameOfSource(segments, second.seconds, second, 'b'), 210)
  assert.equal(frameOfSource(segments, second.seconds + .5, second), 225)
  const divided = [...segments.slice(0, 2), segment('c', 180, 205, 0), segment('d', 205, 240, 25 / 30)]
  assert.equal(frameOfSource(divided, second.seconds, second), 210)
  // A sentence that is only in another piece takes it there, and one that is in no piece has no place.
  assert.equal(frameOfSource(segments, 21, second), 30)
  assert.equal(frameOfSource(segments, 10, second), null)
})

test('a frame of the version goes to its moment of the recording and back', () => {
  for (const item of segments) for (let frame = item.startFrame; frame < item.endFrame; frame++) {
    const at = sourceOfFrame(segments, frame)!
    assert.equal(at.segmentId, item.id)
    assert.equal(at.frame, frame)
    assert.equal(frameOfSource(segments, at.seconds, at), frame)
  }
  assert.equal(sourceOfFrame(segments, 100)?.segmentId, 'b')
  assert.equal(sourceOfFrame(segments, 9999)?.segmentId, 'c')
  assert.equal(sourceOfFrame([], 0), null)
})

test('the seconds of a field come back to the same frame, for an hour of video', () => {
  for (let frame = 0; frame <= 108_000; frame++) if (framesOf(secondsOf(frame)) !== frame) assert.fail(`o quadro ${frame} virou ${framesOf(secondsOf(frame))}`)
})

test('times are said as the ruler says them', () => {
  assert.equal(clockText(0), '0:00,0')
  assert.equal(clockText(1935), '1:04,5')
  // Rounded before it is split: 59.99 s is one minute, and not «0:60,0».
  assert.equal(clockText(1799.7), '1:00,0')
  assert.equal(spanText(0, 300), '0:00,0 a 0:10,0')
  assert.equal(lengthText(45), '1,5 s')
})

test('the ruler has marks enough to read and not so many that they touch', () => {
  assert.deepEqual(rulerMarks(0, 1), [])
  for (const [duration, scale] of [[3, 1], [56, 1], [56, 12], [1200, 1], [7200, 4]]) {
    const marks = rulerMarks(duration, scale)
    assert.ok(marks.length > 2 && marks.length <= 10 * scale + 1, `${duration} s em ${scale}×: ${marks.length} marcas`)
    assert.ok(marks.at(-1)! <= duration)
  }
})
