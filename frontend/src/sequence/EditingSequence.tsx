import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { readLocation, subscribeLocation } from '../shared/navigation'
import { isRefusal, request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import { useActivityArea, useEditorActivity } from '../shared/editorActivity'
import EditorActivityStatus from '../shared/EditorActivityStatus'
import SequenceRevisionView from './SequenceRevisionView'
import type { SequenceDocks } from './SequenceTimeline'
import SequenceVersionForm from './SequenceVersionForm'
import SourcePiecesPanel from './SourcePiecesPanel'
import { editSelection, revisionLink } from './sequenceVersions'
import { useSequenceCapabilities } from './base/useSequenceScreen'
import './EditingSequence.css'

type SequenceState = { id: string | null; currentRevisionId: string | null; history: RevisionInfo[] }

export default function EditingSequence({ projectId, clips, docks, onInspectSource }: {
  projectId: string; clips: Clip[]; docks: SequenceDocks; onInspectSource: (start: number, end: number) => void
}) {
  const path = `/projects/${projectId}/sequence`
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const requested = new URL(location).searchParams.get('sequenceRevision') || ''
  const [state, setState] = useState<SequenceState | null>(null)
  const [loadFailure, setLoadFailure] = useState('')
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const panel = useRef<HTMLElement>(null)
  const record = useEditorActivity('sequence', projectId)
  const capabilities = useSequenceCapabilities(path)

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const data = await request<SequenceState>(path, { signal })
      if (signal?.aborted) return
      setState(data)
      setLoadFailure('')
    } catch (reason) {
      if (!signal?.aborted) setLoadFailure((reason as Error).message)
    }
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  const directLink = Boolean(requested)
  useEffect(() => {
    if (directLink) {
      panel.current?.scrollIntoView({ block: 'start' })
      panel.current?.focus({ preventScroll: true })
    }
  }, [directLink, requested])

  async function save() {
    await load()
    setNotice('Versão salva no histórico.')
  }

  async function select(id: string) {
    if (!state?.currentRevisionId) return
    setPending(true)
    setNotice('')
    try {
      await request<SequenceRevision>(path + '/current', editSelection('PUT', {
        revisionId: id, expectedCurrentRevisionId: state.currentRevisionId,
      }))
      record('command', 'select-version', state.currentRevisionId)
      await load()
      setNotice('Versão atualizada.')
    } catch (reason) {
      if (isRefusal(reason)) record('refusal', 'select-version', state.currentRevisionId)
      setLoadFailure((reason as Error).message)
    } finally { setPending(false) }
  }

  const viewed = requested || state?.currentRevisionId || ''
  const history = new Map(state?.history.map(version => [version.id, version]))
  const knownRevision = history.has(viewed)
  useActivityArea(panel, 'sequence', projectId, knownRevision ? viewed : null)
  // The docks are outside the panel, and work on them is work on the sequence too.
  useActivityArea(useMemo(() => ({ current: docks.timeline }), [docks]), 'sequence', projectId, knownRevision ? viewed : null)
  useActivityArea(useMemo(() => ({ current: docks.inspector }), [docks]), 'sequence', projectId, knownRevision ? viewed : null)
  let effective = history.get(viewed)
  while (effective?.restoredFromRevisionId) effective = history.get(effective.restoredFromRevisionId)

  return <section ref={panel} className="card sequence-panel" id="editing-sequence" tabIndex={-1} aria-labelledby="sequence-title">
    <header className="sequence-heading">
      <h2 id="sequence-title">Sequência de edição</h2>
      {state?.history.length ? <a href={revisionLink(projectId)}>Abrir versão atual</a> : null}
    </header>
    {loadFailure && <div className="sequence-feedback">
      <p role="alert">{loadFailure}</p>
      <button type="button" className="secondary" onClick={() => void load()}>Recarregar histórico</button>
    </div>}
    {notice && <p className="sequence-status" role="status">{notice}</p>}
    {!state && !loadFailure && <p role="status">Carregando histórico da sequência…</p>}
    {state && <>
      {state.history.length > 0 && <details className="sequence-history" open>
        <summary>Histórico de versões</summary>
        <ol aria-label="Versões da sequência">
          {state.history.map(version => <li key={version.id}>
            <a href={revisionLink(projectId, version.id)} aria-current={version.id === viewed ? 'true' : undefined}>
              v{version.number} · {version.name}
            </a>
            <small>{version.restoredFromRevisionId
              ? `Restaura a v${history.get(version.restoredFromRevisionId)?.number ?? '—'}`
              : version.parentRevisionId && `Derivada da v${history.get(version.parentRevisionId)?.number ?? '—'}`}</small>
            {version.id === state.currentRevisionId ? <span className="sequence-current">Atual</span> :
              <button type="button" className="mini-button" disabled={pending} aria-label={`Definir versão ${version.number} como atual`}
                onClick={() => void select(version.id)}>Definir como atual</button>}
          </li>)}
        </ol>
      </details>}
      {pending && <p role="status">Selecionando versão…</p>}
      {viewed && !knownRevision && <p role="alert">Esta versão não está no histórico do projeto. <a href={revisionLink(projectId)}>Abrir sequência do projeto</a></p>}
      {viewed && knownRevision && <SequenceRevisionView key={viewed} path={path} id={viewed}
        projectId={projectId} docks={docks} current={state.currentRevisionId} clips={clips} history={state.history} capabilities={capabilities} canUndo={Boolean(effective?.parentRevisionId)}
        onReload={load} onSaved={save} onActivity={record} onInspectSource={onInspectSource} />}
      {!viewed && <>
        <p>Ainda não há versões da sequência.</p>
        <SequenceVersionForm path={path} projectId={projectId} current={state.currentRevisionId} clips={clips} capabilities={capabilities} onActivity={record} onSaved={save} />
      </>}
      <SourcePiecesPanel projectId={projectId} />
      <EditorActivityStatus surface="sequence" projectId={projectId} />
    </>}
  </section>
}
