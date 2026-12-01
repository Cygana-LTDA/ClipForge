import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  cancelVerticalAdJob, isActiveJob, isDefinitiveError, jobStatusLabels, readMusicJobs, readPending, readTrackCatalog,
  seconds, storePending, submitMusicJob, validateMusicJob, verticalAdError, verticalAdVideoUrl,
} from './verticalAdsApi'
import type {
  JobStatus, MusicJobPlan, MusicJobRequest, PendingMusicJob, Track, TrackCatalog, VerticalAdDetail, VerticalAdMusicJob,
  VerticalAdMusicJobs, VerticalAdTake,
} from './verticalAdsApi'

const NAME_PATTERN = /^\d{3} - [^\\/:*?"<>|]*[^\\/:*?"<>|\s.]\.mp4$/i
const NAME_LIMIT = 150
const CUSTOM = '__custom'
const baseName = (path: string) => path.split(/[\\/]/).pop() ?? ''

type AnchorGroup = { take: string; options: { value: string; label: string }[] }

/** Anchors follow the edit.json syntax: `R1` (take start), `R1:word`, `R1:word#2` (2nd occurrence) and `end`. */
function anchorGroups(takes: VerticalAdTake[]): AnchorGroup[] {
  return takes.map(take => {
    const seen = new Map<string, number>()
    const words = (take.text ?? '').replace(/\|/g, ' ').split(/\s+/).filter(Boolean).flatMap(raw => {
      const word = raw.replace(/[^\p{L}\p{N}]/gu, '')
      if (!word) return []
      const count = (seen.get(word.toLocaleLowerCase('pt-BR')) ?? 0) + 1
      seen.set(word.toLocaleLowerCase('pt-BR'), count)
      const value = `${take.id}:${word}${count > 1 ? `#${count}` : ''}`
      return [{ value, label: `${value}${raw.startsWith('*') ? ' · palavra-chave' : ''}` }]
    })
    return { take: take.id, options: [{ value: take.id, label: `${take.id} · início do trecho` }, ...words] }
  })
}

/**
 * The build refuses a mix whose track drop (`dropAt`, seconds into the track) is earlier than the anchor's time in the
 * delivered video (`drop_before_anchor`): the track starts at anchor − dropAt, so that must not be negative. The safest
 * take-start anchor is the latest take whose `out` still fits; returns '' when no take qualifies or times are unknown.
 */
function suggestedAnchor(takes: VerticalAdTake[], dropAt: number | null | undefined) {
  if (dropAt == null || !Number.isFinite(dropAt)) return ''
  const fitting = takes.filter(take => take.out != null && take.out <= dropAt)
  if (!fitting.length) return ''
  return fitting.reduce((best, take) => (take.out ?? 0) > (best.out ?? 0) ? take : best).id
}

function suggestedName(ad: VerticalAdDetail, jobs: VerticalAdMusicJob[]) {
  // Failed and cancelled jobs leave no file behind, so their numbers can be reused.
  const kept = jobs.filter(job => job.status !== 'failed' && job.status !== 'cancelled')
  const names = [ad.output.path, ...kept.flatMap(job => [job.outputName, job.outputPath])].filter((name): name is string => !!name).map(baseName)
  const numbers = names.map(name => /^(\d{3}) - /.exec(name)?.[1]).filter((value): value is string => !!value).map(Number)
  const next = String((numbers.length ? Math.max(...numbers) : 0) + 1).padStart(3, '0')
  const title = /^\d{3} - (.+)\.mp4$/i.exec(baseName(ad.output.path ?? ''))?.[1] ?? ad.title.replace(/^\d{3} - /, '')
  return `${next} - ${title}.mp4`
}

/** The API's `applicable` also checks that the note and the audio file exist; without it only the note is known. */
function trackBlocker(track: Track) {
  if (!track.licenseNote) return 'Sem nota de licença · indisponível'
  if (track.licenseNoteExists === false) return 'Nota de licença não encontrada · indisponível'
  if (track.fileExists === false) return 'Arquivo da faixa ausente · indisponível'
  if (track.applicable === false) return 'Indisponível'
  return null
}

