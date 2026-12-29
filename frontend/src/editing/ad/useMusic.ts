import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { adProblem, cancelVerticalAdJob, isActiveJob, isDefinitiveError, readMusicJobs, readPending, readTrackCatalog, seconds, storePending, submitMusicJob, validateMusicJob } from './adApi'
import type { MusicJobPlan, MusicJobRequest, PendingMusicJob, Said, Track, TrackCatalog, VerticalAdDetail, VerticalAdMusicJob, VerticalAdMusicJobs } from './adApi'
import { anchorGroups, defaultAnchor, isVideoName, suggestedAnchor, suggestedName, trackBlocker } from './adMusic'
import type { Notice } from './AdParts'
import { leaveAnswer, settlePending, useHere, useLateAnswer } from './lateAnswer'
import { focusOn } from './useKeptFocus'

/** The choice of a point written by hand. */
export const CUSTOM = '__custom'
type Field = 'track' | 'anchor' | 'dropAt' | 'outputName'

export type Music = ReturnType<typeof useMusic>

const anotherWaits: Notice = { error: true, text: 'Um pedido ainda espera resposta. Envie de novo ou descarte, e depois faça este.' }
const focusForm = () => focusOn('.desk-options .ad-form [type="submit"]')

/**
 * The songs, the request of a version with one of them and the versions already made. `opened`: the tool was opened, so there is something to read.
 * `onLate`: a refusal that came while the person was in another ad.
 */
