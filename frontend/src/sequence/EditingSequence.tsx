import { useCallback, useEffect, useId, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { navigate, projectPath, readLocation, subscribeLocation } from '../shared/navigation'
import { API, isRefusal, request } from '../shared/projectMedia'
import type { Clip } from '../shared/projectMedia'
import { trackName } from './base/sequenceAssembly'
import type { RevisionInfo, SegmentInput, SequenceDocument, SequenceRevision, TrackItem } from './base/sequenceAssembly'
import { editorClientHeader, useActivityArea, useEditorActivity } from '../shared/editorActivity'
import type { RecordActivity } from '../shared/editorActivity'
import EditorActivityStatus from '../shared/EditorActivityStatus'
import SequenceAssemblyEditor from './SequenceAssemblyEditor'
import SequenceCutVersions from './SequenceCutVersions'
import SequencePictureFit from './base/SequencePictureFit'
import SequenceReview from './review/SequenceReview'
import SequenceReviewContext from './review/SequenceReviewContext'
import SourcePiecesPanel from './SourcePiecesPanel'
import { AssetCredits } from './base/SequenceAssetImport'
import { describeMusic, musicSeconds, musicTrackId, secondsOf } from '../audio/sequence/sequenceMusic'
import type { MusicAsset } from '../audio/sequence/sequenceMusic'
import { formatLabel } from '../animation/documentFormat'
import { DEFAULT_FRAME_FORMAT, frameFormat } from '../shared/frameFormats'
import type { FrameFormatName } from '../shared/frameFormats'
import { formatUses, offeredFormats, pictureChoices, pictureKey, sequenceScreen } from './base/sequenceFormat'
import { SequenceScreenContext, useSequenceCapabilities } from './base/useSequenceScreen'
import type { CapabilitiesState } from './base/useSequenceScreen'
import './EditingSequence.css'

type SequenceState = { id: string | null; currentRevisionId: string | null; history: RevisionInfo[] }
type DraftSegment = SegmentInput & { label: string }

const seconds = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })
const editSelection = (method: 'POST' | 'PUT', body: object): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json', ...editorClientHeader }, body: JSON.stringify(body),
})

function revisionLink(projectId: string, id?: string) {
  return projectPath(projectId) + (id ? '?sequenceRevision=' + encodeURIComponent(id) : '') + '#editing-sequence'
}

/** Places of the editing desk, outside this panel, for the timeline of the version on screen and its selected piece. */
export type SequenceDocks = { timeline: HTMLElement | null; inspector: HTMLElement | null; sourceSeconds: number }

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
      {viewed && knownRevision && <RevisionView key={viewed} path={path} id={viewed}
        projectId={projectId} docks={docks} current={state.currentRevisionId} clips={clips} history={state.history} capabilities={capabilities} canUndo={Boolean(effective?.parentRevisionId)}
        onReload={load} onSaved={save} onActivity={record} onInspectSource={onInspectSource} />}
      {!viewed && <>
        <p>Ainda não há versões da sequência.</p>
        <VersionForm path={path} projectId={projectId} current={state.currentRevisionId} clips={clips} capabilities={capabilities} onActivity={record} onSaved={save} />
      </>}
      <SourcePiecesPanel projectId={projectId} />
      <EditorActivityStatus surface="sequence" projectId={projectId} />
    </>}
  </section>
}

function RevisionView({ path, id, projectId, docks, current, clips, history, capabilities, canUndo, onSaved, onReload, onActivity, onInspectSource }: {
  path: string; id: string; projectId: string; docks: SequenceDocks; current: string | null; clips: Clip[]; onSaved: () => Promise<void>
  canUndo: boolean; history: RevisionInfo[]; capabilities: CapabilitiesState
  onReload: () => Promise<void>
  onActivity: RecordActivity
  onInspectSource: (start: number, end: number) => void
}) {
  const [data, setData] = useState<SequenceRevision | null>(null)
  const [failure, setFailure] = useState('')
  const formats = capabilities.value?.formats
  const screen = useMemo(() => sequenceScreen(data?.document.format, formats), [data, formats])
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
  return <SequenceScreenContext value={screen}>
    <SequenceTimeline path={path} projectId={projectId} docks={docks} document={data.document} title={`v${data.revision.number} · ${data.revision.name}`} onInspectSource={onInspectSource} />
    <SequenceReviewContext path={`${path}/revisions/${id}`} revision={data} history={history} />
    {id !== current && <SequenceReview path={`${path}/revisions/${id}/reviews`} revision={data} history={history} />}
    {id === current ? <>
      <SequenceAssemblyEditor renderReview={(stageCaption, stageReframe, stagePause) => <SequenceReview path={path + '/revisions/' + id + '/reviews'}
        revision={data} history={history} stageCaptionLayout={stageCaption} stageReframe={stageReframe}
        stagePause={stagePause} />} path={path} basis={data} clips={clips} canUndo={canUndo} capabilities={capabilities} onReload={onReload} onActivity={onActivity} onSaved={async (revisionId, from) => {
        await onSaved()
        navigate(revisionLink(projectId, revisionId), from)
      }} renderPlan={document => <SequenceTimeline path={path} projectId={projectId} document={document} title="Resultado da simulação" onInspectSource={onInspectSource} />} />
      <details className="sequence-new">
        <summary>Montar nova versão a partir das fontes</summary>
        <VersionForm path={path} projectId={projectId} current={current} clips={clips} capabilities={capabilities} document={data.document} onActivity={onActivity} onSaved={onSaved} />
      </details>
    </> : <p>Defina a versão como atual no histórico para editar esta montagem.</p>}
  </SequenceScreenContext>
}

