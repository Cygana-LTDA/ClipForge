import type { Area, CutsPanel } from '../../sequence/tools/tools'

/** Where a link of Edição leads. The anchors are the ones of the links that people already have. */
export type Place = { area: Area; cuts: CutsPanel; tool?: 'transcript'; check?: 'context' }

export const cutsAnchors: Record<CutsPanel, string> = { renders: 'editing-renders', candidates: 'editing-candidates', 'new-cut': 'editing-cut', metrics: 'editing-metrics' }
const contextAnchor = 'sequence-review-context'
/** What of the address belongs to one result of the review. */
const ofTheReview = ['sequenceReview', 'sequenceAlert', 'contextStart', 'contextEnd', 'contextBase', 'contextTranscript', 'contextJob']

export function placeOf(location: string): Place {
  const url = new URL(location)
  const anchor = url.hash.slice(1)
  const cuts = (Object.keys(cutsAnchors) as CutsPanel[]).find(panel => cutsAnchors[panel] === anchor)
  if (cuts) return { area: 'cuts', cuts }
  if (anchor === contextAnchor) return { area: 'review', cuts: 'renders', check: 'context' }
  // A link to a result was written with the anchor of the sequence while the review was below it on the same page.
  if (anchor === 'editing-review' || anchor.startsWith('editing-sequence-alert') || (url.searchParams.has('sequenceReview') && (!anchor || anchor === 'editing-sequence')))
    return { area: 'review', cuts: 'renders' }
  if (anchor === 'editing-color') return { area: 'color', cuts: 'renders' }
  return { area: 'edit', cuts: 'renders', ...(anchor === 'editing-transcription' && { tool: 'transcript' as const }) }
}

/** The same project and version at another anchor. The result on screen stays behind with the review. */
export function anchorLink(location: string, anchor: string, keepResult = false) {
  const url = new URL(location)
  if (!keepResult) for (const name of ofTheReview) url.searchParams.delete(name)
  url.hash = anchor
  return url.href
}

export const checkAnchor = (check: string) => check === 'context' ? contextAnchor : 'editing-review'