export function useMusic(ad: VerticalAdDetail, opened: boolean, onLate: (notice: Notice) => void) {
  const [catalog, setCatalog] = useState<TrackCatalog | null>()
  const [catalogProblem, setCatalogProblem] = useState<Said>()
  const [jobs, setJobs] = useState<VerticalAdMusicJobs>()
  const [jobsProblem, setJobsProblem] = useState<Said>()
  const [turn, setTurn] = useState(0)
  const [trackId, setTrackId] = useState('')
  const groups = useMemo(() => anchorGroups(ad.takes), [ad.takes])
  const initialAnchor = ad.music?.dropOn ?? ''
  const [byHand] = useState(() => !!initialAnchor && initialAnchor !== 'end' && !groups.some(group => group.options.some(option => option.value === initialAnchor)))
  const [anchor, setAnchor] = useState(byHand ? CUSTOM : initialAnchor)
  const [customAnchor, setCustomAnchor] = useState(byHand ? initialAnchor : '')
  const [dropAt, setDropAt] = useState('')
  // Once the user picks an anchor (or the edit already has one) it is never replaced by the automatic suggestion.
  const [anchorManual, setAnchorManual] = useState(!!initialAnchor)
  const [outputName, setOutputName] = useState<string | null>(null)
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({})
  const [plan, setPlan] = useState<{ signature: string; value: MusicJobPlan }>()
  const [pending, setPending] = useState(() => readPending<PendingMusicJob>(ad.slug, 'music'))
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice>()
  const [playingId, setPlayingId] = useState('')
  const inFlight = useRef(false)
  const here = useHere()
  const jobsRef = useRef<VerticalAdMusicJobs | undefined>(undefined)

  const applyJobs = useCallback((next: VerticalAdMusicJobs) => {
    // Takes to the stage a version that finished while the screen was watching it.
    const before = jobsRef.current
    const finished = next.jobs.find(job => job.status === 'completed' && before?.jobs.some(old => old.id === job.id && isActiveJob(old)))
    if (finished) setPlayingId(finished.id)
    jobsRef.current = next
    setJobs(next)
    setJobsProblem(undefined)
  }, [])

  useEffect(() => {
    if (!opened) return
    const controller = new AbortController()
    readTrackCatalog(controller.signal).then(value => { if (!controller.signal.aborted) { setCatalog(value); setCatalogProblem(undefined) } })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setCatalogProblem(adProblem(failure)) })
    readMusicJobs(ad.slug, controller.signal).then(value => { if (!controller.signal.aborted) applyJobs(value) })
      .catch((failure: unknown) => { if (!controller.signal.aborted) setJobsProblem(adProblem(failure)) })
    return () => controller.abort()
  }, [ad.slug, opened, turn, applyJobs])

  const anyActive = jobs?.jobs.some(isActiveJob) ?? false
  useEffect(() => {
    if (!anyActive) return
    const controller = new AbortController()
    const poll = window.setInterval(() => {
      readMusicJobs(ad.slug, controller.signal).then(value => { if (!controller.signal.aborted) applyJobs(value) })
        .catch((failure: unknown) => { if (!controller.signal.aborted) setJobsProblem(adProblem(failure)) })
    }, 1250)
    return () => { controller.abort(); window.clearInterval(poll) }
  }, [ad.slug, anyActive, applyJobs])

  const tracks = catalog?.tracks ?? []
  const track = tracks.find(entry => entry.id === trackId)
  const versions = [...(jobs?.jobs ?? [])].sort((a, b) => (b.createdAt ?? '').localeCompare(a.createdAt ?? ''))
  const name = outputName ?? suggestedName(ad, versions)
  const numberIn = (text: string) => text.trim() && Number.isFinite(Number(text.trim().replace(',', '.'))) ? Number(text.trim().replace(',', '.')) : undefined
  const effectiveDropAt = numberIn(dropAt) ?? track?.dropAt ?? null

  /** A track made for a point of the video keeps it; any other gets the latest take start its drop still reaches. */
  const suggestion = (nextTrack: Track | undefined, nextDropAt: number | null | undefined) => nextTrack?.dropOn ? '' : suggestedAnchor(ad.takes, nextDropAt)
  /** Re-suggests the anchor for the drop in effect unless the user already chose one by hand. */
  function autoAnchor(nextTrack: Track | undefined, nextDropAt: number | null | undefined) { if (!anchorManual) setAnchor(suggestion(nextTrack, nextDropAt)) }

  /** The request exactly as it would be sent; the dry run is only valid for this same request. */
  function draftRequest(): MusicJobRequest {
    const dropOn = anchor === CUSTOM ? customAnchor.trim() : anchor
    const dropText = dropAt.trim().replace(',', '.')
    return { trackId, outputName: name.trim(), ...(dropOn ? { dropOn } : {}), ...(dropText ? { dropAt: Number(dropText) } : {}) }
  }

  function buildRequest(): MusicJobRequest | undefined {
    const value = draftRequest()
    const next: typeof errors = {}
    if (!track) next.track = 'Escolha uma música na lista.'
    else if (trackBlocker(track)) next.track = 'Esta música não pode ser usada. O motivo está na lista.'
    if (anchor === CUSTOM && (!value.dropOn || /\s/.test(value.dropOn) || value.dropOn.length > 64)) next.anchor = 'Escreva o ponto sem espaços, como R4:palavra ou end-0.2 (até 64 letras).'
    if (value.dropAt !== undefined && (!Number.isFinite(value.dropAt) || value.dropAt < 0 || (track?.duration != null && value.dropAt >= track.duration))) {
      next.dropAt = `Escreva um segundo a partir de 0 e antes ${track?.duration != null ? `de ${seconds(track.duration)}` : 'do fim da música'}.`
    }
    if (!isVideoName(value.outputName)) next.outputName = 'Use um nome como «012 - Título.mp4», sem barras nem os sinais que o Windows não aceita.'
    setErrors(next)
    return Object.keys(next).length ? undefined : value
  }

  async function execute(action: () => Promise<void>) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true); setNotice(undefined)
    try { await action() }
    catch (error) { setNotice({ error: true, ...adProblem(error) }) }
    finally { inFlight.current = false; setBusy(false) }
  }

  function check() {
    if (pending && !busy) { setNotice(anotherWaits); return }
    const value = buildRequest()
    if (!value) return
    void execute(async () => {
      setPlan(undefined)
      const result = await validateMusicJob(ad.slug, value)
      setPlan({ signature: JSON.stringify(value), value: result })
      setNotice({ text: 'Tudo certo. Veja o resumo e aplique a música.' })
    })
  }

  function send(item: PendingMusicJob) {
    void execute(async () => {
      setPending(item); storePending(ad.slug, 'music', item)
      try {
        const job = await submitMusicJob(ad.slug, item)
        settlePending(ad.slug, 'music', item.key)
        if (!here.current) { leaveAnswer(ad.slug, 'music', { key: item.key, settled: true }); return }
        setPending(null)
        setPlan(undefined); setOutputName(null)
        setNotice({ text: 'Pedido feito. O andamento aparece em «Versões com música».' })
        const current = await readMusicJobs(ad.slug).catch(() => undefined)
        const base = current ?? jobsRef.current ?? { jobs: [] }
        applyJobs(base.jobs.some(entry => entry.id === job.id) ? base : { ...base, jobs: [job, ...base.jobs] })
      } catch (error) {
        const settled = isDefinitiveError(error)
        if (settled) settlePending(ad.slug, 'music', item.key)
        if (!here.current) {
          const said = adProblem(error)
          leaveAnswer(ad.slug, 'music', { key: item.key, settled, notice: { ...said, error: true, text: `No pedido do vídeo «${item.request.outputName}»: ${said.text}` } })
          return
        }
        if (settled) { setPending(null); setPlan(undefined) }
        throw error
      }
    })
  }
  useLateAnswer(ad.slug, 'music', ({ key, settled, notice: late }) => {
    if (settled) setPending(current => current?.key === key ? null : current)
    if (late) onLate(late)
    else setTurn(value => value + 1)
  })

  function apply() {
    if (busy) return
    if (pending) { setNotice(anotherWaits); return }
    const value = buildRequest()
    if (!value) return
    if (plan?.signature !== JSON.stringify(value)) { setNotice({ error: true, text: plan ? 'Algo mudou depois da conferência. Confira de novo antes de aplicar.' : 'Clique em «Conferir» antes de aplicar.' }); return }
    send({ key: crypto.randomUUID(), request: value })
  }

  return {
    catalog, catalogProblem, tracks, track, jobs, jobsProblem, versions, groups, anchor, customAnchor, setCustomAnchor, dropAt, name, named: outputName !== null, setOutputName, errors, pending, busy, notice, anchorManual, effectiveDropAt,
    plan: plan?.value, checked: !!plan && plan.signature === JSON.stringify(draftRequest()), fallback: defaultAnchor(ad, track), locked: busy || !!pending,
    playing: versions.find(job => job.id === playingId), check, apply,
    readAgain: () => { if (!busy) setTurn(value => value + 1) },
    hear: (id: string) => setPlayingId(id),
    pickTrack: (entry: Track) => { setTrackId(entry.id); autoAnchor(entry, numberIn(dropAt) ?? entry.dropAt); setErrors(current => ({ ...current, track: undefined })) },
    pickAnchor: (value: string) => { setAnchor(value); setAnchorManual(true) },
    suggestAnchor: () => { setAnchorManual(false); setAnchor(suggestion(track, effectiveDropAt)) },
    writeDropAt: (text: string) => { setDropAt(text); autoAnchor(track, numberIn(text) ?? track?.dropAt) },
    // The buttons of what waits go away with it.
    sendAgain: () => { if (pending) { focusForm(); send(pending) } },
    drop: () => { setPending(null); storePending(ad.slug, 'music', null); focusForm() },
    cancel: (job: VerticalAdMusicJob) => void execute(async () => {
      await cancelVerticalAdJob(job.id)
      setNotice({ text: 'Cancelamento pedido. O arquivo pela metade é apagado.' })
      applyJobs(await readMusicJobs(ad.slug))
    }),
  }
}