function SequenceTimeline({ path, projectId, docks, document, title, onInspectSource }: {
  path: string; projectId: string; docks?: SequenceDocks; document: SequenceDocument; title: string; onInspectSource: (start: number, end: number) => void
}) {
  const titleId = useId()
  const [trackId, setTrackId] = useState(document.tracks[0].id)
  const [itemId, setItemId] = useState('')
  const fps = document.frameRate.numerator / document.frameRate.denominator
  const duration = document.durationFrames / fps
  const selectedTrack = document.tracks.find(track => track.id === trackId) ?? document.tracks[0]
  const selectedItem = selectedTrack.items.find(item => item.id === itemId) ?? selectedTrack.items[0]
  const selectedBroll = selectedItem?.assetId ? document.broll?.items.find(item => item.id === selectedItem.segmentId) : undefined
  const relatedSegment = selectedBroll ? undefined : document.segments.find(segment => segment.id === selectedItem?.segmentId)
  const entry = document.assembly?.segments.find(segment => segment.input.id === relatedSegment?.id)
  const fade = selectedTrack.kind === 'video' || selectedTrack.kind === 'audio' ? entry?.[selectedTrack.kind]?.fade : null
  const mix = document.assembly?.tracks.find(track => track.id === selectedTrack.id)?.mix
  const transition = entry?.videoFinish?.settings.transition
  const selectedStream = document.source.streams.find(stream => stream.index === selectedItem?.source?.streamIndex)
  const labels = new Map(document.segments.map(segment => [segment.id, segment.label]))
  const brollLabels = new Map(document.broll?.items.map(item => [item.id, item.asset.credit.title]))
  const graphicsLabels = new Map(document.graphics?.items.map(item => [item.id, `Animação ${item.fromFrame}–${item.toFrame}`]))
  const music = document.assembly?.music
  const musicAsset = useMusicAsset(path, music?.assetId)
  const label = (item: TrackItem) => music && item.id === musicTrackId
    ? `${musicAsset?.credit.title ?? 'Música'} · ${describeMusic(music)}` : item.text ?? (item.assetId ? brollLabels : labels).get(item.segmentId) ??
    graphicsLabels.get(item.segmentId) ?? ''

  const inspector = <div className="sequence-inspector">
      <label>Inspecionar faixa
        <select value={selectedTrack.id} onChange={event => { setTrackId(event.target.value); setItemId('') }}>
          {document.tracks.map(track => <option value={track.id} key={track.id}>{trackName(document, track.id, track.kind)}</option>)}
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
        {fade && <div><dt>Fades (entrada e saída)</dt><dd>{fade.inFrames} e {fade.outFrames} quadros</dd></div>}
        {selectedItem.text && <div><dt>{selectedTrack.kind === 'titles' ? 'Título' : 'Legenda'}</dt><dd>{selectedItem.text}</dd></div>}
        {selectedTrack.kind === 'video' && transition && <div><dt>Transição de entrada</dt><dd>{transition.frames} quadros · {transition.kind}</dd></div>}
        {mix && <div><dt>Mixagem da faixa</dt><dd>{mix.muted ? 'Silenciada' : `${mix.gain} dB · balanço ${mix.pan}`}</dd></div>}
        {music && selectedTrack.id === musicTrackId && <>
          <div><dt>Música</dt><dd>{describeMusic(music)}</dd></div>
          <div><dt>Ponto de entrada na música</dt><dd>{musicSeconds(music.fromSeconds)}</dd></div>
          <div><dt>Entrada e saída suaves</dt><dd>{musicSeconds(secondsOf(music.fadeInFrames))} e {musicSeconds(secondsOf(music.fadeOutFrames))}</dd></div>
        </>}
      </dl>}
      {musicAsset && selectedTrack.id === musicTrackId && <AssetCredits credit={musicAsset.credit} />}
      {selectedBroll && <AssetCredits credit={selectedBroll.asset.credit} />}
      {relatedSegment && <button type="button" className="secondary sequence-source-button"
        onClick={() => onInspectSource(relatedSegment.sourceStartSeconds, relatedSegment.sourceEndSeconds)}>Ver trecho no original</button>}
    </div>

  const timeline = <section className="sequence-timeline" aria-labelledby={titleId}>
    <header className="sequence-heading">
      <h3 id={titleId}>{title}</h3>
      <p>{document.format && formatLabel(frameFormat(document.format)) + ' · '}{document.durationFrames} quadros · {fps} fps · saída de áudio {document.audioSampleRate / 1000} kHz</p>
    </header>
    {!document.segments.length && <p>Nenhum trecho nesta versão.</p>}
    <div className="sequence-chart" aria-hidden="true">
      <div className="sequence-ruler"><span>0 s</span><span>{seconds.format(duration / 2)} s</span><span>{seconds.format(duration)} s</span></div>
      {document.tracks.map(track => {
        const units = track.unit === 'sample' ? duration * document.audioSampleRate : document.durationFrames
        return <div key={track.id} className="sequence-lane" data-kind={track.kind}>
          <span>{trackName(document, track.id, track.kind)}</span>
          <div className="sequence-lane-body">
            {track.items.map(item => <div key={item.id} className="sequence-bar" title={label(item)} data-selected={item.id === selectedItem?.id}
              onClick={() => { setTrackId(track.id); setItemId(item.id) }}
              style={{ left: `${100 * item.start / units}%`, width: `${100 * (item.end - item.start) / units}%` }}>
              {docks && track.kind === 'audio' && <Waveform projectId={projectId} sourceSeconds={docks.sourceSeconds} document={document} item={item} />}
              <span>{label(item)}</span>
            </div>)}
          </div>
        </div>
      })}
    </div>
    {docks ? docks.inspector && createPortal(inspector, docks.inspector) : inspector}
    <details className="sequence-source">
      <summary>Identidade do original</summary>
      <p>{document.source.fileName}</p><code>{document.source.sha256}</code>
    </details>
  </section>
  return docks ? docks.timeline && createPortal(timeline, docks.timeline) : timeline
}

