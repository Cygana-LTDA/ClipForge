import type { SpeakerMap } from './verticalAdsApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

/** The API names a gaze strip by its path (`/api/…`), and the page is served from another origin than the API. */
export function withStripAddresses(map: SpeakerMap, api: string): SpeakerMap {
  return { ...map, phrases: map.phrases.map(phrase => phrase.gazeStripUrl
    ? { ...phrase, gazeStripUrl: new URL(phrase.gazeStripUrl, api).href } : phrase) }
}
