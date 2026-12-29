import { useCallback, useEffect, useMemo, useState } from 'react'
import { RequestError, request } from '../../shared/projectMedia'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { readWords } from '../base/spokenWords'
import type { SpokenWord } from '../base/spokenWords'
import type { CutEdit } from './stagePlan'

/** The saved cuts never change, so each clip is asked for once while the page is open. */
const clips = new Map<string, Promise<[string, CutEdit][]>>()
function editsOf(clipId: string) {
  const known = clips.get(clipId) ?? request<{ id: string; document: CutEdit }[]>(`/clips/${clipId}/edit-revisions`).then(all => all.map(({ id, document }): [string, CutEdit] => [id, document]))
  clips.set(clipId, known)
  known.catch(() => clips.delete(clipId))
  return known
}

/** What the version only names, and the stage has to read: the cuts that its segments came from, and the words that the music goes down for. `transcripts`: the address of the ones of a saved version. */
export function useStageParts(document: SequenceDocument, transcripts: string) {
  const [edits, setEdits] = useState<ReadonlyMap<string, CutEdit>>(new Map())
  const [words, setWords] = useState<ReadonlyMap<string, SpokenWord[]>>(new Map())
  /** `away`: the server did not answer. `refused`: it did, and asking again changes nothing. */
  const [failed, setFailed] = useState<'' | 'away' | 'refused'>('')
  const [turn, setTurn] = useState(0)
  const retry = useCallback(() => { setFailed(''); setTurn(last => last + 1) }, [])
  const why = (reason: unknown) => reason instanceof RequestError ? 'refused' : 'away'
  const cuts = [...new Set(document.segments.flatMap(({ clipId, editRevisionId }) => clipId && editRevisionId ? [clipId] : []))].sort().join()
  const spoken = document.assembly?.music?.duckDb ? [...new Set(document.segments.flatMap(({ transcript }) => transcript ? [transcript.revisionId] : []))].sort().join() : ''
  useEffect(() => {
    let here = true
    if (cuts) Promise.all(cuts.split(',').map(editsOf)).then(all => { if (here) { setEdits(new Map(all.flat())); setFailed('') } }, reason => { if (here) setFailed(why(reason)) })
    return () => { here = false }
  }, [cuts, turn])
  useEffect(() => {
    let here = true
    if (spoken) Promise.all(spoken.split(',').map(async id => { const reading = readWords(transcripts, id); await reading.whole; return [id, reading.words] as const }))
      .then(all => { if (here) setWords(new Map(all)) }, reason => { if (here) setFailed(why(reason)) })
    return () => { here = false }
  }, [spoken, transcripts, turn])
  return useMemo(() => ({ edits, words, failed, retry }), [edits, words, failed, retry])
}
