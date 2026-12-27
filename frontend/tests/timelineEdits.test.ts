import assert from 'node:assert/strict'
import test from 'node:test'
import type { TimelineDocument } from '../src/production/timeline/productionTimelineApi.ts'
import { timelineEdits } from '../src/production/timeline/timelineEdits.ts'

const scene = (paragraphId: string, change = {}) => ({
  paragraphId, visualSelectionId: 's', visualAssetId: 'a', sourceInMilliseconds: 0, imageMotion: 'none', transition: 'cut',
  transitionFrames: 0, crop: { x: 0, y: 0, width: 1, height: 1 }, keyframes: [], ...change,
})
const timeline = (...scenes: ReturnType<typeof scene>[]) => ({ narrationRevisionId: 'n', scenes }) as unknown as TimelineDocument

test('one command per scene and kind of change, and none for an unchanged draft', () => {
  const base = timeline(scene('p1'), scene('p2'))
  assert.deepEqual(timelineEdits(base, structuredClone(base)), [])
  assert.deepEqual(timelineEdits(base, timeline(
    scene('p1', { transition: 'fade', transitionFrames: 12, crop: { x: 0.1, y: 0, width: 0.9, height: 1 } }),
    scene('p2', { sourceInMilliseconds: 500 }),
  )), ['scene-transition', 'scene-crop', 'scene-source-in'])
})

test('new material is one load, not an edit of every scene', () => {
  const next = timeline(scene('p1'), scene('p2'))
  assert.deepEqual(timelineEdits(undefined, next), ['load-selections'])
  assert.deepEqual(timelineEdits(timeline(scene('p1')), next), ['load-selections'])
  assert.deepEqual(timelineEdits(timeline(scene('p1'), scene('p2', { visualAssetId: 'b' })), next), ['load-selections'])
})
