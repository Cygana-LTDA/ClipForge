import assert from 'node:assert/strict'
import test from 'node:test'
import { followNarrationModels } from '../src/production/narration/narrationModels.ts'
import { takeChoices } from '../src/production/narration/takeChoices.ts'
import type { NarrationModel } from '../src/production/narration/productionNarrationApi.ts'

const model = (checking?: boolean): NarrationModel => ({
  id: 'modelo', version: '1', provider: 'gpu', modelSha256: 'a', voicesSha256: '', voices: checking ? [] : ['voz'],
  unavailableVoices: checking ? { voz: 'Conferindo' } : null, checking,
})

test('the voices are asked again until none is being verified, and a lost answer does not end it', async () => {
  const answers = [() => [model(true)], () => { throw new Error('timeout') }, () => [model()], () => assert.fail('asked again')]
  const seen: NarrationModel[][] = []
  await followNarrationModels(async () => answers.shift()!(), new AbortController().signal, models => seen.push(models), 1)
  assert.deepEqual(seen.map(models => !!models[0].checking), [true, true, false])
})

test('the first failure reaches the screen, and leaving the screen stops the questions', async () => {
  await assert.rejects(followNarrationModels(async () => { throw new Error('fora') }, new AbortController().signal, () => {}, 1), /fora/)
  const screen = new AbortController()
  let asked = 0
  await followNarrationModels(async () => { asked++; return [model(true)] }, screen.signal, () => screen.abort(), 1)
  assert.equal(asked, 1)
})

test('the choice of each paragraph goes to its own list, and a list without a choice is left out', () => {
  assert.deepEqual(takeChoices({}), {})
  assert.deepEqual(takeChoices({ a: { segmentId: 's1' }, b: { seed: '' }, c: { seed: '0' } }),
    { regenerateParagraphIds: ['b'], seeds: [{ paragraphId: 'c', seed: 0 }], takes: [{ paragraphId: 'a', segmentId: 's1' }] })
})