/** The sound of a piece, cut from the waveform of the whole original. Only a drawing: without it the bar still says what it is. */
function Waveform({ projectId, sourceSeconds, document, item }: { projectId: string; sourceSeconds: number; document: SequenceDocument; item: TrackItem }) {
  const segment = item.assetId ? undefined : document.segments.find(candidate => candidate.id === item.segmentId)
  const length = segment ? segment.sourceEndSeconds - segment.sourceStartSeconds : 0
  if (!segment || !(sourceSeconds > 0) || !(length > 0)) return null
  return <img alt="" src={`${API}/projects/${projectId}/waveform`} onError={event => { event.currentTarget.hidden = true }}
    style={{ width: `${100 * sourceSeconds / length}%`, left: `${-100 * segment.sourceStartSeconds / length}%` }} />
}

/** The document keeps only the ID of the music; its name and credit come from the catalog of the project. */
function useMusicAsset(path: string, id?: string) {
  const [asset, setAsset] = useState<MusicAsset | null>(null)
  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    void request<MusicAsset[]>(`${path}/music-assets`, { signal: controller.signal })
      .then(assets => setAsset(assets.find(candidate => candidate.id === id) ?? null))
      .catch(() => { /* The timeline still shows the volume, and the listening says what is wrong with the file. */ })
    return () => controller.abort()
  }, [path, id])
  return asset?.id === id ? asset : null
}

