import type { NarrationGeneration } from './productionNarrationApi'

/** What the screen holds for a paragraph: a take that exists, or a new one with the seed as it was typed. */
export type TakeChoice = { segmentId: string; seed?: undefined } | { segmentId?: undefined; seed: string }

/** The choices as the job takes them. An empty list is left out: the request without choices is the one of always. */
export function takeChoices(chosen: Record<string, TakeChoice>): Pick<NarrationGeneration, 'regenerateParagraphIds' | 'seeds' | 'takes'> {
  const entries = Object.entries(chosen)
  const again = entries.filter(([, choice]) => choice.seed === '').map(([paragraphId]) => paragraphId)
  const seeds = entries.flatMap(([paragraphId, { seed }]) => seed ? [{ paragraphId, seed: Number(seed) }] : [])
  const takes = entries.flatMap(([paragraphId, { segmentId }]) => segmentId ? [{ paragraphId, segmentId }] : [])
  return { ...(again.length && { regenerateParagraphIds: again }), ...(seeds.length && { seeds }), ...(takes.length && { takes }) }
}
