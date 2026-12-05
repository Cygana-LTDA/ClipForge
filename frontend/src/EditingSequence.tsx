import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { FormEvent } from 'react'
import { navigate, projectPath, readLocation, subscribeLocation } from './navigation'
import { request } from './projectMedia'
import type { Clip } from './projectMedia'
import './EditingSequence.css'

type RevisionInfo = { id: string; parentRevisionId: string | null; number: number; name: string }
type SequenceState = { id: string | null; currentRevisionId: string | null; history: RevisionInfo[] }
type SegmentInput = { id: string; editRevisionId: string | null }
type Segment = SegmentInput & { clipId: string | null; label: string; sourceStartSeconds: number; sourceEndSeconds: number }
type TimeBase = { numerator: number; denominator: number }
type SourceStream = { index: number; kind: 'video' | 'audio'; timeBase: TimeBase; sampleRate: number | null }
type SourceRange = { streamIndex: number; startPts: number; endPts: number }
type TrackKind = 'video' | 'audio' | 'captions'
type TrackItem = { id: string; segmentId: string; start: number; end: number; source: SourceRange | null; text: string | null }
type Track = { id: string; kind: TrackKind; unit: 'frame' | 'sample'; items: TrackItem[] }
type SequenceDocument = {
  durationFrames: number; frameRate: TimeBase; audioSampleRate: number; segments: Segment[]; tracks: Track[]
  source: { fileName: string; sha256: string; streams: SourceStream[] }
}
type SequenceRevision = { revision: RevisionInfo; document: SequenceDocument }
type ClipRevision = { id: string; revisionNumber: number; isCurrent: boolean }
type DraftSegment = SegmentInput & { label: string }

const trackLabels: Record<TrackKind, string> = { video: 'Vídeo', audio: 'Áudio', captions: 'Legendas' }
const seconds = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })
const editSelection = (method: 'POST' | 'PUT', body: object): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

function revisionLink(projectId: string, id?: string) {
  return projectPath(projectId) + (id ? '?sequenceRevision=' + encodeURIComponent(id) : '') + '#editing-sequence'
}

export default function EditingSequence({ projectId, clips, onInspectSource }: {
  projectId: string; clips: Clip[]; onInspectSource: (start: number, end: number) => void
}) {
  const path = `/projects/${projectId}/sequence`
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const requested = new URL(location).searchParams.get('sequenceRevision') || ''
  const [state, setState] = useState<SequenceState | null>(null)
  const [loadFailure, setLoadFailure] = useState('')
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const panel = useRef<HTMLElement>(null)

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
      await load()
      setNotice('Versão atualizada.')
    } catch (reason) {
      setLoadFailure((reason as Error).message)
    } finally { setPending(false) }
  }

  const viewed = requested || state?.currentRevisionId || ''
  const history = new Map(state?.history.map(version => [version.id, version.number]))
  const knownRevision = history.has(viewed)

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
            <small>{version.parentRevisionId && `Derivada da v${history.get(version.parentRevisionId) ?? '—'}`}</small>
            {version.id === state.currentRevisionId ? <span className="sequence-current">Atual</span> :
              <button type="button" className="mini-button" disabled={pending} aria-label={`Definir versão ${version.number} como atual`}
                onClick={() => void select(version.id)}>Definir como atual</button>}
          </li>)}
        </ol>
      </details>}
      {pending && <p role="status">Selecionando versão…</p>}
      {viewed && !knownRevision && <p role="alert">Esta versão não está no histórico do projeto. <a href={revisionLink(projectId)}>Abrir sequência do projeto</a></p>}
      {viewed && knownRevision && <RevisionView key={viewed} path={path} id={viewed}
        projectId={projectId} current={state.currentRevisionId} clips={clips} onSaved={save} onInspectSource={onInspectSource} />}
      {!viewed && <>
        <p>Ainda não há versões da sequência.</p>
        <VersionForm path={path} projectId={projectId} current={state.currentRevisionId} clips={clips} onSaved={save} />
      </>}
    </>}
  </section>
}

function RevisionView({ path, id, projectId, current, clips, onSaved, onInspectSource }: {
  path: string; id: string; projectId: string; current: string | null; clips: Clip[]; onSaved: () => Promise<void>
  onInspectSource: (start: number, end: number) => void
}) {
  const [data, setData] = useState<SequenceRevision | null>(null)
  const [failure, setFailure] = useState('')
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const response = await request<SequenceRevision>(`${path}/revisions/${id}`, { signal })
      if (!signal?.aborted) { setData(response); setFailure('') }
    } catch (reason) { if (!signal?.aborted) setFailure((reason as Error).message) }
  }, [path, id])

  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  if (failure) return <div className="sequence-feedback"><p role="alert">{failure}</p>
    <button type="button" className="secondary" onClick={() => void load()}>Recarregar versão</button></div>
  if (!data) return <p role="status">Carregando versão…</p>
  return <>
    <SequenceTimeline version={data} onInspectSource={onInspectSource} />
    <details className="sequence-new">
      <summary>Montar nova versão</summary>
      <VersionForm path={path} projectId={projectId} current={current} clips={clips} document={data.document} onSaved={onSaved} />
    </details>
  </>
}

