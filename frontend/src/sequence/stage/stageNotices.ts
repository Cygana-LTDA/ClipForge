import { isOnEffect } from '../../color/sequenceColor.ts'
import type { Grade } from '../../color/sequenceColor'
import type { SequenceDocument } from '../base/sequenceAssembly'

/** Something of the version that the stage does not play, and only the render does. It is said by name, and only when the version uses it. */
export type StageNotice = { id: string; name: string; why: string }

/** What the version uses that the page never makes. What depends on the moment, as a mask that moves, comes from the player. */
export function onlyInRender({ assembly }: SequenceDocument): StageNotice[] {
  if (!assembly) return []
  const muted = new Set(assembly.tracks.filter(track => track.mix?.muted).map(track => track.id))
  const treats = (voice?: object | null) => Boolean(voice && Object.keys(voice).length)
  const voice = assembly.segments.some(({ audio, audioFinish }) => audio && !muted.has(audio.trackId) &&
    // A segment with a treatment of its own, even an empty one, does not follow its track.
    treats(audioFinish?.settings.voice ?? assembly.tracks.find(track => track.id === audio.trackId)?.mix?.voice))
  const grades = [assembly.grade, ...assembly.segments.map(entry => entry.videoFinish?.settings.grade)].filter((grade): grade is Grade => Boolean(grade))
  return [
    ...voice ? [{ id: 'voice', name: 'Limpeza da voz', why: 'é medida no som inteiro' }] : [],
    ...grades.some(grade => isOnEffect(grade, 'halation')) ? [{ id: 'halation', name: 'Halo', why: 'olha a imagem já pronta' }] : [],
    ...grades.some(grade => isOnEffect(grade, 'grain')) ? [{ id: 'grain', name: 'Grão de filme', why: 'olha a imagem já pronta' }] : [],
  ]
}
