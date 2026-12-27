import assert from 'node:assert/strict'
import test from 'node:test'
import { defaultAnchor, queueNote, suggestedAnchor, suggestedName } from '../src/verticalad/verticalAdMusic.ts'
import type { Track, VerticalAdDetail, VerticalAdMusicJob, VerticalAdTake } from '../src/verticalad/verticalAdsApi.ts'

const takes = [{ id: 'R1', out: 0 }, { id: 'R2', out: 4.2 }, { id: 'R3', out: 9 }, { id: 'B1', out: null }] as unknown as VerticalAdTake[]

test('the suggested anchor is the latest take start that the track drop still reaches', () => {
  assert.equal(suggestedAnchor(takes, 8.9), 'R2')
  assert.equal(suggestedAnchor(takes, 9), 'R3')
  assert.equal(suggestedAnchor([...takes].reverse(), 8.9), 'R2')
  assert.equal(suggestedAnchor(takes, 0), 'R1')
})

test('without a known drop or a take that fits, no anchor is suggested', () => {
  for (const drop of [null, undefined, Number.NaN]) assert.equal(suggestedAnchor(takes, drop), '')
  assert.equal(suggestedAnchor(takes.slice(1), 1), '')
})

test('the suggested name never repeats a delivery, and reuses the number of a job that left no file', () => {
  const ad = { title: '003 - Oferta', output: { path: 'C:\\entregas\\003 - Oferta.mp4' } } as unknown as VerticalAdDetail
  const job = (status: string, outputName: string) => ({ status, outputName, outputPath: null }) as unknown as VerticalAdMusicJob
  assert.equal(suggestedName(ad, []), '004 - Oferta.mp4')
  assert.equal(suggestedName(ad, [job('completed', '006 - Oferta.mp4'), job('failed', '007 - Oferta.mp4'), job('cancelled', '008 - Oferta.mp4')]), '007 - Oferta.mp4')
})

test('without a choice, the anchor follows the order of music.py', () => {
  const track = { dropOn: 'R2:oferta' } as Track
  assert.deepEqual(defaultAnchor({ music: { dropOn: 'R3' } as VerticalAdDetail['music'], takes }, track), { anchor: 'R3', source: 'edit' })
  assert.deepEqual(defaultAnchor({ music: null, takes }, track), { anchor: 'R2:oferta', source: 'track' })
  assert.deepEqual(defaultAnchor({ music: null, takes }, undefined), { anchor: 'B1', source: 'last-take' })
})

test('a queued job says what it waits for, and no other status does', () => {
  const job = (id: string, status: string, createdAt: string, waitReason?: string) => ({ id, status, createdAt, waitReason }) as VerticalAdMusicJob
  const first = job('a', 'queued', '2026-12-01T10:00:00Z', 'Esperando a vez no computador: há 2 trabalhos na frente.')
  const second = job('b', 'queued', '2026-12-01T10:01:00Z')
  assert.equal(queueNote(first, [first, second]), first.waitReason)
  assert.equal(queueNote(second, [first, second]), 'Esperando a trilha anterior terminar.')
  assert.equal(queueNote(second, [second, job('c', 'completed', '2026-12-01T09:00:00Z')]), '')
  assert.equal(queueNote(job('a', 'running', '', 'antigo'), []), '')
})
