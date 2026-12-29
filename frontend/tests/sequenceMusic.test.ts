import assert from 'node:assert/strict'
import test from 'node:test'
import type { SequenceDocument } from '../src/sequence/base/sequenceAssembly.ts'
import { currentMusic, musicNote, musicProblem, readMusic, withoutWords } from '../src/audio/sequence/sequenceMusic.ts'
import { framesOf, secondsOf } from '../src/sequence/base/sequenceTime.ts'
import type { MusicBed } from '../src/audio/sequence/sequenceMusic.ts'

const bed: MusicBed = { assetId: 'm', startFrame: 0, endFrame: 543, fromSeconds: 0, gainDb: -6, fadeInFrames: 15, fadeOutFrames: 45 }
const pin = { revisionId: 'r', contentHash: 'h' }
const document = {
  source: { streams: [{ kind: 'audio' }] },
  segments: [{ id: 'a', label: 'Rua', startFrame: 0, endFrame: 300, transcript: null }, { id: 'b', label: 'Loja', startFrame: 300, endFrame: 543, transcript: pin }],
  assembly: { tracks: [{ id: 'audio', kind: 'audio' }], segments: [{ input: { id: 'a' }, audio: { trackId: 'audio' } }, { input: { id: 'b' }, audio: { trackId: 'audio' } }], music: bed },
} as unknown as SequenceDocument

function form(fields: Record<string, string>) {
  const data = new FormData()
  for (const [name, value] of Object.entries({ assetId: 'm', start: '0', end: '18.1', from: '2.5', gain: '-6', fadeIn: '0.5', fadeOut: '1.5', ...fields })) data.append(name, value)
  return data
}

test('the form reads seconds into frames, and the reduction and the repetition only go when they are on', () => {
  assert.deepEqual(readMusic(form({})), { op: 'put-music', ...bed, fromSeconds: 2.5 })
  assert.deepEqual(readMusic(form({ duck: 'on', duckDb: '12', loop: 'on' })), { op: 'put-music', ...bed, fromSeconds: 2.5, duckDb: 12, loop: true })
  for (let frame = 0; frame < 3000; frame++) assert.equal(framesOf(secondsOf(frame)), frame)
})

test('a track that ends before says how much is missing, unless it repeats', () => {
  assert.equal(musicProblem(bed, 20, 543), '')
  assert.match(musicProblem({ ...bed, fromSeconds: 4 }, 20, 543), /faltam 2,1 s/)
  assert.equal(musicProblem({ ...bed, fromSeconds: 4, loop: true }, 20, 543), '')
  assert.match(musicProblem({ ...bed, endFrame: 600 }, 60, 543), /dentro do vídeo de 18,1 s/)
  assert.match(musicProblem({ ...bed, endFrame: 50 }, 60, 543), /suaves precisam caber/)
})

test('the reduction needs words in every segment heard under the music', () => {
  assert.deepEqual(withoutWords(document, bed, []).map(segment => segment.label), ['Rua'])
  assert.deepEqual(withoutWords(document, { startFrame: 300, endFrame: 543 }, []), [])
  assert.deepEqual(withoutWords(document, bed, [{ op: 'word-captions', segmentId: 'a', transcriptRevisionId: 'r', contentHash: 'h', maxWords: 3 }]), [])
  const silent = structuredClone(document)
  silent.assembly!.segments[0].audio = null
  assert.deepEqual(withoutWords(silent, bed, []), [])
})

test('the batch wins over the document, and its list says what the music does', () => {
  assert.deepEqual(currentMusic(document, []), bed)
  assert.equal(currentMusic(document, [{ op: 'delete-music' }]), undefined)
  assert.deepEqual(currentMusic(document, [{ op: 'delete-music' }, { op: 'put-music', ...bed, gainDb: -9 }]), { ...bed, gainDb: -9 })
  assert.equal(musicNote({ op: 'put-music', ...bed, duckDb: 12 }), ' · de 0 s a 18,1 s · volume −6 dB · baixa 12 dB na fala')
})
