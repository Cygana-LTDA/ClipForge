import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { flushSync } from 'react-dom'
import { beforeLeaving, readLocation, subscribeLocation } from '../shared/navigation'
import { isRefusal, reasonToTell, request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import type { RevisionInfo, SequenceRevision } from './base/sequenceAssembly'
import { useEditorActivity } from '../shared/editorActivity'
import EditorActivityStatus from '../shared/EditorActivityStatus'
import type { Written } from './changes/sequenceWriter'
import { DeskActivity, Docked, ShelfPanel } from './desk/DeskPanel'
import { useDesk } from './desk/sequenceDesk'
import ToolButton from './tools/ToolButton'
import SequenceHistory from './SequenceHistory'
import SequenceRevisionView from './SequenceRevisionView'
import SequenceVersionForm from './SequenceVersionForm'
import SourcePiecesPanel from './SourcePiecesPanel'
import { editSelection, followVersion, revisionLink, showVersion } from './sequenceVersions'
import { useSequenceCapabilities } from './base/useSequenceScreen'
import './EditingSequence.css'

type SequenceState = { id: string | null; currentRevisionId: string | null; history: RevisionInfo[] }

/** The sequence of a project: which version is on screen, and the panels about all of them. It draws nothing where it is: everything goes to the desk. */
export default function EditingSequence({ projectId, clips, codec }: { projectId: string; clips: Clip[]; codec: string }) {
  const path = `/projects/${projectId}/sequence`
  const desk = useDesk()
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const requested = new URL(location).searchParams.get('sequenceRevision') || ''
  const [state, setState] = useState<SequenceState | null>(null)
  /** Changes when the current version is another one that this screen did not write: then the screen starts again from it. */
  const [turn, setTurn] = useState(0)
  const [loadFailure, setLoadFailure] = useState('')
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const record = useEditorActivity('sequence', projectId)
  const capabilities = useSequenceCapabilities(path)

  // What the server said last, for what goes on after the changes were saved on the way.
  const latest = useRef<SequenceState | null>(null)
  const load = useCallback(async (signal?: AbortSignal, asks = false) => {
    try {
      const data = await request<SequenceState>(path, { signal })
      if (signal?.aborted) return
      setLoadFailure('')
      const show = () => {
        if (latest.current && data.currentRevisionId !== latest.current.currentRevisionId) setTurn(turn => turn + 1)
        latest.current = data
        setState(data)
      }
      // The changes that wait start from the version that was current. When it is not any more, they go away with it.
      if (asks && data.currentRevisionId !== latest.current?.currentRevisionId) beforeLeaving(show, { overtaken: true })
      else show()
    } catch (reason) {
      if (!signal?.aborted) setLoadFailure(reasonToTell(reason))
    }
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  // What was done is said for a while and gives its line back to the screen. What went wrong stays.
  useEffect(() => {
    if (!notice) return
    const timer = window.setTimeout(() => setNotice(''), 8000)
    return () => window.clearTimeout(timer)
  }, [notice])

  async function save() {
    await load()
    setNotice('Versão gravada.')
  }

  /** The screen wrote a version, and goes on from it without starting again: nothing blinks, and what was chosen or typed is still there. */
  function written(revision: RevisionInfo, how: Written) {
    const before = latest.current
    if (!before) return
    const next = { ...before, id: before.id, currentRevisionId: revision.id, history: [revision, ...before.history] }
    // The version and the address change in the same drawing. Between one and the other, this version would look like an old one.
    flushSync(() => {
      latest.current = next
      setState(next)
      if (how === 'apply') showVersion(projectId, revision.id, readLocation())
      else followVersion(projectId, before.currentRevisionId, revision.id)
      setNotice(how === 'apply' ? 'Versão gravada.' : '')
      setLoadFailure('')
    })
  }

  async function select(id: string) {
    const current = latest.current?.currentRevisionId
    if (!current) return
    setPending(true)
    setNotice('')
    const from = readLocation()
    try {
      await request<SequenceRevision>(path + '/current', editSelection('PUT', {
        revisionId: id, expectedCurrentRevisionId: current,
      }))
      record('command', 'select-version', current)
      await load()
      // The screen goes to the version that was asked for. Staying would leave it on one that can no longer be changed.
      showVersion(projectId, id, from)
      setNotice('Esta é a versão atual agora.')
    } catch (reason) {
      if (isRefusal(reason)) record('refusal', 'select-version', current)
      setLoadFailure((reason as Error).message)
    } finally { setPending(false) }
  }

  const viewed = requested || state?.currentRevisionId || ''
  const known = Boolean(state?.history.some(version => version.id === viewed))
  const empty = state !== null && !viewed
  const { setVersion } = desk
  useEffect(() => { if (empty) setVersion({ kind: 'none' }) }, [empty, setVersion])
  const start = <div className="sequence-start"><p>Ainda não há nenhuma montagem deste vídeo.</p>
    <ToolButton id="new-version" name="Começar uma montagem" main onClick={() => desk.openTool('new-version')} /></div>

  return <>
    <DeskActivity projectId={projectId} revisionId={known ? viewed : null} />
    {(loadFailure || notice || pending) && <Docked to="pending"><div className="sequence-feedback">
      {loadFailure ? <><p role="alert">{loadFailure}</p>
        <button type="button" className="secondary" onClick={() => void load(undefined, true)}>Recarregar as versões</button></>
        : <p role="status">{pending ? 'Trocando de versão…' : notice}</p>}
    </div></Docked>}
    {!state && !loadFailure && <Docked to="timeline"><p className="timeline-empty" role="status">Abrindo a montagem…</p></Docked>}
    {((!state && loadFailure) || (viewed && state && !known)) && <Docked to="stage"><p>A montagem não abriu. A gravação está em «Original».</p></Docked>}
    {state && <>
      <ShelfPanel tool="history"><SequenceHistory projectId={projectId} versions={state.history} viewed={viewed} current={state.currentRevisionId} busy={pending} onSelect={id => beforeLeaving(() => void select(id))} /></ShelfPanel>
      {viewed && !known && <Docked to="timeline"><p className="timeline-empty" role="alert">Esta versão não está no histórico do projeto. <a href={revisionLink(projectId)}>Abrir a montagem do projeto</a></p></Docked>}
      {viewed && known && <SequenceRevisionView key={viewed === state.currentRevisionId ? `current ${turn}` : viewed} path={path} id={viewed} projectId={projectId} current={state.currentRevisionId} clips={clips} history={state.history}
        capabilities={capabilities} busy={pending} onReload={() => load(undefined, true)} onSaved={save} onWritten={written} onActivity={record} onRestore={() => void select(viewed)} />}
      {empty && <>
        {(['timeline', 'color', 'review'] as const).map(dock => <Docked key={dock} to={dock}>{start}</Docked>)}
        <Docked to="options"><p>As opções do que você escolher na linha do tempo aparecem aqui.</p></Docked>
        <ShelfPanel tool="new-version">
          <SequenceVersionForm path={path} projectId={projectId} current={state.currentRevisionId} clips={clips} capabilities={capabilities} onActivity={record} onSaved={save} />
        </ShelfPanel>
      </>}
    </>}
    <ShelfPanel tool="source"><SourcePiecesPanel projectId={projectId} codec={codec} /></ShelfPanel>
    <ShelfPanel tool="activity"><EditorActivityStatus surface="sequence" projectId={projectId} open /></ShelfPanel>
  </>
}