function SequenceTimeline({ version, onInspectSource }: {
  version: SequenceRevision; onInspectSource: (start: number, end: number) => void
}) {
  const { document, revision } = version
  const [trackId, setTrackId] = useState(document.tracks[0].id)
  const [itemId, setItemId] = useState('')
  const fps = document.frameRate.numerator / document.frameRate.denominator
  const duration = document.durationFrames / fps
  const selectedTrack = document.tracks.find(track => track.id === trackId) ?? document.tracks[0]
  const selectedItem = selectedTrack.items.find(item => item.id === itemId) ?? selectedTrack.items[0]
  const relatedSegment = document.segments.find(segment => segment.id === selectedItem?.segmentId)
  const selectedStream = document.source.streams.find(stream => stream.index === selectedItem?.source?.streamIndex)
  const labels = new Map(document.segments.map(segment => [segment.id, segment.label]))
  const label = (item: TrackItem) => item.text ?? labels.get(item.segmentId) ?? ''

  return <section className="sequence-timeline" aria-labelledby="sequence-version-title">
    <header className="sequence-heading">
      <h3 id="sequence-version-title">v{revision.number} · {revision.name}</h3>
      <p>{document.durationFrames} quadros · {fps} fps · saída de áudio {document.audioSampleRate / 1000} kHz</p>
    </header>
    <div className="sequence-chart" aria-hidden="true">
      <div className="sequence-ruler"><span>0 s</span><span>{seconds.format(duration / 2)} s</span><span>{seconds.format(duration)} s</span></div>
      {document.tracks.map(track => {
        const units = track.unit === 'sample' ? duration * document.audioSampleRate : document.durationFrames
        return <div key={track.id} className="sequence-lane" data-kind={track.kind}>
          <span>{trackLabels[track.kind]}</span>
          <div className="sequence-lane-body">
            {track.items.map(item => <div key={item.id} className="sequence-bar" title={label(item)} data-selected={item.id === selectedItem?.id}
              style={{ left: `${100 * item.start / units}%`, width: `${100 * (item.end - item.start) / units}%` }}>{label(item)}</div>)}
          </div>
        </div>
      })}
    </div>
    <div className="sequence-inspector">
      <label>Inspecionar faixa
        <select value={trackId} onChange={event => { setTrackId(event.target.value); setItemId('') }}>
          {document.tracks.map(track => <option value={track.id} key={track.id}>{trackLabels[track.kind]}</option>)}
        </select>
      </label>
      {selectedItem ? <label>Item da faixa
        <select value={selectedItem.id} onChange={event => setItemId(event.target.value)}>
          {selectedTrack.items.map((item, index) => <option value={item.id} key={item.id}>{index + 1} · {label(item)}</option>)}
        </select>
      </label> : <p>Faixa sem itens nesta versão.</p>}
      {selectedItem && <dl className="sequence-times">
        <div><dt>Saída (fim exclusivo)</dt><dd>{selectedItem.start} a {selectedItem.end} {selectedTrack.unit === 'sample' ? 'amostras' : 'quadros'}</dd></div>
        {selectedItem.source && selectedStream && <div><dt>PTS na fonte</dt><dd>
          {selectedItem.source.startPts} a {selectedItem.source.endPts} · {selectedStream.timeBase.numerator}/{selectedStream.timeBase.denominator} s por tick
          {selectedStream.sampleRate && ` · ${selectedStream.sampleRate} Hz na fonte`}
        </dd></div>}
        {relatedSegment && <div><dt>Intervalo no original</dt><dd>{seconds.format(relatedSegment.sourceStartSeconds)} a {seconds.format(relatedSegment.sourceEndSeconds)} s</dd></div>}
        {selectedItem.text && <div><dt>Legenda</dt><dd>{selectedItem.text}</dd></div>}
      </dl>}
      {relatedSegment && <button type="button" className="secondary sequence-source-button"
        onClick={() => onInspectSource(relatedSegment.sourceStartSeconds, relatedSegment.sourceEndSeconds)}>Ver trecho no original</button>}
    </div>
    <details className="sequence-source">
      <summary>Identidade do original</summary>
      <p>{document.source.fileName}</p><code>{document.source.sha256}</code>
    </details>
  </section>
}

