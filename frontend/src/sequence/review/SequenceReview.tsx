import { useCallback, useEffect, useId, useRef, useState, useSyncExternalStore } from 'react'
import type { FormEvent } from 'react'
import { API, request } from '../../shared/projectMedia'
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
import { jsonPost, reviewIsActive as active, reviewModeName, reviewModes, reviewStatuses as statuses } from '../base/sequenceReviewApi'
import type { ReviewJob, ReviewMode as Mode } from '../base/sequenceReviewApi'
import SequenceVoiceComparison from '../../audio/sequence/SequenceVoiceComparison'
import SequenceAccountVariants from './SequenceAccountVariants'
import { tooLongToExport } from '../base/sequenceFormat'
import { readPersonFraming } from '../framing/sequencePerson'
import SequenceExportEstimate from './SequenceExportEstimate'
import SequencePersonFields from '../framing/SequencePersonFields'
import { useSequenceScreen } from '../base/useSequenceScreen'
type Finding = { code: string; severity: string; unit: string; start: number; end: number; evidence: string; trackId?: string; itemId?: string }
type QualityReport = {
  status: 'pass' | 'review' | 'fail'; silentMix: boolean; mixSamplePeakDbfs?: number
  limits: { blackPixelFraction: number; blackLumaFraction: number; clipDbfs: number; syncSeconds: number; captionMaxCharactersPerSecond: number; captionMaxEstimatedLines: number; captionMinFrames: number }
  streams: { kind: string; codec: string; frames?: number; sampleRate?: number; startSeconds: number; durationSeconds: number }[]
  findings: Finding[]
}
export default function SequenceReview({ path, revision, history, stageCaptionLayout, stageReframe, stagePause }: {
  path: string; revision: SequenceRevision; history: RevisionInfo[]; stageCaptionLayout?: StageCaptionLayout; stageReframe?: StageReframe
  stagePause?: StagePause
}) {
  const { document } = revision
  const screen = useSequenceScreen()
  const { format } = screen
  const id = useId()
  const form = useRef<HTMLFormElement>(null)
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const query = new URL(location).searchParams
  const linkedJob = query.get('sequenceReview')
  const linkedAlert = query.get('sequenceAlert')
  const [mode, setMode] = useState<Mode>('frame')
  const [start, setStart] = useState('0')
  const [end, setEnd] = useState('')
  const [count, setCount] = useState('6')
  const [trackId, setTrackId] = useState('')
  const [itemId, setItemId] = useState('')
  const [reference, setReference] = useState('')
  const [exportJobId, setExportJobId] = useState('')
  const [adjustment, setAdjustment] = useState<LevelAdjustment>('measure')
  const [jobs, setJobs] = useState<ReviewJob[] | null>(null)
  const [jobId, setJobId] = useState('')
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
  const job = linkedJob ? jobs?.find(entry => entry.id === linkedJob) : jobs?.find(entry => entry.id === jobId) ?? jobs?.[0]
  const hasActive = jobs?.some(active) ?? false
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await request<ReviewJob[]>(path, { signal })
      if (!signal?.aborted) { setJobs(list); setFailure('') }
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
      if (custom && !fields.has('left')) throw new Error('Aguarde o carregamento do perfil local de legibilidade.')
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
        startFrame: useWindow && start !== '' ? Number(start) : undefined,
        endFrame: interval && end !== '' ? Number(end) : undefined,
        boardCount: mode === 'board' ? Number(count) : undefined,
        trackId: track?.id, itemId: track?.items.some(item => item.id === itemId) ? itemId : undefined,
        referenceRevisionId: mode === 'comparison' && reference ? reference : undefined, textProfile, reframeRegion, audioLevel, followPerson, personFraming,
      })
    } catch (error) { setFailure((error as Error).message) }
    finally { setPending(false) }
  }

  async function enqueue(intent: Mode, options: object) {
    const queued = await request<ReviewJob>(path, jsonPost({
      schema: 'clipforge.sequence-review', version: 1, requestId: crypto.randomUUID(), mode: intent, ...options,
    }))
    selectJob(queued.id)
    setJobs(list => [queued, ...(list ?? []).filter(entry => entry.id !== queued.id)])
  }

  async function cancel(target: ReviewJob) {
    setFailure('')
    try {
      await request(`/jobs/${target.id}/cancel`, { method: 'POST' })
      await refresh()
    } catch (error) { setFailure((error as Error).message) }
  }

  function selectJob(next: string) {
    setJobId(next)
    if (!linkedJob) return
    const url = new URL(window.location.href)
    url.searchParams.delete('sequenceReview')
    url.searchParams.delete('sequenceAlert')
    url.hash = 'editing-sequence'
    replaceLocation(url)
  }

  function prepareAudio(startSample: number, endSample: number, recoverNoise = false) {
    const from = Math.floor(startSample / 1600)
    const to = Math.ceil(endSample / 1600)
    const first = Math.max(0, from - Math.min(15, 900 - (to - from)))
    setMode(recoverNoise ? 'audio-recovery' : 'audio')
    setTrackId('')
    setItemId('')
    setStart(String(first))
    setEnd(String(Math.min(document.durationFrames, first + 900, to + 15)))
    form.current?.querySelector('select')?.focus()
  }

  function prepareRecovery(spec: ReviewJob['spec']) {
    setMode('audio-recovery')
    setStart(String(spec.startFrame))
    setEnd(String(spec.endFrame))
    setTrackId(spec.trackId ?? '')
    setItemId(spec.itemId ?? '')
    form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.focus()
  }

  function prepareLegibility(spec: ReviewJob['spec']) {
    setMode('text-legibility')
    setStart(String(spec.startFrame))
    setEnd(String(spec.endFrame))
    form.current?.querySelector<HTMLButtonElement>('button[type="submit"]')?.focus()
  }

  function selectItem(next: string) {
    setItemId(next)
    if (!reframing) return
    const item = track?.items.find(candidate => candidate.id === next)
    if (!item) return
    setStart(String(item.start))
    setEnd(String(Math.min(item.end, item.start + 900)))
  }

  function reviewLink(id: string, alert?: string) {
    const url = new URL(location)
    url.searchParams.set('sequenceRevision', revision.revision.id)
    url.searchParams.set('sequenceReview', id)
    if (alert) url.searchParams.set('sequenceAlert', alert)
    else url.searchParams.delete('sequenceAlert')
    url.hash = alert ? 'editing-sequence-alert' : 'editing-sequence'
    return url.href
  }

  const offered = (Object.keys(reviewModes) as Mode[]).filter(key => !['pause-cut', 'color-source', 'mask-follow', 'person-mask'].includes(key))
  const option = (key: Mode) => <option key={key} value={key}>{reviewModeName(key, format.name)}</option>
  const tooLong = mode === 'export' ? tooLongToExport(screen, document.durationFrames) : null
  const maxPreviewEnd = Math.min(document.durationFrames, Number(start) + 900)
  const limited = mode === 'segment' || audioOnly || mode === 'perception' || textReview || reframing || audioLevelReview
  return <section className="sequence-review" aria-labelledby={id}>
    <h3 id={id}>Prévia e QC</h3>
    {broll && <div className="sequence-broll-listen">
      <label>B-roll para conferir a fala
        <select value={broll.id} onChange={event => setBrollId(event.target.value)}>
          {document.broll?.items.map(item => <option value={item.id} key={item.id}>
            {item.asset.credit.title} · {item.startFrame}–{item.endFrame}
          </option>)}
        </select>
      </label>
      <button type="button" className="secondary" disabled={pending} onClick={() => prepareAudio(
        broll.startFrame * 1600, Math.min(broll.startFrame + 900, broll.endFrame) * 1600)}>Preparar escuta da fala no B-roll</button>
    </div>}
    {document.durationFrames > 0 ? <form ref={form} className="sequence-review-form" onSubmit={event => void submit(event)}>
      <label>Modo de revisão
        <select value={mode} onChange={event => setMode(event.target.value as Mode)}>
          {offered.map(option)}
        </select>
      </label>
      {useWindow && <label>{audioLevelReview ? 'Quadro inicial da escuta' : 'Quadro inicial'}
        <input type="number" min="0" max={document.durationFrames - 1} step="1" value={start} onChange={event => setStart(event.target.value)} />
      </label>}
      {interval && <label>{audioLevelReview ? 'Fim exclusivo da escuta' : 'Fim exclusivo'}
        <input type="number" min={Number(start) + 1} max={limited ? maxPreviewEnd : document.durationFrames}
          placeholder={String(limited ? maxPreviewEnd : document.durationFrames)}
          step="1" value={end} onChange={event => setEnd(event.target.value)} />
      </label>}
      {textReview && <TextProfileFields path={path.split('/revisions/')[0] + '/capabilities'} />}
      {mode === 'board' && <label>Quadros na prancha
        <input type="number" min="2" max="12" step="1" required value={count} onChange={event => setCount(event.target.value)} />
      </label>}
      {mode === 'comparison' && <label>Referência à direita
        <select value={reference} onChange={event => setReference(event.target.value)}>
          <option value="">Original no mesmo quadro</option>
          {history.filter(entry => entry.id !== revision.revision.id).map(entry =>
            <option value={entry.id} key={entry.id}>v{entry.number} · {entry.name}</option>)}
        </select>
      </label>}
      {scoped && <label>{reframing ? 'Faixa a analisar' : 'Faixa da prévia'}
        <select value={track?.id ?? ''} onChange={event => { setTrackId(event.target.value); setItemId('') }}>
          <option value="">{audioOnly ? 'Mixagem completa' : 'Composição completa'}</option>
          {tracks.map(lane =>
            <option value={lane.id} key={lane.id}>{trackName(document, lane.id, lane.kind)}</option>)}
        </select>
      </label>}
      {track && <label>{reframing ? 'Item a analisar' : 'Item isolado'}
        <select value={itemId} onChange={event => selectItem(event.target.value)}>
          <option value="">Todos os itens da faixa</option>
          {track.items.map(item => <option value={item.id} key={item.id}>
            {item.start}–{item.end} {track.unit === 'sample' ? 'amostras' : 'quadros'} · {item.text ??
              (item.assetId ? document.broll?.items.find(entry => entry.id === item.segmentId)?.asset.credit.title
                : document.segments.find(segment => segment.id === item.segmentId)?.label)}
          </option>)}
        </select>
      </label>}
      {reframing && (format.name === 'horizontal' ? screen.personFraming ? <SequencePersonFields limits={screen.personFraming} />
        : <p role="status">Aguarde: os limites do enquadramento ainda não chegaram.</p> :
        <label className="sequence-audio-check"><input type="checkbox" name="followPerson" /> Propor um recorte de tela cheia que segue a pessoa</label>)}
      {reframing && track?.items.some(item => item.id === itemId) && <ReframeRegionFields key={itemId} projectId={document.source.projectId}
        seconds={document.segments.find(segment => segment.id === track.items.find(item => item.id === itemId)?.segmentId)?.sourceStartSeconds} />}
      {audioLevelReview && <AudioLevelFields path={path.split('/revisions/')[0] + '/capabilities'}
        jobs={jobs?.filter(entry => entry.spec.mode === 'export' && entry.result) ?? []}
        exportJobId={exportJobId} setExportJobId={setExportJobId} adjustment={adjustment} setAdjustment={setAdjustment} />}
      {mode === 'export' && !tooLong && <SequenceExportEstimate path={path.split('/revisions/')[0]} revisionId={revision.revision.id} />}
      {tooLong && <p role="status" className="sequence-refused">{tooLong}</p>}
      <button type="submit" disabled={pending || tooLong !== null || (reframing && format.name === 'horizontal' && !screen.personFraming)}>{pending ? 'Enviando…' : mode === 'export' ? 'Gerar MP4' : 'Executar revisão'}</button>
    </form> : <p>Monte ao menos um intervalo para gerar uma prévia.</p>}
    {failure && <div className="sequence-feedback"><p role="alert">{failure}</p>
      <button type="button" className="secondary" onClick={() => void refresh()}>Recarregar revisões</button></div>}
    {jobs === null && !failure && <p role="status">Carregando revisões de mídia…</p>}
    {jobs !== null && linkedJob && !job && <p role="alert">A execução do link não pertence a esta versão.</p>}
    {!!jobs?.length && <div className="sequence-review-jobs">
      <label>Execuções desta versão
        <select value={job?.id ?? ''} onChange={event => selectJob(event.target.value)}>
          {!job && <option value="">Escolha uma execução</option>}
          {jobs.map(entry => <option key={entry.id} value={entry.id}>
            {reviewModeName(entry.spec.mode, format.name)} · {entry.spec.startFrame}–{entry.spec.endFrame} · {statuses[entry.status]}
          </option>)}
        </select>
      </label>
      {job && <div className="sequence-review-result">
        <div className="sequence-heading"><strong>{reviewModeName(job.spec.mode, format.name)}</strong>
          <span role="status">{statuses[job.status]}{active(job) ? ` · ${job.progress}%` : ''}
            {job.reused ? ' · Cache reutilizado' : job.cacheStatus === 'recovered' ? ' · Resultado recuperado' : ''}
          </span>
          {active(job) && <button type="button" className="secondary" onClick={() => void cancel(job)}>Cancelar revisão</button>}
        </div>
        <JobWaitReason jobId={job.id} status={job.status} />
        {job.error && <p role={job.status === 'failed' ? 'alert' : 'status'}>{job.error}</p>}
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
          setMode('audio-level')
          setExportJobId(job.id)
          setStart('0')
          setEnd('')
          form.current?.querySelector('select')?.focus()
        }}>Medir nível deste MP4</button>}
        {job.result && job.spec.mode === 'audio-level' && <AudioLevelReport key={job.id + '-level'}
          path={`${path}/${job.id}`} link={reviewLink(job.id)} />}
        {job.result && job.spec.pause && <PauseCutReport key={job.id + '-pause'} path={`${path}/${job.id}`}
          alertLink={reviewLink(job.spec.pause.perceptionJobId, job.spec.pause.alertId)} stage={stagePause} />}
        {!job.result && job.spec.pause && !active(job) &&
          <a href={reviewLink(job.spec.pause.perceptionJobId, job.spec.pause.alertId)}>Voltar ao alerta</a>}
        {job.result && <ReviewArtifact key={job.id} path={`${path}/${job.id}/artifact`} job={job} history={history} />}
      </div>}
    </div>}
    <SequenceAccountVariants path={path.substring(0, path.lastIndexOf('/')) + '/variants'} reviewsPath={path}
      revision={revision} jobs={jobs ?? []} />
  </section>
}

