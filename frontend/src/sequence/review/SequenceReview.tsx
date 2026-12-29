import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { FormEvent } from 'react'
import Problem from '../base/Problem'
import { request } from '../../shared/projectMedia'
import { brollTrackId, trackName } from '../base/sequenceAssembly'
import type { RevisionInfo, SequenceRevision } from '../base/sequenceAssembly'
import { readLocation, replaceLocation, subscribeLocation } from '../../shared/navigation'
import SequencePerception from './SequencePerception'
import { AudioLevelFields, AudioLevelReport, PauseCutReport } from '../../audio/sequence/SequenceAudioFinishing'
import type { LevelAdjustment, StagePause } from '../../audio/sequence/SequenceAudioFinishing'
import { SequenceCaptionReport, TextProfileFields } from '../captions/SequenceCaptionReport'
import type { StageCaptionLayout } from '../captions/SequenceCaptionReport'
import { ReframeRegionFields, SequenceReframeReport } from '../framing/SequenceReframeReport'
import type { StageReframe } from '../framing/SequenceReframeReport'
import JobWaitReason from '../../shared/JobWaitReason'
import { jsonPost, reviewIsActive as active, reviewModes, reviewStatuses as statuses } from '../base/sequenceReviewApi'
import type { Hold, ReviewJob, ReviewMode as Mode } from '../base/sequenceReviewApi'
import SequenceVoiceComparison from '../../audio/sequence/SequenceVoiceComparison'
import { SecondsInput } from '../base/SequenceTimeFields'
import { usePlayhead } from '../base/usePlayhead'
import { lengthText, spanText } from '../base/sequenceTime'
import { Docked } from '../desk/DeskPanel'
import { useDesk } from '../desk/sequenceDesk'
import { reviewTools } from '../tools/tools'
import { AudioRecovery, ReviewArtifact } from './ReviewArtifact'
import SequenceAccountVariants from './SequenceAccountVariants'
import { tooLongToExport } from '../base/sequenceFormat'
import { readPersonFraming } from '../framing/sequencePerson'
import SequenceExportEstimate from './SequenceExportEstimate'
import SequencePersonFields from '../framing/SequencePersonFields'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { plainReason } from '../../shared/plainReason'

/** What the person checks on this version: the fields at the right, and what came out in the middle. */
/** The checks that show a moment of the version, and not all of it. */
const atTheVideo: string[] = ['frame', 'segment', 'board', 'audio', 'comparison'] satisfies Mode[]

