import { useCallback, useEffect, useState } from 'react'
import { request } from '../../shared/projectMedia'
import type { TranscriptPin } from './sequenceAssembly'

type Transcript = { id: string; contentHash: string; wordCount: number; isCurrent: boolean }
type Words = { words: { index: number; startSeconds: number; endSeconds: number; text: string }[] }
const pageSize = 20

export default function SequenceWordPicker({ path, pin, single = false, range = true }: {
  path: string; pin?: TranscriptPin | null; single?: boolean; range?: boolean
}) {
  const [revisions, setRevisions] = useState<Transcript[] | null>(null)
  const [choice, setChoice] = useState('')
  const [startIndex, setStartIndex] = useState(0)
  const [list, setList] = useState<Words | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const selected = revisions?.find(revision => revision.id === (pin?.revisionId || choice)) ?? (!pin ? revisions?.[0] : undefined)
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

  async function show(index: number) {
    if (!selected) return
    setLoading(true)
    setError('')
    try {
      const data = await request<Words>(`${path}/${selected.id}/words?startIndex=${index}&count=${pageSize}`)
      setStartIndex(index)
      setList(data)
    } catch (reason) { setError((reason as Error).message) }
    finally { setLoading(false) }
  }

  return <div className="assembly-fields">
    {error && <p role="alert">{error}</p>}
    {!revisions && (error ? <button type="button" className="secondary" onClick={() => void load()}>Recarregar transcrições</button>
      : <p role="status">Carregando transcrições…</p>)}
    {revisions && !selected && <p>Nenhuma revisão de transcrição compatível está disponível para este trecho.</p>}
    {selected && <>
      <label>Revisão da transcrição<select value={selected.id} disabled={Boolean(pin) || loading}
        onChange={event => { setChoice(event.target.value); setList(null); setStartIndex(0) }}>
        {(pin ? [selected] : revisions ?? []).map(revision => <option key={revision.id} value={revision.id}>
          {revision.isCurrent ? 'Atual · ' : ''}{revision.id} · {revision.wordCount} palavras
        </option>)}
      </select></label>
      <input type="hidden" name="transcriptRevisionId" value={selected.id} />
      <input type="hidden" name="contentHash" value={selected.contentHash} />
      {range && <div className="assembly-pair" key={selected.id}>
        <label>{single ? 'Índice da palavra' : 'Índice da primeira palavra'}
          <input type="number" min={0} max={selected.wordCount - 1} name="startWordIndex" required /></label>
        {!single && <label>Índice da última palavra<input type="number" min={0} max={selected.wordCount - 1} name="endWordIndex" required /></label>}
      </div>}
      {!list && <button type="button" className="secondary" disabled={loading} onClick={() => void show(0)}>Consultar palavras</button>}
      {loading && <p role="status">Carregando palavras…</p>}
      {list && <div>
        <ol start={startIndex} className="assembly-words" aria-label="Palavras indexadas">
          {list.words.map(word => <li key={word.index} value={word.index}>{word.text} · {word.startSeconds}–{word.endSeconds} s</li>)}
        </ol>
        <div className="assembly-actions">
          <button type="button" className="secondary" disabled={loading || startIndex === 0}
            onClick={() => void show(startIndex - pageSize)}>Palavras anteriores</button>
          <button type="button" className="secondary" disabled={loading || startIndex + pageSize >= selected.wordCount}
            onClick={() => void show(startIndex + pageSize)}>Próximas palavras</button>
        </div>
      </div>}
    </>}
  </div>
}
