import assert from 'node:assert/strict'
import test from 'node:test'
import type { Operation, SequenceDocument } from '../src/sequence/base/sequenceAssembly.ts'
import { whereItShows } from '../src/sequence/changes/whereItShows.ts'
import { howItSaves } from '../src/sequence/options/howItSaves.ts'

const document = {
  segments: [{ id: 'a', startFrame: 0, endFrame: 100 }, { id: 'b', startFrame: 100, endFrame: 400 }],
  assembly: { segments: [{ input: { id: 'a', captions: [] } }, { input: { id: 'b', captions: [{ id: 'cue', startSeconds: 1, endSeconds: 2 }] }, video: { fade: { inFrames: 10, outFrames: 0 } }, videoFinish: { settings: { transition: { kind: 'dissolve', frames: 20 } } } }] },
} as unknown as SequenceDocument
const place = (step: object) => { const found = whereItShows(step as Operation, document); return found && [found.from, found.to, found.at] }

test('the line goes to where a change can be seen', () => {
  // The title when it has finished coming in, and a transition in its middle.
  assert.deepEqual(place({ op: 'put-title', startFrame: 30, endFrame: 90, fadeInFrames: 12 }), [30, 90, 42])
  assert.deepEqual(place({ op: 'finish-video', segmentId: 'b', settings: { transition: { kind: 'dissolve', frames: 30 } } }), [100, 130, 115])
  // The transition that was there is not what changes now.
  assert.deepEqual(place({ op: 'finish-video', segmentId: 'b', settings: { fit: 'fill', transition: { kind: 'dissolve', frames: 20 } } }), [100, 400, 100])
  assert.deepEqual(place({ op: 'fade', kind: 'video', segmentId: 'b', inFrames: 10, outFrames: 40 }), [360, 400, 380])
  assert.deepEqual(place({ op: 'layout-caption', segmentId: 'b', cueId: 'cue' }), [130, 160, 130])
  assert.deepEqual(place({ op: 'zoom', segmentId: 'b', atFrame: 200, rampFrames: 15 }), [200, 400, 215])
})

test('what is only heard, or is not there, does not move the line', () => {
  for (const step of [{ op: 'finish-audio', segmentId: 'b' }, { op: 'fade', kind: 'audio', segmentId: 'b', inFrames: 5, outFrames: 0 }, { op: 'mix-track', trackId: 'audio' }, { op: 'captions', segmentId: 'z' }])
    assert.equal(place(step), null)
})

test('a setting is saved when the hand lets go, and exact times wait together', () => {
  for (const op of ['finish-video', 'finish-audio', 'finish-text', 'mix-track', 'put-title', 'put-caption', 'layout-caption', 'captions', 'fade', 'route'] as const) assert.equal(howItSaves(op), 'live')
  for (const op of ['split', 'trim', 'move', 'insert', 'delete', 'fast-fade'] as const) assert.equal(howItSaves(op), 'list')
  assert.deepEqual([howItSaves('zoom'), howItSaves('word-captions'), howItSaves('delete-title')], ['tried', 'tried', 'at once'])
})
