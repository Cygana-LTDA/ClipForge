import type { TimelineDocument } from './productionTimelineApi'

// Only type imports here: frontend/tests runs this file directly in Node, without the bundler.

const same = (left: unknown, right: unknown) => JSON.stringify(left) === JSON.stringify(right)

/** What a saved timeline draft changed, one command per scene and kind, without the values. */
export function timelineEdits(base: TimelineDocument | undefined, next: TimelineDocument): string[] {
  const edits: string[] = []
  const before = new Map(base?.scenes.map(scene => [scene.paragraphId, scene]))
  let reloaded = !base || base.narrationRevisionId !== next.narrationRevisionId || base.scenes.length !== next.scenes.length
  for (const scene of next.scenes) {
    const prior = before.get(scene.paragraphId)
    if (!prior) { reloaded = true; continue }
    if (prior.visualSelectionId !== scene.visualSelectionId || prior.visualAssetId !== scene.visualAssetId) reloaded = true
    if (prior.sourceInMilliseconds !== scene.sourceInMilliseconds) edits.push('scene-source-in')
    if (prior.imageMotion !== scene.imageMotion) edits.push('scene-motion')
    if (prior.transition !== scene.transition || prior.transitionFrames !== scene.transitionFrames) edits.push('scene-transition')
    if (!same(prior.crop, scene.crop)) edits.push('scene-crop')
    if (!same(prior.keyframes, scene.keyframes)) edits.push('scene-keyframes')
  }
  if (reloaded) edits.push('load-selections')
  return edits
}
