import assert from 'node:assert/strict'
import test from 'node:test'
import type { Operation, SequenceDocument } from '../src/sequence/base/sequenceAssembly.ts'
import { currentFinish, readFinishing } from '../src/sequence/base/sequenceFinishForm.ts'
import { changesVoice, currentMix, describeVoice, soundTrackOf, voiceChoice, voiceNote, withPart } from '../src/audio/sequence/sequenceVoice.ts'

const keys = { gain: [{ frame: 0, value: -3, curve: 'linear' }] }
const wind = { lowCut: 90, noise: 45 }
const document = {
  tracks: [{ id: 'audio', kind: 'audio', items: [] }],
  assembly: {
    tracks: [{ id: 'audio', kind: 'audio', name: 'Fala', mix: { gain: -2, pan: 0, muted: false, voice: wind } }],
    segments: [
      { input: { id: 'a', captions: [] }, audio: { trackId: 'audio', fade: null }, audioFinish: { settings: { keys, voice: { noise: 20 } }, offset: 12 } },
      { input: { id: 'b', captions: [] }, audio: null },
    ],
  },
} as unknown as SequenceDocument

function form(fields: Record<string, string>) {
  const data = new FormData()
  for (const [name, value] of Object.entries(fields)) data.append(name, value)
  return data
}
const mix = { mixTrack: 'audio', trackGain: '-6', trackPan: '0' }

test('volume and voice travel together, so neither erases the other', () => {
  assert.deepEqual(readFinishing('finish-audio', 'a', form({ finishKeys: JSON.stringify(keys), voice: '{"noise":20}', preserveClock: 'true' })),
    { op: 'finish-audio', segmentId: 'a', preserveClock: true, settings: { keys, voice: { noise: 20 } } })
  assert.deepEqual(readFinishing('mix-track', '', form({ ...mix, voice: JSON.stringify(wind) })),
    { op: 'mix-track', trackId: 'audio', settings: { gain: -6, pan: 0, muted: false, voice: wind } })
})

test('without a voice the operations are the ones of before', () => {
  assert.deepEqual(readFinishing('finish-audio', 'a', form({ finishKeys: JSON.stringify(keys) })), { op: 'finish-audio', segmentId: 'a', settings: { keys } })
  for (const voice of [undefined, '{}'])
    assert.deepEqual(readFinishing('mix-track', '', form({ ...mix, ...(voice && { voice }) })),
      { op: 'mix-track', trackId: 'audio', settings: { gain: -6, pan: 0, muted: false } })
  assert.deepEqual(readFinishing('finish-audio', 'a', form({ clearFinish: 'on', preserveClock: 'true' })), { op: 'finish-audio', segmentId: 'a', settings: null })
})

test('in a segment an empty voice is sent: it turns off the one of the track', () => {
  assert.deepEqual(readFinishing('finish-audio', 'b', form({ voice: '{}' })), { op: 'finish-audio', segmentId: 'b', settings: { keys: {}, voice: {} } })
  assert.deepEqual([undefined, {}, wind].map(voiceChoice), ['track', 'off', 'own'])
})

test('a second operation starts from the one already in the batch, not from the saved document', () => {
  assert.deepEqual(currentMix(document, 'audio', []), { gain: -2, pan: 0, muted: false, voice: wind })
  const louder: Operation = { op: 'mix-track', trackId: 'audio', settings: { gain: 4, pan: 0, muted: false, voice: wind } }
  assert.equal(currentMix(document, 'audio', [louder])?.gain, 4)
  assert.equal(currentMix(document, 'audio', [louder, { ...louder, settings: null }]), undefined)
  assert.equal(currentMix(document, 'audio', [{ ...louder, trackId: 'outra' }])?.gain, -2)

  const off: Operation = { op: 'finish-audio', segmentId: 'a', settings: { keys, voice: {} }, preserveClock: true }
  assert.deepEqual(currentFinish('finish-audio', document, 'a', [off]), { settings: { keys, voice: {} }, offset: 12 })
  assert.equal(currentFinish('finish-audio', document, 'a', [{ ...off, preserveClock: undefined }])?.offset, 0)
  assert.equal(currentFinish('finish-audio', document, 'b', [off]), undefined)
})

