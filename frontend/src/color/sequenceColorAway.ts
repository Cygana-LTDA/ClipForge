import type { SequenceDocument, SequenceRevision } from '../sequence/base/sequenceAssembly'
import type { MarkSource } from './ColorMarker'
import { currentFinish } from '../sequence/base/sequenceFinishForm.ts'
import { gradeText, gradeToSave, isConversion, isOn, picturedAt, lengthOf, sequenceGrade, usesOldColors } from './sequenceColor.ts'
import type { ColorCapabilities, Grade } from './sequenceColor'
import type { RecordingColor } from './sequenceColorApi'
import { measureRefusal } from './sequenceColorAuto.ts'

/**
 * The shot of reference that is in another project, as when two cameras filmed the scene (docs/index.html#cor-outro-projeto). It is a saved version, which never
 * changes, and nothing here writes in that project.
 */
export type Away = { projectId: string; project: string; revisionId: string; segmentId: string; title: string; source: MarkSource
  /** The person said that this recording, which looks like Log, is not. */
  notLog?: boolean }

const settingsOf = (document: SequenceDocument, id: string) => currentFinish('finish-video', document, id, [])
/** The segments of a version, by the names that its own project shows. */
export const segmentsOf = (document: SequenceDocument) => document.segments.map(({ id, label }, index) =>
  ({ id, title: `${index + 1} · ${label}`, refusal: measureRefusal(document, id, usesOldColors(settingsOf(document, id)?.settings)) }))

/**
 * @param over The colour of the whole sequence that is open here, as it is written in the document. The same one over both videos stays out of the comparison on the
 * two sides, so the picture does not have it either.
 */
export function awayOf(project: { id: string; name: string }, { revision, document }: SequenceRevision, segmentId: string, over: string | null): Away {
  const segment = document.segments.find(({ id }) => id === segmentId)!
  const finish = settingsOf(document, segmentId)
  const written = (grade: Grade | null | undefined) => { const kept = grade && gradeToSave(grade); return kept ? JSON.stringify(kept) : null }
  const whole = sequenceGrade(document, [])
  const [own, top] = [written(finish?.settings.grade), whole && over && gradeText(whole) === gradeText(JSON.parse(over) as Grade) ? null : written(whole)]
  const { startFrame } = segment
  const base = `/projects/${project.id}/sequence/revisions/${revision.id}/segments/${segmentId}/color/frame?frame=`
  return {
    projectId: project.id, project: project.name, revisionId: revision.id, segmentId, title: segmentsOf(document).find(({ id }) => id === segmentId)!.title,
    source: { startFrame, length: lengthOf(segment), at: Math.floor(lengthOf(segment) / 2), frame: at => picturedAt(document, segmentId, startFrame + at),
      url: at => (own || top ? { url: `${base}${at}&clock=${(finish?.offset ?? 0) + at - startFrame}`, colors: `{"segment":${own},"sequence":${top}}` } : { url: `${base}${at}` }) },
  }
}

/**
 * What the recording of that project still needs before it can be a reference: a conversion, or in doubt the word of whoever filmed it. The server refuses without it;
 * said here, nobody marks regions in vain.
 */
export function awayConversion({ hint, source }: Pick<RecordingColor, 'hint' | 'source'>, document: SequenceDocument, segmentId: string, known: ColorCapabilities): 'needed' | 'doubt' | null {
  if (!hint || settingsOf(document, segmentId)?.settings.grade?.layers.some(layer => isOn(layer) && isConversion(layer, known))) return null
  return hint.type === 'hdr' || source.transfer === 'vlog' ? 'needed' : 'doubt'
}