function VersionForm({ path, projectId, current, clips, document, onSaved }: {
  path: string; projectId: string; current: string | null; clips: Clip[]; document?: SequenceDocument; onSaved: () => Promise<void>
}) {
  const [mode, setMode] = useState(document?.segments[0].editRevisionId ? 'clips' : 'original')
  const [draft, setDraft] = useState<DraftSegment[]>(() => document?.segments.filter(segment => segment.editRevisionId) ?? [])
  const [clipId, setClipId] = useState('')
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const originalId = useRef(document?.segments.find(segment => !segment.editRevisionId)?.id)
  const lastRequest = useRef<{ content: string; id: string } | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = String(new FormData(event.currentTarget).get('versionName') ?? '').trim()
    if (!name) { setFailure('Informe um nome para a versão.'); return }
    originalId.current ??= crypto.randomUUID()
    const segments: SegmentInput[] = mode === 'clips'
      ? draft.map(({ id, editRevisionId }) => ({ id, editRevisionId })) : [{ id: originalId.current, editRevisionId: null }]
    const body = { expectedCurrentRevisionId: current, name, segments }
    const content = JSON.stringify(body)
    if (lastRequest.current?.content !== content) lastRequest.current = { content, id: crypto.randomUUID() }
    setFailure('')
    setBusy(true)
    const from = readLocation()
    try {
      const saved = await request<SequenceRevision>(path + '/revisions', editSelection('POST', { ...body, requestId: lastRequest.current.id }))
      await onSaved()
      navigate(revisionLink(projectId, saved.revision.id), from)
    } catch (reason) { setFailure((reason as Error).message) }
    finally { setBusy(false) }
  }

  return <form className="sequence-form" onSubmit={submit}>
    <fieldset disabled={busy}>
      <label>Nome da versão<input name="versionName" required maxLength={120} /></label>
      <label>Conteúdo da versão<select value={mode} onChange={event => setMode(event.target.value)}>
        <option value="original">Original inteiro</option><option value="clips" disabled={!clips.length}>Revisões salvas de cortes</option>
      </select></label>
      {mode === 'clips' && <>
        <label>Corte do projeto<select value={clipId} onChange={event => setClipId(event.target.value)}>
          <option value="">Escolher corte</option>
          {clips.map(clip => <option value={clip.id} key={clip.id}>{clip.sequenceNumber} · {clip.title}</option>)}
        </select></label>
        {clipId && <CutVersions key={clipId} clipId={clipId} canAdd={draft.length < 50} onAdd={revision => {
          const title = clips.find(clip => clip.id === clipId)?.title ?? ''
          setDraft(previous => [...previous, { id: crypto.randomUUID(), editRevisionId: revision.id, label: `${title} · revisão ${revision.revisionNumber}` }])
        }} />}
        {draft.length > 0 && <ol className="sequence-draft" aria-label="Ordem dos cortes na nova versão">
          {draft.map((segment, index) => <li key={segment.id}>
            <span>{segment.label}</span>
            <button type="button" className="mini-button" aria-label={`Remover trecho ${index + 1} da nova versão`}
              onClick={() => setDraft(previous => previous.filter(candidate => candidate.id !== segment.id))}>Remover</button>
          </li>)}
        </ol>}
      </>}
      <button type="submit" className="primary" disabled={mode === 'clips' && !draft.length}>Salvar versão</button>
    </fieldset>
    {busy && <p role="status">Verificando o original e salvando a versão…</p>}
    {failure && <p role="alert">{failure}</p>}
  </form>
}

function CutVersions({ clipId, onAdd, canAdd }: { clipId: string; onAdd: (revision: ClipRevision) => void; canAdd: boolean }) {
  const [revisions, setRevisions] = useState<ClipRevision[] | null>(null)
  const [id, setId] = useState('')
  const [error, setError] = useState('')
  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const items = await request<ClipRevision[]>(`/clips/${clipId}/edit-revisions`, { signal })
      if (!signal?.aborted) { setRevisions(items); setError('') }
    } catch (reason) { if (!signal?.aborted) setError((reason as Error).message) }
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
    <label>Revisão do corte<select value={selected.id} onChange={event => setId(event.target.value)}>
      {revisions.map(revision => <option value={revision.id} key={revision.id}>
        Revisão {revision.revisionNumber}{revision.isCurrent ? ' · atual' : ''}
      </option>)}
    </select></label>
    <button type="button" className="secondary" disabled={!canAdd} onClick={() => onAdd(selected)}>Adicionar à nova versão</button>
  </>
}