function TrackOption({ track, checked, disabled, onSelect }: { track: Track; checked: boolean; disabled: boolean; onSelect: () => void }) {
  const blocker = trackBlocker(track)
  const licensed = !blocker
  return <li className="va-track" data-disabled={!licensed}>
    <label>
      <input type="radio" name="va-track" value={track.id} checked={checked} disabled={disabled || !licensed} onChange={onSelect}
        aria-describedby={`va-track-${track.id}`} />
      <span><strong>{track.title ?? track.id}</strong>{track.author && <span className="va-muted"> · {track.author}</span>}</span>
    </label>
    <div id={`va-track-${track.id}`} className="va-track-meta">
      <span>{track.bpm != null ? `${track.bpm.toLocaleString('pt-BR')} BPM` : 'BPM não medido'}</span>
      <span>Virada em {seconds(track.dropAt)}</span>
      <span>Duração {seconds(track.duration)}</span>
      {licensed ? <span className="va-flag" data-on="true">Licença confirmada</span>
        : <span className="va-flag" data-on="false">{blocker}</span>}
      {track.contentIdFree === false && <span className="va-flag" data-on="warn">Pode ter Content ID</span>}
      {track.contentIdFree === true && <span className="va-muted">Sem Content ID</span>}
    </div>
    {(track.licenseNote || track.sourceUrl) && <p className="va-muted va-track-source">
      {track.licenseNote && <>Nota: <code>{track.licenseNote}</code></>}{track.licenseNote && track.sourceUrl && ' · '}
      {track.sourceUrl && <>Origem: <code>{track.sourceUrl}</code></>}</p>}
  </li>
}

function PlanSummary({ plan }: { plan: MusicJobPlan }) {
  const known = new Set(['trackId', 'dropOn', 'dropAt', 'outputName', 'outputPath', 'warnings', 'videoSource', 'dryRun', 'slug', 'track'])
  const extra = Object.entries(plan).filter(([key, value]) => !known.has(key) && value != null && typeof value !== 'object')
  return <dl className="va-facts">
    {plan.outputPath && <div className="is-wide"><dt>Arquivo novo</dt><dd><code>{plan.outputPath}</code></dd></div>}
    {plan.videoSource && <div className="is-wide"><dt>Vídeo usado (sem reprocessar quadros)</dt>
      <dd>{plan.videoSource === 'stems' ? 'Stems do build (stems/video.mp4)' : plan.videoSource === 'delivered' ? 'MP4 entregue (remux do vídeo)' : <code>{plan.videoSource}</code>}</dd></div>}
    {plan.dropOn && <div><dt>Âncora</dt><dd><code>{plan.dropOn}</code></dd></div>}
    {plan.dropAt != null && <div><dt>Virada na faixa</dt><dd>{seconds(plan.dropAt)}</dd></div>}
    {extra.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'number' ? value.toLocaleString('pt-BR') : String(value)}</dd></div>)}
  </dl>
}

