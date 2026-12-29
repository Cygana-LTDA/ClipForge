import { request } from '../../shared/projectMedia'

export type SpokenWord = { startSeconds: number; endSeconds: number }
const page = 200
type Reading = { words: SpokenWord[]; whole: Promise<void> }
/** The words of a transcript revision never change, so they are read once for each. */
const read = new Map<string, Reading>()

/** The words of a revision, a page at a time: `words` grows while they arrive. `path`: the transcripts of a version. A failure is asked again by the next one. */
export function readWords(path: string, revisionId: string): Reading {
  const known = read.get(revisionId)
  if (known) return known
  const words: SpokenWord[] = []
  const whole = (async () => {
    for (let more = true; more;) {
      const next = await request<{ words: SpokenWord[] }>(`${path}/${revisionId}/words?startIndex=${words.length}&count=${page}`)
      words.push(...next.words)
      more = next.words.length === page
    }
  })()
  const reading = { words, whole }
  read.set(revisionId, reading)
  whole.catch(() => { if (read.get(revisionId) === reading) read.delete(revisionId) })
  return reading
}
