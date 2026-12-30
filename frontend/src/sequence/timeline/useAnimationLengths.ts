import { useEffect, useState } from 'react'
import { animationApi } from '../../animation/animationApi'
import type { SequenceDocument } from '../base/sequenceAssembly'

/** How many frames each saved animation of the version has, by its revision, which never changes. The version only knows the stretch that it uses. */
export function useAnimationLengths(document: SequenceDocument, wanted: boolean): ReadonlyMap<string, number> {
  const [lengths, setLengths] = useState<ReadonlyMap<string, number>>(() => new Map())
  const missing = document.graphics?.items.filter(item => !lengths.has(item.animationRevisionId)) ?? []
  const projects = wanted ? [...new Set(missing.map(item => item.animationProjectId))].sort().join(' ') : ''
  useEffect(() => {
    if (!projects) return
    const controller = new AbortController()
    for (const id of projects.split(' ')) void animationApi.project(id, controller.signal)
      .then(({ revisions }) => { if (!controller.signal.aborted) setLengths(known => new Map([...known, ...revisions.map(({ id, durationFrames }) => [id, durationFrames] as const)])) })
      .catch(() => { /* Without it an animation still moves and gets shorter, and pulling it longer says why it does not. */ })
    return () => controller.abort()
  }, [projects])
  return lengths
}