function ReviewArtifact({ path, job, history }: { path: string; job: ReviewJob; history: RevisionInfo[] }) {
  const artifact = job.result!.artifact
  const url = API + path
  const { format } = useSequenceScreen()
  const ref = history.find(r => r.id === job.spec.referenceRevisionId)
  return <>
    {job.spec.mode === 'comparison' && <div className="sequence-review-comparison" data-format={format.name}>
      <strong>Composição</strong><strong>{ref ? `v${ref.number} · ${ref.name}` : 'Original'}</strong>
    </div>}
    {artifact.contentType === 'image/png' && <img className="sequence-review-image" src={url}
      alt={`${reviewModeName(job.spec.mode, format.name)} · quadros ${job.spec.frames.join(', ')}`} />}
    {job.spec.mode === 'board' && <p>Quadros em ordem de leitura · {job.spec.frames.join(', ')}</p>}
    {job.spec.mode === 'segment' && <video aria-label="Prévia composta do trecho" src={url} controls preload="metadata" playsInline />}
    {job.spec.mode === 'audio' && <audio aria-label="Escutar áudio da sequência" src={url} controls preload="metadata" />}
    {job.spec.mode === 'qc' && <QualityDetails path={path} />}
    <a href={url + '?download=true'} download={artifact.name}>{job.spec.mode === 'export' ? 'Baixar sequência MP4'
      : job.spec.mode === 'audio-recovery' || job.spec.mode === 'voice-comparison' ? 'Baixar manifesto da comparação'
        : ['audio-level', 'pause-cut'].includes(job.spec.mode) ? 'Baixar manifesto da revisão' : 'Baixar artefato'}</a>
    <details className="sequence-review-receipt">
      <summary>Identidade do resultado</summary>
      <dl><dt>Assinatura de entrada</dt><dd><code>{job.result!.signature}</code></dd>
        <dt>SHA-256 do arquivo</dt><dd><code>{artifact.sha256}</code></dd></dl>
    </details>
  </>
}