export default function VerticalAdMusicPanel({ ad }: { ad: VerticalAdDetail }) {
  const [catalog, setCatalog] = useState<TrackCatalog | null>()
  const [catalogError, setCatalogError] = useState('')
  const [jobs, setJobs] = useState<VerticalAdMusicJobs>()
  const [jobsError, setJobsError] = useState('')
  const [reload, setReload] = useState(0)
  const [trackId, setTrackId] = useState('')
  const groups = useMemo(() => anchorGroups(ad.takes), [ad.takes])
  const knownAnchors = useMemo(() => new Set(['end', ...groups.flatMap(group => group.options.map(option => option.value))]), [groups])
  const initialAnchor = ad.music?.dropOn ?? ''
  const [anchor, setAnchor] = useState(initialAnchor && !knownAnchors.has(initialAnchor) ? CUSTOM : initialAnchor)
  const [customAnchor, setCustomAnchor] = useState(initialAnchor && !knownAnchors.has(initialAnchor) ? initialAnchor : '')
  const [dropAt, setDropAt] = useState('')
  // Once the user picks an anchor (or the edit already has one) it is never replaced by the automatic suggestion.
  const [anchorManual, setAnchorManual] = useState(!!initialAnchor)
  const [outputName, setOutputName] = useState<string | null>(null)
  const [errors, setErrors] = useState<Partial<Record<'track' | 'anchor' | 'dropAt' | 'outputName', string>>>({})
  const [plan, setPlan] = useState<{ signature: string; value: MusicJobPlan }>()
  const [pending, setPending] = useState(() => readPending<PendingMusicJob>(ad.slug, 'music'))
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ error?: boolean; text: string }>()
  const [playingId, setPlayingId] = useState('')
  const inFlight = useRef(false)
  const jobsRef = useRef<VerticalAdMusicJobs | undefined>(undefined)

  const applyJobs = useCallback((next: VerticalAdMusicJobs) => {
    // Opens the player for a version that finished while the panel was watching it.
    const before = jobsRef.current
    const finished = next.jobs.find(job => job.status === 'completed' && before?.jobs.some(old => old.id === job.id && isActiveJob(old)))
    if (finished) setPlayingId(finished.id)
    jobsRef.current = next
    setJobs(next)
    setJobsError('')
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    readTrackCatalog(controller.signal).then(value => {
      if (!controller.signal.aborted) { setCatalog(value); setCatalogError('') }
    }).catch((failure: unknown) => { if (!controller.signal.aborted) setCatalogError(verticalAdError(failure)) })
    readMusicJobs(ad.slug, controller.signal).then(value => {
      if (!controller.signal.aborted) applyJobs(value)
    }).catch((failure: unknown) => { if (!controller.signal.aborted) setJobsError(verticalAdError(failure)) })
    return () => controller.abort()
  }, [ad.slug, reload, applyJobs])

  const anyActive = jobs?.jobs.some(isActiveJob) ?? false
  useEffect(() => {
    if (!anyActive) return
    const controller = new AbortController()
    const poll = window.setInterval(() => {
      readMusicJobs(ad.slug, controller.signal).then(value => { if (!controller.signal.aborted) applyJobs(value) })
        .catch((failure: unknown) => { if (!controller.signal.aborted) setJobsError(verticalAdError(failure)) })
    }, 1250)
    return () => { controller.abort(); window.clearInterval(poll) }
  }, [ad.slug, anyActive, applyJobs])

  const tracks = catalog?.tracks ?? []
  const track = tracks.find(entry => entry.id === trackId)
  const jobList = [...(jobs?.jobs ?? [])].sort((a, b) => (b.createdAt ?? '').localeCompare(a.createdAt ?? ''))
  const name = outputName ?? suggestedName(ad, jobList)
  const locked = busy || !!pending
  const typedDropAt = Number(dropAt.trim().replace(',', '.'))
  const effectiveDropAt = dropAt.trim() && Number.isFinite(typedDropAt) ? typedDropAt : track?.dropAt ?? null

  /** Re-suggests the anchor for the drop in effect unless the user already chose one by hand. */
  function autoAnchor(nextDropAt: number | null | undefined) {
    if (!anchorManual) setAnchor(suggestedAnchor(ad.takes, nextDropAt))
  }

  /** The request exactly as it would be sent; the dry run is only valid for this same request. */
  function draftRequest(): MusicJobRequest {
    const dropOn = anchor === CUSTOM ? customAnchor.trim() : anchor
    const dropText = dropAt.trim().replace(',', '.')
    return { trackId, outputName: name.trim(), ...(dropOn ? { dropOn } : {}), ...(dropText ? { dropAt: Number(dropText) } : {}) }
  }

  function buildRequest(): MusicJobRequest | undefined {
    const value = draftRequest()
    const next: typeof errors = {}
    if (!track) next.track = 'Escolha uma faixa do catálogo.'
    else if (trackBlocker(track)) next.track = 'Esta faixa não tem licença confirmada e não pode ser aplicada.'
    if (anchor === CUSTOM && (!value.dropOn || /\s/.test(value.dropOn) || value.dropOn.length > 64)) next.anchor = 'Escreva uma âncora sem espaços, como R4:pixel ou end-0.2 (até 64 caracteres).'
    if (value.dropAt !== undefined && (!Number.isFinite(value.dropAt) || value.dropAt < 0 || (track?.duration != null && value.dropAt >= track.duration))) {
      next.dropAt = `Informe um segundo a partir de 0 e menor que ${track?.duration != null ? seconds(track.duration) : 'a duração da faixa'}.`
    }
    if (!NAME_PATTERN.test(value.outputName) || value.outputName.length > NAME_LIMIT) next.outputName = 'Use o formato “NNN - Título.mp4”, sem barras nem caracteres reservados do Windows.'
    setErrors(next)
    return Object.keys(next).length ? undefined : value
  }

  const execute = useCallback(async (action: () => Promise<void>) => {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true); setNotice(undefined)
    try { await action() }
    catch (error) { setNotice({ error: true, text: verticalAdError(error) }) }
    finally { inFlight.current = false; setBusy(false) }
  }, [])

  function validate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = buildRequest()
    if (!value) return
    void execute(async () => {
      setPlan(undefined)
      const result = await validateMusicJob(ad.slug, value)
      setPlan({ signature: JSON.stringify(value), value: result })
      setNotice({ text: 'Validação concluída. Confira o resumo e aplique a trilha.' })
    })
  }

  function send(item: PendingMusicJob) {
    void execute(async () => {
      setPending(item); storePending(ad.slug, 'music', item)
      try {
        const job = await submitMusicJob(ad.slug, item)
        setPending(null); storePending(ad.slug, 'music', null)
        setPlan(undefined); setOutputName(null)
        setNotice({ text: 'Job de trilha criado. O progresso aparece abaixo.' })
        const current = await readMusicJobs(ad.slug).catch(() => undefined)
        const base = current ?? jobsRef.current ?? { jobs: [] }
        applyJobs(base.jobs.some(entry => entry.id === job.id) ? base : { ...base, jobs: [job, ...base.jobs] })
      } catch (error) {
        if (isDefinitiveError(error)) { setPending(null); storePending(ad.slug, 'music', null); setPlan(undefined) }
        throw error
      }
    })
  }

  function apply() {
    const value = buildRequest()
    if (!value || pending) return
    if (plan?.signature !== JSON.stringify(value)) { setNotice({ error: true, text: 'Os campos mudaram depois da validação. Valide de novo antes de aplicar.' }); return }
    send({ key: crypto.randomUUID(), request: value })
  }

  function cancel(job: VerticalAdMusicJob) {
    void execute(async () => {
      await cancelVerticalAdJob(job.id)
      setNotice({ text: 'Cancelamento solicitado. O arquivo parcial é removido pelo job.' })
      applyJobs(await readMusicJobs(ad.slug))
    })
  }

  const playing = jobList.find(job => job.id === playingId)
  const validated = !!plan && plan.signature === JSON.stringify(draftRequest())

  return <div className="va-section va-music">
    <div className="production-media-heading">
      <h2>Trilha</h2>
      <button type="button" className="production-button" disabled={busy} onClick={() => setReload(value => value + 1)}>Atualizar catálogo e jobs</button>
    </div>
    <div className="production-gate va-gate">
      <p><strong>Aplicar trilha não publica nada.</strong> O job remixa só o áudio com a faixa escolhida e grava um MP4 novo ao lado da saída do edit, sem renderizar os quadros de novo e sem sobrescrever entregas. Só faixas com licença confirmada no catálogo podem ser aplicadas.</p>
    </div>
    {ad.music && <p className="va-note">O edit atual já usa <code>{ad.music.file}</code>{ad.music.license && <> ({ad.music.license})</>}{ad.music.dropOn && <>, com virada em <code>{ad.music.dropOn}</code></>}.</p>}
    {!ad.output.exists && !ad.stems && <p className="production-feedback is-error" role="alert">Este workspace não tem MP4 entregue nem stems. Renderize pela Skill antes de aplicar uma trilha.</p>}
    {notice && <p className={`production-feedback is-${notice.error ? 'error' : 'success'}`} role={notice.error ? 'alert' : 'status'}>{notice.text}</p>}
    {busy && <p className="production-feedback" role="status">Aguardando resposta da API local…</p>}
    {pending && !busy && <div className="production-feedback production-pending">
      <p role="status">O pedido de trilha <code>{pending.request.outputName}</code> ainda não foi confirmado pela API.</p>
      <div className="production-actions">
        <button type="button" className="production-button is-primary" onClick={() => send(pending)}>Reenviar pedido</button>
        <button type="button" className="production-button" onClick={() => { setPending(null); storePending(ad.slug, 'music', null) }}>Descartar</button>
      </div>
    </div>}

    <form className="production-form" onSubmit={validate} noValidate>
      <fieldset disabled={locked}>
        <fieldset className="va-tracks">
          <legend>Faixa do catálogo</legend>
          {catalogError && <p className="production-feedback is-error" role="alert">{catalogError}</p>}
          {catalog === undefined && !catalogError && <p role="status" className="va-muted">Lendo o catálogo de trilhas…</p>}
          {catalog === null && <div className="production-empty"><p>O catálogo <code>Clips/_trilhas/catalogo.json</code> não existe. Guarde as faixas licenciadas com a nota de licença em <code>Clips/_trilhas/</code> e gere o catálogo:</p>
            <pre className="va-command">python skills/clipforge-vertical-ad/scripts/music.py scan</pre></div>}
          {catalog && tracks.length === 0 && <p className="production-empty">O catálogo não tem faixas.</p>}
          {tracks.length > 0 && <ul className="va-track-list">{tracks.map(entry => <TrackOption key={entry.id} track={entry} checked={entry.id === trackId}
            disabled={locked} onSelect={() => { setTrackId(entry.id); autoAnchor(dropAt.trim() ? effectiveDropAt : entry.dropAt); setErrors(current => ({ ...current, track: undefined })) }} />)}</ul>}
          {errors.track && <p role="alert" className="production-feedback is-error">{errors.track}</p>}
        </fieldset>
        <div className="va-music-fields">
          <label>Âncora da virada (dropOn)
            <select value={anchor} onChange={event => { setAnchor(event.target.value); setAnchorManual(true) }} aria-describedby="va-anchor-help va-anchor-rule">
              <option value="">Sem âncora (início do último trecho)</option>
              {groups.map(group => <optgroup key={group.take} label={`Trecho ${group.take}`}>
                {group.options.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
              </optgroup>)}
              <option value="end">end · início da tela final</option>
              <option value={CUSTOM}>Outra âncora (texto livre)</option>
            </select>
          </label>
          {anchor === CUSTOM && <label>Âncora em texto
            <input value={customAnchor} onChange={event => setCustomAnchor(event.target.value)} placeholder="R4:pixel-0.1" maxLength={64}
              aria-invalid={!!errors.anchor} aria-describedby="va-anchor-help" />
          </label>}
          <label>Virada na faixa em segundos (opcional)
            <input value={dropAt} inputMode="decimal" onChange={event => {
              setDropAt(event.target.value)
              const typed = Number(event.target.value.trim().replace(',', '.'))
              autoAnchor(event.target.value.trim() && Number.isFinite(typed) ? typed : track?.dropAt)
            }}
              placeholder={track?.dropAt != null ? `catálogo: ${track.dropAt.toLocaleString('pt-BR')}` : 'padrão do catálogo'} aria-invalid={!!errors.dropAt} />
          </label>
          <label>Nome do arquivo novo
            <input value={name} onChange={event => setOutputName(event.target.value)} maxLength={NAME_LIMIT} aria-invalid={!!errors.outputName}
              aria-describedby="va-name-help" />
          </label>
        </div>
        <p id="va-anchor-rule" className="va-note">A virada da faixa precisa cair depois do início da faixa: a música começa em
          (tempo da âncora no vídeo − virada na faixa), então a âncora não pode estar depois de {effectiveDropAt != null ? seconds(effectiveDropAt) : 'a virada da faixa'} do vídeo.
          {!anchorManual && track && (anchor
            ? <> Âncora sugerida: <strong>{anchor}</strong>, o início de trecho mais tardio que respeita a regra.</>
            : <> Nenhum início de trecho respeita a regra com essa virada; escolha uma palavra anterior ou informe outra virada.</>)}
          {anchorManual && <> <button type="button" className="va-inline-button" onClick={() => { setAnchorManual(false); setAnchor(suggestedAnchor(ad.takes, effectiveDropAt)) }}>Usar sugestão</button></>}</p>
        <p id="va-anchor-help" className="va-muted">A âncora usa a sintaxe do <code>edit.json</code>: <code>R1</code> é o início do trecho, <code>R1:palavra</code> o início da palavra, <code>#2</code> a segunda ocorrência e <code>+0.1</code>/<code>-0.3</code> deslocam.</p>
        <p id="va-name-help" className="va-muted">Formato <code>NNN - Título.mp4</code>, gravado na pasta da saída do edit. A API recusa um nome que já exista.
          {outputName !== null && <> <button type="button" className="va-inline-button" onClick={() => setOutputName(null)}>Usar sugestão</button></>}</p>
        {(errors.anchor || errors.dropAt || errors.outputName) && <ul className="production-feedback is-error va-errors" role="alert">
          {[errors.anchor, errors.dropAt, errors.outputName].filter(Boolean).map(text => <li key={text}>{text}</li>)}</ul>}
        <div className="production-actions">
          <button type="submit" className="production-button">Validar</button>
          <button type="button" className="production-button is-primary" disabled={!validated} onClick={apply}>Aplicar trilha</button>
        </div>
      </fieldset>
    </form>
    {plan && <div className="production-media-group" aria-live="polite">
      <h3>Validação {validated ? 'atual' : 'desatualizada'}</h3>
      {!validated && <p>Os campos mudaram depois da validação. Valide de novo para aplicar.</p>}
      <PlanSummary plan={plan.value} />
      {plan.value.warnings?.length ? <ul className="va-warnings">{plan.value.warnings.map(text => <li key={text}>{text}</li>)}</ul> : null}
    </div>}

    <div className="production-media-group">
      <h3>Versões com trilha</h3>
      {jobsError && <p className="production-feedback is-error" role="alert">{jobsError}</p>}
      {!jobs && !jobsError && <p role="status" className="va-muted">Consultando jobs de trilha…</p>}
      {jobs && jobList.length === 0 && <p className="production-empty">Nenhuma trilha foi aplicada a este anúncio.</p>}
      {jobList.length > 0 && <ul className="production-media-list">{jobList.map(job => {
        const trackTitle = tracks.find(entry => entry.id === job.trackId)?.title ?? job.trackId ?? 'Faixa'
        const status = jobStatusLabels[job.status as JobStatus] ?? job.status
        return <li key={job.id} className="production-media-item va-job" data-status={job.status}>
          <div className="production-media-heading"><strong>{job.outputName ?? (job.outputPath ? baseName(job.outputPath) : 'Versão com trilha')}</strong>
            <span className="va-status" data-status={job.status}>{status}</span></div>
          <p className="production-media-metadata">{trackTitle}{job.createdAt && ` · ${new Date(job.createdAt).toLocaleString('pt-BR')}`}</p>
          {isActiveJob(job) && <div className="production-actions va-job-progress">
            <label className="production-media-progress">Progresso {job.progress}% <progress max={100} value={job.progress} /></label>
            <button type="button" className="production-button is-danger" disabled={busy} onClick={() => cancel(job)}>Cancelar job</button>
          </div>}
          {job.status === 'cancelled' && !job.errorMessage && <p>Job cancelado. Nenhum arquivo novo ficou na pasta de saída.</p>}
          {job.status === 'completed' && job.output && (job.output.lufs != null || job.output.truePeak != null) && <p className="production-media-metadata">
            {job.output.lufs != null && `${job.output.lufs.toLocaleString('pt-BR')} LUFS`}{job.output.lufs != null && job.output.truePeak != null && ' · '}
            {job.output.truePeak != null && `${job.output.truePeak.toLocaleString('pt-BR')} dBTP`}</p>}
          {job.errorMessage && <p role={job.status === 'failed' ? 'alert' : undefined} className={job.status === 'failed' ? 'va-error-text' : undefined}>{job.errorMessage}</p>}
          {job.status === 'completed' && job.outputExists !== false && <button type="button" className="production-button"
            aria-pressed={playingId === job.id} onClick={() => setPlayingId(current => current === job.id ? '' : job.id)}>
            {playingId === job.id ? 'Fechar player' : 'Ouvir esta versão'}</button>}
          {job.status === 'completed' && job.outputExists === false && <p className="va-error-text">O arquivo desta versão não está mais na pasta de saída.</p>}
        </li>
      })}</ul>}
      {playing && <div className="va-version-player">
        <video key={playing.id} src={verticalAdVideoUrl(ad.slug, playing)} controls playsInline preload="metadata"
          aria-label={`Versão com trilha ${playing.outputName ?? ''}`} />
        {playing.outputPath && <p className="va-muted"><code>{playing.outputPath}</code></p>}
      </div>}
    </div>
  </div>
}
