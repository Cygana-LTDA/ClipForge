import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { projectOperations } from '../src/sequence/base/projectOperations.ts'
import type { AssemblyEntry, Cue, Operation, SequenceDocument, TrackItem } from '../src/sequence/base/sequenceAssembly.ts'

/** The same results that SequenceGestureFixtureTests.cs asks of the Core: what the timeline shows at once is what the server saves. */
const { document, cases } = JSON.parse(readFileSync(new URL('../../backend/tests/ClipForge.Core.Tests/Fixtures/gestures.json', import.meta.url), 'utf8')) as {
  document: SequenceDocument; cases: { name: string; words?: { captions: Cue[]; items: TrackItem[] }; operations: Operation[]; result: { items: string[] }; screen?: Record<string, string | null> }[]
}
const milliseconds = (seconds: number) => Math.round(seconds * 1000)
const route = (route: AssemblyEntry['video']) => route ? `${route.trackId}(${route.fade?.inFrames ?? 0},${route.fade?.outFrames ?? 0})` : '-'
const summary = ({ durationFrames, segments, assembly, tracks }: SequenceDocument) => ({
  durationFrames,
  segments: segments.map(item => `${item.id} ${item.startFrame}-${item.endFrame} ${milliseconds(item.sourceStartSeconds)}-${milliseconds(item.sourceEndSeconds)}`),
  entries: assembly!.segments.map(item => `${item.input.id} ${item.startFrame} ${route(item.video)} ${route(item.audio)} ${item.videoFinish?.offset ?? 0}`),
  items: tracks.flatMap(track => track.items.map(item => `${track.id} ${item.id} ${item.start}-${item.end}`)),
})

/** The document with blocks of words in its last segment, which only one case has (SequenceGestureFixtureTests.cs). */
const spoken = ({ captions, items }: { captions: Cue[]; items: TrackItem[] }): SequenceDocument => ({ ...document,
  assembly: { ...document.assembly!, segments: document.assembly!.segments.map((entry, index, all) => index < all.length - 1 ? entry : { ...entry, input: { ...entry.input, captions } }) },
  tracks: document.tracks.map(track => track.id === 'captions' ? { ...track, items: [...track.items, ...items] } : track) })

/** `screen`: captions that come back with the edge of a piece, as they are here until the answer arrives. Only the server knows them (docs/index.html#esticar-trecho). */
for (const { name, words, operations, result, screen = {} } of cases) test(`the screen shows what the server does: ${name}`, () => {
  const before = JSON.stringify(document)
  assert.ok(Object.keys(screen).every(line => line.startsWith('captions ') && result.items.includes(line)))
  assert.deepEqual(summary(projectOperations(words ? spoken(words) : document, operations)), { ...result, items: result.items.flatMap(line => line in screen ? screen[line] ?? [] : line) })
  assert.equal(JSON.stringify(document), before)
})

test('what is not a gesture, or cannot be done, changes nothing', () => {
  const [{ id: segmentId }] = document.segments
  assert.deepEqual(projectOperations(document, [
    { op: 'captions', segmentId, enabled: false }, { op: 'split', segmentId, newSegmentId: 'x', atFrame: 0 }, { op: 'split', segmentId: 'gone', newSegmentId: 'x', atFrame: 20 },
    { op: 'trim', segmentId, fromFrame: 0, toFrame: 121, gap: 'close' }, { op: 'delete-title', id: 'gone' }, { op: 'delete', segmentId: 'gone', gap: 'close' },
  ]), projectOperations(document, []))
  assert.deepEqual(summary(projectOperations(document, [])), summary(document))
})