export default function SequenceReview({ path, revision, history, hold, stageCaptionLayout, stageReframe, stagePause }: {
  path: string; revision: SequenceRevision; history: RevisionInfo[]; hold: Hold; stageCaptionLayout?: StageCaptionLayout; stageReframe?: StageReframe
  stagePause?: StagePause
}) {
  const { document } = revision
  const screen = useSequenceScreen()
  const { format } = screen
  const { check, openCheck } = useDesk()
  const form = useRef<HTMLFormElement>(null)
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const query = new URL(location).searchParams
  const linkedJob = query.get('sequenceReview')
  const linkedAlert = query.get('sequenceAlert')
  const own = check === 'context' || check === 'accounts'
  const mode: Mode = own ? 'segment' : check
  const tool = reviewTools.find(item => 'review' in item.opens && item.opens.review === check)
  const playhead = usePlayhead()
  // Looking at a moment starts where the video is, until the person writes another one.
  const [opened, setOpened] = useState<{ check: string; at: number }>({ check: '', at: 0 })
  if (opened.check !== check) setOpened({ check, at: atTheVideo.includes(check) ? playhead?.() ?? 0 : 0 })
  const [written, setStart] = useState<number | null | undefined>(null)
  const start = written === null ? opened.at : written
  const [end, setEnd] = useState<number | undefined>()
  const [count, setCount] = useState('6')
  const [trackId, setTrackId] = useState('')
  const [itemId, setItemId] = useState('')
  const [reference, setReference] = useState('')
  const [exportJobId, setExportJobId] = useState('')
  const [adjustment, setAdjustment] = useState<LevelAdjustment>('measure')
  // Of the version that they were asked for: another one may arrive under a form half filled, which stays.
  const [read, setRead] = useState<{ path: string; list: ReviewJob[] } | null>(null)
  const jobs = read?.path === path ? read.list : null
  // What was picked in the list holds while its check is open: another check shows what came out of it.
  const [picked, setPicked] = useState<{ check: string; id: string } | null>(null)
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState('')
  const [brollId, setBrollId] = useState('')
  const broll = document.broll?.items.find(item => item.id === brollId) ?? document.broll?.items[0]
  const textReview = mode === 'text-legibility'
  const reframing = mode === 'reframing'
  const audioLevelReview = mode === 'audio-level'
  const scoped = mode !== 'comparison' && mode !== 'export' && mode !== 'qc' && mode !== 'perception' && !textReview && !audioLevelReview
  const audioOnly = mode === 'audio' || mode === 'audio-recovery' || mode === 'voice-comparison'
  const tracks = audioOnly || reframing ? document.tracks.filter(lane =>
    reframing ? lane.kind === 'video' && lane.id !== brollTrackId : lane.kind === 'audio' || (mode === 'audio' && lane.kind === 'music')) : document.tracks
  const track = scoped ? tracks.find(lane => lane.id === trackId) : undefined
  const useWindow = mode !== 'export' && (!audioLevelReview || adjustment !== 'measure')
  const interval = useWindow && mode !== 'frame' && mode !== 'comparison'
  const job = linkedJob ? jobs?.find(entry => entry.id === linkedJob) : jobs?.find(entry => picked?.check === check && entry.id === picked.id) ?? jobs?.find(entry => entry.spec.mode === mode)
  const hasActive = jobs?.some(active) ?? false
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await request<ReviewJob[]>(path, { signal })
      if (!signal?.aborted) { setRead({ path, list }); setFailure('') }
    } catch (error) {
      if (!signal?.aborted) setFailure((error as Error).message)
    }
  }, [path])

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => void refresh(controller.signal), 0)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [refresh])

  useEffect(() => {
    if (!hasActive) return
    const controller = new AbortController()
    const timer = window.setInterval(() => void refresh(controller.signal), 1100)
    return () => { window.clearInterval(timer); controller.abort() }
  }, [hasActive, refresh])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    setPending(true)
    setFailure('')
    try {
      const fields = new FormData(event.currentTarget)
      const custom = textReview && fields.has('customTextProfile')
      fields.delete('customTextProfile')
      if (custom && !fields.has('left')) throw new Error('Espere os limites carregarem.')
      const textProfile = custom ? Object.fromEntries(Array.from(fields, ([key, value]) => [key, Number(value)])) : undefined
      const reframeRegion = reframing && fields.has('useReframeRegion') ?
        Object.fromEntries(['x', 'y', 'width', 'height'].map(key => [key, Number(fields.get(key)) / 100])) : undefined
      const followPerson = reframing && fields.has('followPerson') || undefined
      const personFraming = reframing && format.name === 'horizontal' ? readPersonFraming(fields) : undefined
      const audioLevel = audioLevelReview ? {
        exportJobId, adjustment, gainDb: adjustment === 'gain' ? Number(fields.get('gainDb')) : undefined,
        profile: fields.has('customAudioProfile')
          ? Object.fromEntries(['targetLufs', 'toleranceLufs', 'maxTruePeakDbtp'].map(key => [key, Number(fields.get(key))])) : undefined,
        limiter: fields.has('limiter') || undefined,
      } : undefined
      await enqueue(mode, {
        startFrame: useWindow ? start : undefined,
        endFrame: interval ? end : undefined,
        boardCount: mode === 'board' ? Number(count) : undefined,
        trackId: track?.id, itemId: track?.items.some(item => item.id === itemId) ? itemId : undefined,
        referenceRevisionId: mode === 'comparison' && reference ? reference : undefined, textProfile, reframeRegion, audioLevel, followPerson, personFraming,
      })
    } catch (error) { setFailure((error as Error).message) }
    finally { setPending(false) }
  }

  async function enqueue(intent: Mode, options: object) {
    // The pause of a report comes this way too, without the button of the form.
    if (hold) throw new Error(hold.why)
    const queued = await request<ReviewJob>(path, jsonPost({
      schema: 'clipforge.sequence-review', version: 1, requestId: crypto.randomUUID(), mode: intent, ...options,
    }))
    selectJob(queued.id)
    setRead(now => now && now.path !== path ? now : { path, list: [queued, ...(now?.list ?? []).filter(entry => entry.id !== queued.id)] })
  }

  async function cancel(target: ReviewJob) {
    setFailure('')
    try {
      await request(`/jobs/${target.id}/cancel`, { method: 'POST' })
      await refresh()
    } catch (error) { setFailure((error as Error).message) }
  }

  function selectJob(next: string) {
    setPicked({ check, id: next })
    if (!linkedJob) return
    const url = new URL(window.location.href)
    url.searchParams.delete('sequenceReview')
    url.searchParams.delete('sequenceAlert')
    url.hash = 'editing-review'
    replaceLocation(url)
  }

  function prepareAudio(startSample: number, endSample: number, recoverNoise = false) {
    const from = Math.floor(startSample / 1600)
    const to = Math.ceil(endSample / 1600)
    const first = Math.max(0, from - Math.min(15, 900 - (to - from)))
    openCheck(recoverNoise ? 'audio-recovery' : 'audio')
    setTrackId('')
    setItemId('')
    setStart(first)
    setEnd(Math.min(document.durationFrames, first + 900, to + 15))
    form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.focus()
  }

  function prepareRecovery(spec: ReviewJob['spec']) {
    openCheck('audio-recovery')
    setStart(spec.startFrame)
    setEnd(spec.endFrame)
    setTrackId(spec.trackId ?? '')
    setItemId(spec.itemId ?? '')
    form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.focus()
  }

  function prepareLegibility(spec: ReviewJob['spec']) {
    openCheck('text-legibility')
    setStart(spec.startFrame)
    setEnd(spec.endFrame)
    form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.focus()
  }

  function selectItem(next: string) {
    setItemId(next)
    if (!reframing) return
    const item = track?.items.find(candidate => candidate.id === next)
    if (!item) return
    setStart(item.start)
    setEnd(Math.min(item.end, item.start + 900))
  }

  function reviewLink(id: string, alert?: string) {
    const url = new URL(location)
    url.searchParams.set('sequenceRevision', revision.revision.id)
    url.searchParams.set('sequenceReview', id)
    if (alert) url.searchParams.set('sequenceAlert', alert)
    else url.searchParams.delete('sequenceAlert')
    url.hash = alert ? 'editing-sequence-alert' : 'editing-review'
    return url.href
  }

  const tooLong = mode === 'export' ? tooLongToExport(screen, document.durationFrames) : null
  const maxPreviewEnd = Math.min(document.durationFrames, (start ?? 0) + 900)
  const limited = mode === 'segment' || audioOnly || mode === 'perception' || textReview || reframing || audioLevelReview
  const last = limited ? maxPreviewEnd : document.durationFrames
  // The link of a result opens the fields that made it. The result of a shorter pause belongs to the search for pauses.
  const linkedMode = linkedJob && job ? job.spec.mode === 'pause-cut' ? 'perception' : job.spec.mode : null
  useEffect(() => { if (linkedMode) openCheck(linkedMode, true) }, [linkedMode, openCheck])

  return <>
    <Docked to="check"><section className="sequence-review" aria-label={tool?.name} hidden={own}>
      <header><h3>{tool?.name ?? reviewModes[mode]}</h3>{tool && <p>{tool.phrase}.</p>}</header>
      {document.durationFrames > 0 ? <form ref={form} className="sequence-review-form" onSubmit={event => void submit(event)}>
        {mode === 'audio' && broll && <div className="sequence-broll-listen">
          <label>Conferir a fala embaixo de uma imagem
            <select value={broll.id} onChange={event => setBrollId(event.target.value)}>
              {document.broll?.items.map(item => <option value={item.id} key={item.id}>{item.asset.credit.title} · {spanText(item.startFrame, item.endFrame)}</option>)}
            </select>
          </label>
          <button type="button" className="secondary" disabled={pending} onClick={() => prepareAudio(
            broll.startFrame * 1600, Math.min(broll.startFrame + 900, broll.endFrame) * 1600)}>Usar o tempo desta imagem</button>
        </div>}
        {useWindow && <label>{interval ? 'De (segundos)' : 'Em (segundos)'}
          <SecondsInput frames={start} required={false} max={document.durationFrames - 1} onFrames={setStart} />
        </label>}
        {interval && <label>até (segundos)
          <SecondsInput frames={end} required={false} min={(start ?? 0) + 1} max={last} onFrames={next => { setStart(start); setEnd(next) }} />
          <small>Vazio vai até {lengthText(last)}.</small>
        </label>}
        {textReview && <TextProfileFields path={path.split('/revisions/')[0] + '/capabilities'} />}
        {mode === 'board' && <label>Quantas imagens
          <input type="number" min="2" max="12" step="1" required value={count} onChange={event => setCount(event.target.value)} />
        </label>}
        {mode === 'comparison' && <label>Comparar com
          <select value={reference} onChange={event => setReference(event.target.value)}>
            <option value="">A gravação original, no mesmo momento</option>
            {history.filter(entry => entry.id !== revision.revision.id).map(entry =>
              <option value={entry.id} key={entry.id}>v{entry.number} · {entry.name}</option>)}
          </select>
        </label>}
        {scoped && <label>{reframing ? 'Em qual faixa' : 'O que entra'}
          <select value={track?.id ?? ''} onChange={event => { setTrackId(event.target.value); setItemId('') }}>
            <option value="">{reframing ? 'Todas as de vídeo' : audioOnly ? 'Todo o som' : 'O vídeo inteiro, como vai ficar'}</option>
            {tracks.map(lane =>
              <option value={lane.id} key={lane.id}>{reframing ? '' : 'Só '}{trackName(document, lane.id, lane.kind)}</option>)}
          </select>
        </label>}
        {track && <label>Qual item
          <select value={itemId} onChange={event => selectItem(event.target.value)}>
            <option value="">Todos da faixa</option>
            {track.items.map(item => <option value={item.id} key={item.id}>
              {track.unit === 'sample' ? spanText(item.start / 1600, item.end / 1600) : spanText(item.start, item.end)} · {item.text ??
                (item.assetId ? document.broll?.items.find(entry => entry.id === item.segmentId)?.asset.credit.title
                  : document.segments.find(segment => segment.id === item.segmentId)?.label)}
            </option>)}
          </select>
        </label>}
        {reframing && (format.name === 'horizontal' ? screen.personFraming ? <SequencePersonFields limits={screen.personFraming} />
          : <p role="status">Espere: as medidas do recorte ainda não chegaram.</p> :
          <label className="sequence-audio-check"><input type="checkbox" name="followPerson" /> Encher a tela e seguir a pessoa</label>)}
        {reframing && track?.items.some(item => item.id === itemId) && <ReframeRegionFields key={itemId} projectId={document.source.projectId}
          seconds={document.segments.find(segment => segment.id === track.items.find(item => item.id === itemId)?.segmentId)?.sourceStartSeconds} />}
        {audioLevelReview && <AudioLevelFields path={path.split('/revisions/')[0] + '/capabilities'}
          jobs={jobs?.filter(entry => entry.spec.mode === 'export' && entry.result) ?? []}
          exportJobId={exportJobId} setExportJobId={setExportJobId} adjustment={adjustment} setAdjustment={setAdjustment} />}
        {mode === 'export' && !tooLong && <SequenceExportEstimate path={path.split('/revisions/')[0]} revisionId={revision.revision.id} />}
        {tooLong && <p role="status" className="sequence-refused">{tooLong}</p>}
        {hold && !hold.waits && <p role="status" className="sequence-refused">{hold.why}</p>}
        <button type="submit" className="primary" disabled={pending || hold !== null || tooLong !== null || (reframing && format.name === 'horizontal' && !screen.personFraming)}>
          {pending ? 'Enviando…' : hold?.waits ? 'Esperando gravar…' : submitNames[mode] ?? 'Gerar'}</button>
      </form> : <p>Não há nada nesta montagem para conferir.</p>}
    </section></Docked>

    <Docked to="review"><section className="sequence-review" aria-label="Resultado" hidden={own}>
      {failure && <div className="sequence-feedback"><Problem>{failure}</Problem>
        <button type="button" className="secondary" onClick={() => void refresh()}>Tentar de novo</button></div>}
      {jobs === null && !failure && <p role="status">Carregando o que já foi gerado…</p>}
      {jobs !== null && linkedJob && !job && <p role="alert">O resultado do link não é desta versão.</p>}
      {jobs !== null && !job && !linkedJob && <p>Nada aqui ainda. Preencha ao lado e toque em «{submitNames[mode] ?? 'Gerar'}».</p>}
      {!!jobs?.length && <label className="sequence-review-pick">Já gerados nesta versão
        <select value={job?.id ?? ''} onChange={event => selectJob(event.target.value)}>
          {!job && <option value="">Escolha um</option>}
          {jobs.map(entry => <option key={entry.id} value={entry.id}>
            {reviewModes[entry.spec.mode]} · {spanText(entry.spec.startFrame, entry.spec.endFrame)} · {statuses[entry.status]}
          </option>)}
        </select>
      </label>}
      {job && <div className="sequence-review-result">
        <div className="sequence-heading"><strong>{reviewModes[job.spec.mode]}</strong>
          <span role="status">{statuses[job.status]}{active(job) ? ` · ${job.progress}%` : ''}
            {job.reused ? ' · Já estava pronto' : job.cacheStatus === 'recovered' ? ' · Resultado recuperado' : ''}
          </span>
          {active(job) && <button type="button" className="danger-button" onClick={() => void cancel(job)}>Cancelar</button>}
        </div>
        {active(job) && <progress aria-label={`Progresso de ${reviewModes[job.spec.mode]}`} max={100} value={job.progress} />}
        <JobWaitReason jobId={job.id} status={job.status} />
        {job.error && <p role={job.status === 'failed' ? 'alert' : 'status'}>{plainReason(job.error)}</p>}
        {job.result && job.spec.mode === 'perception' && <SequencePerception key={`perception-${job.id}`} path={`${path}/${job.id}/alerts`}
          revisionId={revision.revision.id} jobId={job.id} alertId={linkedAlert} prepareAudio={prepareAudio}
          proposePause={(alertId, marginFrames) => enqueue('pause-cut', { pause: { perceptionJobId: job.id, alertId, marginFrames } })} />}
        {job.result && job.spec.mode === 'audio-recovery' && <AudioRecovery key={`recovery-${job.id}`}
          path={`${path}/${job.id}/audio-recovery`} link={reviewLink(job.id)} retry={() => prepareRecovery(job.spec)} />}
        {job.result && job.spec.mode === 'voice-comparison' && <SequenceVoiceComparison key={`voice-${job.id}`}
          path={`${path}/${job.id}`} link={reviewLink(job.id)} />}
        {job.result && job.spec.mode === 'text-legibility' && <SequenceCaptionReport key={'text-' + job.id}
          path={path + '/' + job.id + '/artifact'} stage={stageCaptionLayout} />}
        {job.result && job.spec.mode === 'reframing' && <SequenceReframeReport key={'reframing-' + job.id}
          path={path + '/' + job.id} link={reviewLink(job.id)} stage={stageReframe}
          prepareLegibility={() => prepareLegibility(job.spec)} />}
        {job.result && job.spec.mode === 'export' && <button type="button" className="secondary" onClick={() => {
          openCheck('audio-level')
          setExportJobId(job.id)
          setStart(0)
          setEnd(undefined)
        }}>Medir o volume deste vídeo</button>}
        {job.result && job.spec.mode === 'audio-level' && <AudioLevelReport key={job.id + '-level'}
          path={`${path}/${job.id}`} link={reviewLink(job.id)} />}
        {job.result && job.spec.pause && <PauseCutReport key={job.id + '-pause'} path={`${path}/${job.id}`}
          alertLink={reviewLink(job.spec.pause.perceptionJobId, job.spec.pause.alertId)} stage={stagePause} />}
        {!job.result && job.spec.pause && !active(job) &&
          <a href={reviewLink(job.spec.pause.perceptionJobId, job.spec.pause.alertId)}>Voltar para a pausa</a>}
        {job.result && <ReviewArtifact key={job.id} path={`${path}/${job.id}/artifact`} job={job} document={document} history={history} />}
      </div>}
    </section></Docked>

    <Docked to="review" when={check === 'accounts'}><div hidden={check !== 'accounts'}>
      <SequenceAccountVariants path={path.substring(0, path.lastIndexOf('/')) + '/variants'} reviewsPath={path} revision={revision} hold={hold} jobs={jobs ?? []} />
    </div></Docked>
  </>
}

const submitNames: Partial<Record<Mode, string>> = {
  export: 'Gerar o vídeo', segment: 'Gerar o pedaço', frame: 'Ver', board: 'Ver', audio: 'Preparar o som', perception: 'Procurar', reframing: 'Procurar a pessoa',
  qc: 'Procurar defeitos', 'text-legibility': 'Medir', 'audio-level': 'Medir', 'voice-comparison': 'Preparar os dois', 'audio-recovery': 'Preparar os dois', comparison: 'Comparar',
}