function VersionForm({ path, projectId, current, clips, capabilities, document, onActivity, onSaved }: {
  path: string; projectId: string; current: string | null; clips: Clip[]; capabilities: CapabilitiesState; document?: SequenceDocument; onActivity: RecordActivity; onSaved: () => Promise<void>
}) {
  const [mode, setMode] = useState(document?.segments[0]?.editRevisionId ? 'clips' : 'original')
  const [draft, setDraft] = useState<DraftSegment[]>(() => document?.segments.filter(segment => segment.editRevisionId) ?? [])
  const [clipId, setClipId] = useState('')
  const [format, setFormat] = useState<FrameFormatName>(DEFAULT_FRAME_FORMAT)
  const savedPicture = pictureKey(document?.original)
  const [picture, setPicture] = useState(savedPicture)
  // Only the API knows how the recording is seen. When it could not say, a first version asks after its refusal, which has the numbers.
  const [refused, setRefused] = useState(false)
  const recording = capabilities.value?.formats?.original.recording
  const asked = refused || recording?.asks
  const pictures = (document?.format ?? format) === 'horizontal' ? pictureChoices(capabilities.value?.formats) : []
  const original = picture !== savedPicture && pictures.find(item => item.key === picture)?.value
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
    // Only the first version chooses, and the vertical is what the API makes when nothing is said.
    const body = { expectedCurrentRevisionId: current, name, segments, ...(!document && format !== DEFAULT_FRAME_FORMAT && { format }),
      ...(original && { original }) }
    const content = JSON.stringify(body)
    if (lastRequest.current?.content !== content) lastRequest.current = { content, id: crypto.randomUUID() }
    setFailure('')
    setBusy(true)
    const from = readLocation()
    try {
      const saved = await request<SequenceRevision>(path + '/revisions', editSelection('POST', { ...body, requestId: lastRequest.current.id }))
      onActivity('command', 'save-version', current)
      await onSaved()
      navigate(revisionLink(projectId, saved.revision.id), from)
    } catch (reason) {
      if (isRefusal(reason)) { onActivity('refusal', 'save-version', current); setRefused(true) }
      setFailure((reason as Error).message)
    }
    finally { setBusy(false) }
  }

  return <form className="sequence-form" onSubmit={submit}>
    <fieldset disabled={busy}>
      <label>Nome da versão<input name="versionName" required maxLength={120} /></label>
      {document ? <p>Formato: {formatLabel(frameFormat(document.format))}, escolhido na primeira versão. Para o outro formato, use outro projeto.</p> :
        <FormatChoice capabilities={capabilities} value={format} onChange={setFormat} />}
      <label>Conteúdo da versão<select value={mode} onChange={event => setMode(event.target.value)}>
        <option value="original">Original inteiro</option><option value="clips" disabled={!clips.length}>Revisões salvas de cortes</option>
      </select></label>
      {mode === 'clips' && <>
        <label>Corte do projeto<select value={clipId} onChange={event => setClipId(event.target.value)}>
          <option value="">Escolher corte</option>
          {clips.map(clip => <option value={clip.id} key={clip.id}>{clip.sequenceNumber} · {clip.title}</option>)}
        </select></label>
        {clipId && <SequenceCutVersions key={clipId} clipId={clipId} canAdd={draft.length < 50} onAdd={revision => {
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
      {pictures.length > 0 && (document || asked) && <SequencePictureFit label="Gravação que não tem a forma da tela"
        none={savedPicture ? 'Manter a escolha da sequência' : 'Sem escolha'} choices={pictures} value={picture} onChange={setPicture} />}
      <button type="submit" className="primary" disabled={mode === 'clips' && !draft.length}>Salvar versão</button>
    </fieldset>
    {busy && <p role="status">Verificando o original e salvando a versão…</p>}
    {failure && <p role="alert">{failure}</p>}
  </form>
}

/** The screen of a new sequence. It starts on the vertical, as every sequence was before there was a choice. */
function FormatChoice({ capabilities: { value, error, reload }, value: chosen, onChange }: {
  capabilities: CapabilitiesState; value: FrameFormatName; onChange: (format: FrameFormatName) => void
}) {
  return <fieldset className="sequence-formats">
    <legend>Formato</legend>
    {offeredFormats(value?.formats).map(item => <label key={item.name} className="sequence-format">
      <input type="radio" name="sequence-format" value={item.name} checked={chosen === item.name} onChange={() => onChange(item.name)} />
      <span className="sequence-format-shape" data-format={item.name} aria-hidden="true" />
      <span><strong>{formatLabel(item)}</strong><small>{formatUses[item.name]}</small></span>
    </label>)}
    {!value && !error && <p role="status">Carregando os outros formatos…</p>}
    {error && <div className="assembly-actions"><p role="alert">Não foi possível ler os outros formatos. {error}</p>
      <button type="button" className="secondary" onClick={reload}>Tentar de novo</button></div>}
    <p>O formato fica fixo depois da primeira versão.</p>
  </fieldset>
}
