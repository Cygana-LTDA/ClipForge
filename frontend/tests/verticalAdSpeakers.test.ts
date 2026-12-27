import assert from 'node:assert/strict'
import test from 'node:test'
import { withStripAddresses } from '../src/verticalad/verticalAdSpeakers.ts'
import type { SpeakerMap } from '../src/verticalad/verticalAdsApi.ts'

test('a gaze strip is asked from the API, not from the origin of the page', () => {
  const phrase = { speaker: 'presenter', start: 1, end: 2, text: 'oi', db: -20 }
  const map = { phrases: [
    { ...phrase, gazeStrip: 'gaze/p_0000.png', gazeStripUrl: '/api/vertical-ads/teste/speakers/gaze?map=spk2%2FIMG_0001&path=gaze%2Fp_0000.png' },
    { ...phrase, gazeStrip: null, gazeStripUrl: null },
  ] } as unknown as SpeakerMap
  assert.deepEqual(withStripAddresses(map, 'http://127.0.0.1:5187/api').phrases.map(item => item.gazeStripUrl), [
    'http://127.0.0.1:5187/api/vertical-ads/teste/speakers/gaze?map=spk2%2FIMG_0001&path=gaze%2Fp_0000.png', null,
  ])
})
