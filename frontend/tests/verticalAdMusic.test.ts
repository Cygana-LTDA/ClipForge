import assert from 'node:assert/strict'
import test from 'node:test'
import { suggestedAnchor, suggestedName } from '../src/verticalAdMusic.ts'
import type { VerticalAdDetail, VerticalAdMusicJob, VerticalAdTake } from '../src/verticalAdsApi.ts'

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
