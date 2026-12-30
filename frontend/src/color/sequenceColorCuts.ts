import { request } from '../shared/projectMedia'
import type { Operation, SequenceDocument, VideoFinish } from '../sequence/base/sequenceAssembly'
import { currentFinish } from '../sequence/base/sequenceFinishForm'
import { cutFinish } from './sequenceColor'

export type Screen = { width: number; height: number }
type CutRevision = { id: string; document: Parameters<typeof cutFinish>[0] }

/**
 * The framing of the segments that came from a cut (docs/index.html#cor-tela). A cut keeps it in its own revision, and the first finishing of the segment has to
 * repeat it. It is read when the segment is chosen, so that letting go of a control has nothing to wait for.
 */
export class CutFramings {
  private readonly made = new Map<string, Promise<CutRevision[]>>()
  /** The ones that arrived, by the revision of the cut. */
  private readonly known = new Map<string, CutRevision>()

  /** The cut that has to be read before this segment is saved, or null. */
  private waits(document: SequenceDocument, id: string | null, batch: Operation[]) {
    const segment = document.segments.find(item => item.id === id)
    return segment?.editRevisionId && segment.clipId && !currentFinish('finish-video', document, segment.id, batch) ? { clipId: segment.clipId, revisionId: segment.editRevisionId } : null
  }

  async read(document: SequenceDocument, ids: readonly (string | null)[], batch: Operation[]) {
    await Promise.all(ids.map(async id => {
      const cut = this.waits(document, id, batch)
      if (!cut || this.known.has(cut.revisionId)) return
      const reading = this.made.get(cut.clipId) ?? request<CutRevision[]>(`/clips/${cut.clipId}/edit-revisions`)
      this.made.set(cut.clipId, reading)
      try { for (const revision of await reading) this.known.set(revision.id, revision) } catch (reason) { this.made.delete(cut.clipId); throw reason }
      if (!this.known.has(cut.revisionId)) { this.made.delete(cut.clipId); throw new Error('A versão do corte deste trecho não foi encontrada, e sem ela o enquadramento se perderia.') }
    }))
  }

  /** Undefined when the segment needs none, and null while it was not read. */
  of(document: SequenceDocument, id: string | null, batch: Operation[], screen: Screen): VideoFinish | undefined | null {
    const cut = this.waits(document, id, batch)
    if (!cut) return undefined
    const saved = this.known.get(cut.revisionId)
    return saved ? cutFinish(saved.document, screen, document.original) : null
  }
}
