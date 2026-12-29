import type { Operation, SequenceDocument } from '../base/sequenceAssembly'

/** Where in the video a change can be seen, and the best frame for it. Null for what has no place, as the volume. */
export function whereItShows(step: Operation, document: SequenceDocument): { from: number; to: number; at: number } | null {
  const stretch = (from: number, to: number, at = from) => to > from ? { from, to, at: Math.min(to - 1, Math.max(from, at)) } : null
  if (step.op === 'put-title') return stretch(step.startFrame, step.endFrame, step.startFrame + (step.fadeInFrames ?? 0))
  if (step.op === 'put-broll') return stretch(step.startFrame, step.endFrame)
  if (step.op === 'put-graphics') return stretch(step.startFrame, step.startFrame + step.toFrame - step.fromFrame)
  if (!('segmentId' in step)) return null
  const piece = document.segments.find(segment => segment.id === step.segmentId)
  if (!piece) return null
  const { startFrame, endFrame } = piece
  const entry = document.assembly?.segments.find(segment => segment.input.id === piece.id)
  if (step.op === 'finish-audio' || (step.op === 'fade' && step.kind === 'audio')) return null
  if (step.op === 'fade') return step.inFrames !== (entry?.video?.fade?.inFrames ?? 0) ? stretch(startFrame, startFrame + step.inFrames, startFrame + Math.floor(step.inFrames / 2)) ?? stretch(startFrame, endFrame)
    : stretch(endFrame - step.outFrames, endFrame, endFrame - Math.ceil(step.outFrames / 2)) ?? stretch(startFrame, endFrame, endFrame)
  if (step.op === 'finish-video') {
    const { transition } = step.settings ?? {}
    const before = entry?.videoFinish?.settings.transition
    if (transition && JSON.stringify(transition) !== JSON.stringify(before)) return stretch(startFrame, startFrame + transition.frames, startFrame + Math.floor(transition.frames / 2))
  }
  if (step.op === 'zoom' && 'atFrame' in step && step.atFrame !== undefined) return stretch(step.atFrame, endFrame, step.atFrame + step.rampFrames)
  if (step.op === 'layout-caption' || step.op === 'put-caption') {
    const cue = entry?.input.captions.find(item => item.id === step.cueId)
    const [from, to] = 'fromFrame' in step && step.fromFrame !== undefined && step.toFrame !== undefined ? [step.fromFrame, step.toFrame]
      : cue ? [Math.ceil(cue.startSeconds * 30), Math.floor(cue.endSeconds * 30)] : [0, endFrame - startFrame]
    return stretch(startFrame + from, startFrame + to)
  }
  return stretch(startFrame, endFrame)
}