test('a second look or text of the same segment starts from the first one in the batch', () => {
  const saved = { assembly: { segments: [
    { input: { id: 'a' }, videoFinish: { settings: { fit: 'fit' }, offset: 12 }, textFinish: { settings: { title: 'Antes' }, offset: 0 } },
    { input: { id: 'b' } },
  ] } } as unknown as SequenceDocument
  const look: Operation = { op: 'finish-video', segmentId: 'a', settings: { fit: 'fill', blur: 4 }, preserveClock: true }
  const text: Operation = { op: 'finish-text', segmentId: 'a', settings: { title: 'Depois' } }
  assert.deepEqual(currentFinish('finish-video', saved, 'a', []), { settings: { fit: 'fit' }, offset: 12 })
  assert.deepEqual(currentFinish('finish-video', saved, 'a', [look, text]), { settings: { fit: 'fill', blur: 4 }, offset: 12 })
  assert.deepEqual(currentFinish('finish-text', saved, 'a', [text, look]), { settings: { title: 'Depois' }, offset: 0 })
  assert.equal(currentFinish('finish-video', saved, 'a', [look, { op: 'finish-video', segmentId: 'a', settings: null }]), undefined)
  assert.equal(currentFinish('finish-text', saved, 'b', [text]), undefined)
})

test('only the treatment of the voice waits for the render, and not the volume that goes with it', () => {
  const faixa = (settings: object | null) => changesVoice({ op: 'mix-track', trackId: 'audio', settings } as Operation, document, [])
  assert.equal(faixa({ gain: 6, pan: 1, muted: true, voice: { noise: 45, lowCut: 90 } }), false)
  assert.equal(faixa({ gain: -2, pan: 0, muted: false, voice: { ...wind, noise: 46 } }), true)
  assert.equal(faixa(null), true)
  const trecho = (segmentId: string, settings: object) => changesVoice({ op: 'finish-audio', segmentId, settings } as Operation, document, [])
  assert.equal(trecho('a', { keys: {}, voice: { noise: 20 } }), false)
  // An empty voice turns off the one of the track, and is not the same as following it.
  assert.deepEqual([trecho('b', { keys }), trecho('b', { keys, voice: {} })], [false, true])
  assert.equal(changesVoice({ op: 'route', segmentId: 'a' } as unknown as Operation, document, []), false)
})

test('the cleaner and the simple reduction take the place of each other', () => {
  const cleaner = { part: 'clean', replaces: 'noise', installed: true }
  assert.deepEqual(withPart(wind, 'clean', 70, cleaner), { lowCut: 90, clean: 70 })
  assert.deepEqual(withPart({ lowCut: 90, clean: 70 }, 'noise', 45, cleaner), wind)
  assert.deepEqual(withPart({ lowCut: 90, clean: 70 }, 'clean', undefined, cleaner), { lowCut: 90 })
  assert.deepEqual(withPart({ clean: 70 }, 'lowCut', 90, cleaner), { clean: 70, lowCut: 90 })
  assert.equal(describeVoice({ clean: 70 }, ['noise', 'clean']), 'Baixar o barulho de fundo com o limpador de voz (70)')
})

test('the screen says which track is followed and what it does', () => {
  assert.equal(soundTrackOf(document, 'a'), 'audio')
  assert.equal(soundTrackOf(document, 'b'), undefined)
  assert.equal(describeVoice({ noise: 45, lowCut: 90 }, ['lowCut', 'noise']), 'Tirar ronco e batida do vento (90) · Baixar o barulho de fundo (45)')
  assert.equal(describeVoice(undefined, ['lowCut']), 'sem tratamento')
  assert.equal(voiceNote({ op: 'finish-audio', segmentId: 'a', settings: { voice: {} } }), ' · sem tratamento de voz')
  assert.equal(voiceNote({ op: 'mix-track', trackId: 'audio', settings: null }), '')
})
