import { useCallback, useEffect, useState } from 'react'
import { request } from '../shared/projectMedia'

type ClipRevision = { id: string; revisionNumber: number; isCurrent: boolean }

export default function SequenceCutVersions({ clipId, onAdd, canAdd }: {
  clipId: string; onAdd?: (revision: ClipRevision) => void; canAdd?: boolean
}) {
  const [revisions, setRevisions] = useState<ClipRevision[] | null>(null)
  const [id, setId] = useState('')
  const [error, setError] = useState('')
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const items = await request<ClipRevision[]>(`/clips/${clipId}/edit-revisions`, { signal })
      if (!signal?.aborted) { setRevisions(items); setError('') }
    } catch (reason) {
      if (!signal?.aborted) setError((reason as Error).message)
    }
  }, [clipId])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  if (error) return <div><p role="alert">{error}</p><button type="button" className="secondary" onClick={() => void load()}>Recarregar revisões do corte</button></div>
  if (!revisions) return <p role="status">Carregando revisões do corte…</p>
  if (!revisions.length) return <p>Este corte ainda não tem revisão salva. Abra <a href="#editing-renders">Cortes do projeto</a> e salve a edição.</p>
  const selected = revisions.find(revision => revision.id === id) ?? revisions.find(revision => revision.isCurrent) ?? revisions[0]
  return <>
    <label>Revisão do corte<select name="editRevisionId" value={selected.id} onChange={event => setId(event.target.value)}>
      {revisions.map(revision => <option value={revision.id} key={revision.id}>
        Revisão {revision.revisionNumber}{revision.isCurrent ? ' · atual' : ''}
      </option>)}
    </select></label>
    {onAdd && <button type="button" className="secondary" disabled={!canAdd} onClick={() => onAdd(selected)}>Adicionar à nova versão</button>}
  </>
}
