import type { AssemblyEntry, Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { currentFinish } from '../sequence/base/sequenceFinishForm.ts'
import { colorOperation } from './sequenceColor.ts'
import type { Grade } from './sequenceColor'
import type { CutFramings, Screen } from './sequenceColorCuts'

/** A colour to save: of a segment, or of the whole video when `id` is null. Without a `grade` the colour goes away. */
export type ColourToSave = { id: string | null; grade: Grade | null }

/** The operations that save these colours, or null while the framing of one of the segments was not read. */
export function colourOperations(document: SequenceDocument, colours: readonly ColourToSave[], batch: Operation[], framings: CutFramings, screen: Screen): Operation[] | null {
  const steps: Operation[] = []
  for (const { id, grade } of colours) {
    if (id === null) { steps.push({ op: 'grade-sequence', settings: grade }); continue }
    const framing = framings.of(document, id, batch, screen)
    if (framing === null) return null
    steps.push(colorOperation(document, id, batch, grade, framing))
  }
  return steps
}

/**
 * The version with these colours, for the screen to show before the server answers. Null for a version from before there was an assembly: only the server knows
 * how that one comes out.
 */
export function withColours(document: SequenceDocument, steps: readonly Operation[], batch: Operation[]): SequenceDocument | null {
  const { assembly } = document
  if (!assembly || steps.some(step => step.op === 'finish-video' && !assembly.segments.some(({ input }) => input.id === step.segmentId))) return null
  return { ...document, assembly: steps.reduce((made, step) => {
    if (step.op === 'grade-sequence') { const { grade: _, ...rest } = made; return step.settings ? { ...rest, grade: step.settings } : rest }
    if (step.op !== 'finish-video') return made
    return { ...made, segments: made.segments.map((entry): AssemblyEntry => (entry.input.id === step.segmentId
      ? { ...entry, videoFinish: { settings: step.settings!, offset: step.preserveClock ? currentFinish('finish-video', document, step.segmentId, batch)?.offset ?? 0 : 0 } } : entry)) }
  }, assembly) }
}