function AudioRecovery({ path, link, retry }: { path: string; link: string; retry: () => void }) {
  const before = useRef<HTMLAudioElement>(null)
  const after = useRef<HTMLAudioElement>(null)
  const [failure, setFailure] = useState('')
  return <div className="sequence-review-recovery">
    <p>Compare o ruído estacionário e a clareza da fala no mesmo trecho. A redução é aplicada apenas ao WAV de escuta.</p>
    <div className="sequence-review-recovery-players">
      <div>
        <strong>Antes da redução</strong>
        <audio ref={before} aria-label="Antes da redução" controls preload="metadata" src={API + path + '/before'}
          onPlay={() => after.current?.pause()} onError={() => setFailure('Falha ao carregar o WAV antes da redução.')} />
        <a href={API + path + '/before?download=true'} download>Baixar WAV antes da redução</a>
      </div>
      <div>
        <strong>Com redução de ruído</strong>
        <audio ref={after} aria-label="Com redução de ruído" controls preload="metadata" src={API + path + '/after'}
          onPlay={() => before.current?.pause()} onError={() => setFailure('Falha ao carregar o WAV com redução de ruído.')} />
        <a href={API + path + '/after?download=true'} download>Baixar WAV com redução de ruído</a>
      </div>
    </div>
    {failure && <p role="alert">{failure}</p>}
    <div className="sequence-heading">
      <a href={link}>Link da comparação</a>
      {failure && <button type="button" className="secondary" onClick={retry}>Preparar nova comparação</button>}
    </div>
  </div>
}

