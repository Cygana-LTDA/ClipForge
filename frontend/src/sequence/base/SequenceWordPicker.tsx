import { useCallback, useEffect, useState } from 'react'
import { request } from '../../shared/projectMedia'
import type { TranscriptPin } from './sequenceAssembly'
import { clockText } from './sequenceTime'

type Transcript = { id: string; contentHash: string; wordCount: number; isCurrent: boolean }
type Word = { index: number; startSeconds: number; endSeconds: number; text: string }
const pageSize = 40

/**
 * Words of the transcript, chosen by touching them. The form carries their indexes, which are the authority on time; the numbers are only
 * under «Detalhes técnicos», for whoever got them from an agent.
 */
export default function SequenceWordPicker({ path, pin, single = false, range = true }: {
  path: string; pin?: TranscriptPin | null; single?: boolean; range?: boolean
}) {
  const [revisions, setRevisions] = useState<Transcript[] | null>(null)
  const [choice, setChoice] = useState('')
  const [page, setPage] = useState<{ id: string; from: number; words: Word[] } | null>(null)
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [error, setError] = useState('')
  const [asked, setAsked] = useState(0)
  const selected = revisions?.find(revision => revision.id === (pin?.revisionId || choice)) ?? (!pin ? revisions?.[0] : undefined)
  const id = selected?.id
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const data = await request<Transcript[]>(path, { signal })
      if (!signal?.aborted) { setRevisions(data); setError('') }
    } catch (reason) { if (!signal?.aborted) setError((reason as Error).message) }
  }, [path])
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])
  useEffect(() => {
    if (!id || !range) return
    const controller = new AbortController()
    void request<{ words: Word[] }>(`${path}/${id}/words?startIndex=${asked}&count=${pageSize}`, { signal: controller.signal })
      .then(({ words }) => { setPage({ id, from: asked, words }); setError('') })
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [path, id, range, asked])

  function pick(index: number) {
    const start = Number(first)
    // The first touch marks the beginning and the second the end; one more starts again.
    if (single || first === '' || last !== '' || index < start) { setFirst(String(index)); setLast('') }
    else setLast(String(index))
  }
  const inside = (index: number) => first !== '' && index >= Number(first) && index <= Number(last || first)

  if (!revisions) return error ? <div className="assembly-actions"><p role="alert">{error}</p><button type="button" className="secondary" onClick={() => void load()}>Tentar de novo</button></div>
    : <p role="status">Carregando a fala…</p>
  if (!selected) return <p>Não há transcrição para este trecho. Abra «Fala» e transcreva o vídeo.</p>
  const loaded = page?.id === id && page?.from === asked
  return <div className="assembly-fields">
    <input type="hidden" name="transcriptRevisionId" value={selected.id} />
    <input type="hidden" name="contentHash" value={selected.contentHash} />
    {error && <p role="alert">{error}</p>}
    {range && <>
      <p>{single ? 'Toque na palavra.' : 'Toque na primeira palavra e depois na última.'}</p>
      {loaded ? <div className="assembly-words" role="group" aria-label="Palavras ditas">{page.words.map(word => <button type="button" key={word.index} aria-pressed={inside(word.index)}
        aria-label={`${word.text}, ${clockText(word.startSeconds * 30)}`} title={clockText(word.startSeconds * 30)} onClick={() => pick(word.index)}>{word.text}</button>)}</div>
        : !error && <p role="status">Carregando palavras…</p>}
      {selected.wordCount > pageSize && <div className="assembly-actions">
        <button type="button" className="secondary" disabled={!loaded || asked === 0} onClick={() => setAsked(asked - pageSize)}>Palavras anteriores</button>
        <button type="button" className="secondary" disabled={!loaded || asked + pageSize >= selected.wordCount} onClick={() => setAsked(asked + pageSize)}>Próximas palavras</button>
      </div>}
    </>}
    <details className="technical" open={range && !loaded && Boolean(error)}>
      <summary>Detalhes técnicos</summary>
      <label>Transcrição usada<select value={selected.id} disabled={Boolean(pin)} onChange={event => { setChoice(event.target.value); setAsked(0); setFirst(''); setLast('') }}>
        {(pin ? [selected] : revisions).map(revision => <option key={revision.id} value={revision.id}>
          {revision.isCurrent ? 'Atual · ' : ''}{revision.id} · {revision.wordCount} palavras
        </option>)}
      </select></label>
      {range && <div className="assembly-pair">
        <label>{single ? 'Número da palavra' : 'Número da primeira palavra'}<input type="number" min={0} max={selected.wordCount - 1} name="startWordIndex" value={first} onChange={event => setFirst(event.target.value)} /></label>
        {!single && <label>Número da última palavra<input type="number" min={0} max={selected.wordCount - 1} name="endWordIndex" value={last || first} onChange={event => setLast(event.target.value)} /></label>}
      </div>}
    </details>
  </div>
}