function QualityDetails({ path }: { path: string }) {
  const [report, setReport] = useState<QualityReport | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<QualityReport>(path, { signal: controller.signal })
      .then(setReport)
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path])
  if (failure) return <p role="alert">{failure}</p>
  if (!report) return <p role="status">Carregando relatório…</p>
  const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
  return <div className="sequence-review-quality">
    <strong>{{ pass: 'Dentro dos limites', review: 'Revisão técnica indicada', fail: 'Falha técnica' }[report.status]}</strong>
    <p>{report.silentMix ? 'Mixagem silenciosa.' : `Pico da mixagem · ${number.format(report.mixSamplePeakDbfs ?? 0)} dBFS`}</p>
    <ul>{report.streams.map(stream => <li key={stream.kind}>
      {stream.codec} · {stream.kind === 'video' ? `${stream.frames} quadros` : `${stream.sampleRate} Hz`} · {number.format(stream.durationSeconds)} s
    </li>)}</ul>
    {report.findings.length ? <ul className="sequence-review-findings">{report.findings.map((finding, index) =>
      <li key={index} data-severity={finding.severity}><strong>
        {finding.severity === 'error' ? 'Falha' : finding.severity === 'warning' ? 'Aviso' : 'Informação'}
      </strong> · {finding.start}–{finding.end} {finding.unit === 'sample' ? 'amostras' : 'quadros'}
        {finding.trackId && ` · ${finding.trackId}`}<p>{finding.evidence}</p></li>)}</ul> : <p>Nenhum evento encontrado nesta janela.</p>}
    <details><summary>Limites medidos</summary><p>
      Preto em {number.format(report.limits.blackPixelFraction * 100)}% da área com luma até {number.format(report.limits.blackLumaFraction * 100)}%.
      Pico de {report.limits.clipDbfs} dBFS. Sincronismo de {number.format(report.limits.syncSeconds * 1000)} ms.
      Legendas com até {report.limits.captionMaxCharactersPerSecond} caracteres/s, pelo menos {report.limits.captionMinFrames} quadros e até {report.limits.captionMaxEstimatedLines} linhas estimadas.
    </p></details>
  </div>
}
