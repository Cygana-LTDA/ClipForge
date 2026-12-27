import { useCallback, useEffect, useId, useRef, useState } from 'react'
import type { FormEvent, MouseEvent } from 'react'
import { API, request } from '../../shared/projectMedia'
import { navigate } from '../../shared/navigation'
import { useSequenceScreen } from '../base/useSequenceScreen'

const kinds = { scene_cut: 'Mudança de cena', silence: 'Silêncio', video_gap: 'Lacuna de vídeo', audio_gap: 'Lacuna de áudio' }
const priorities = { high: 'Alta', medium: 'Média', low: 'Baixa' }
const decisions = { confirmed: 'Confirmado', dismissed: 'Descartado', pending: 'Pendente' }
const actions = { confirmed: 'Confirmar alerta', dismissed: 'Descartar alerta', pending: 'Marcar como pendente' }
const numbers = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })
type Decision = keyof typeof decisions
type Entry = { version: number; decision: Decision; note?: string; createdAt: string }
type Origin = {
  trackId: string; itemId: string; outputUnit: string; outputStart: number; outputEnd: number; streamIndex: number
  timeBase: { numerator: number; denominator: number }; itemStartPts: number; itemEndPts: number
  transcript?: { revisionId: string; contentHash: string; startWordIndex?: number; endWordIndex?: number }
  wordSelection?: { transcriptRevisionId: string; contentHash: string; startWordIndex: number; endWordIndex: number }
}
type Alert = {
  id: string; kind: keyof typeof kinds; priority: keyof typeof priorities; clock: 'frame' | 'sample'; start: number; end: number
  method: string; sceneScore?: number; annotation: { text: string; origins: Origin[] }; frames: number[]
}
type Perception = {
  report: {
    sourceSha256: string; startFrame: number; endFrame: number; alerts: Alert[]
    limits: { sceneScore: number; silenceDbfs: number; minimumSilenceSamples: number }
    counts: { kind: keyof typeof kinds; detected: number; returned: number }[]
    frames: { frame: number; sha256: string }[]
  }
  latest: Partial<Record<string, Entry>>
}
type AlertView = { alert: Alert; decisions: Entry[] }

function interval(alert: Alert) {
  const rate = alert.clock === 'sample' ? 48000 : 30
  return `${alert.start}–${alert.end} ${alert.clock === 'sample' ? 'amostras' : 'quadros'} · ${numbers.format(alert.start / rate)}–${numbers.format(alert.end / rate)} s`
}

export default function SequencePerception({ path, revisionId, jobId, alertId, prepareAudio, proposePause }: {
  path: string; revisionId: string; jobId: string; alertId: string | null
  prepareAudio: (start: number, end: number, recoverNoise?: boolean) => void
  proposePause: (id: string, marginFrames: number) => Promise<void>
}) {
  const [data, setData] = useState<Perception | null>(null)
  const [failure, setFailure] = useState('')
  const [reload, setReload] = useState(0)
  const updateLatest = useCallback((id: string, decision?: Entry) => {
    setData(previous => previous && decision && (previous.latest[id]?.version ?? 0) < decision.version
      ? { ...previous, latest: { ...previous.latest, [id]: decision } } : previous)
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    void request<Perception>(path, { signal: controller.signal }).then(setData)
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path, reload])
  if (failure) return <div role="alert"><p>{failure}</p><button type="button" className="secondary"
    onClick={() => { setFailure(''); setReload(attempt => attempt + 1) }}>Recarregar alertas</button></div>
  if (!data) return <p role="status">Carregando alertas…</p>
  const { report, latest } = data
  const selected = report.alerts.find(alert => alert.id === alertId)
  const omitted = report.counts.filter(count => count.detected > count.returned)

  function link(alert?: string) {
    const url = new URL(window.location.href)
    url.searchParams.set('sequenceRevision', revisionId)
    url.searchParams.set('sequenceReview', jobId)
    if (alert) url.searchParams.set('sequenceAlert', alert)
    else url.searchParams.delete('sequenceAlert')
    url.hash = alert ? 'editing-sequence-alert' : 'editing-sequence-alerts'
    return url.pathname + url.search + url.hash
  }

  function follow(event: MouseEvent<HTMLAnchorElement>) {
    if (event.button !== 0 || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return
    event.preventDefault()
    navigate(event.currentTarget.href)
    if (event.currentTarget.hash !== '#editing-sequence-alerts') return
    const list = document.getElementById('editing-sequence-alerts')
    list?.scrollIntoView({ block: 'start' })
    list?.focus({ preventScroll: true })
  }

  return <div className="sequence-perception">
    <h4 id="editing-sequence-alerts" tabIndex={-1}>Alertas priorizados</h4>
    {report.alerts.length > 0 ? <ul className="sequence-perception-list">{report.alerts.map(alert => <li key={alert.id}>
      <a href={link(alert.id)} onClick={follow} aria-current={selected?.id === alert.id ? 'true' : undefined}>
        {kinds[alert.kind]} · {interval(alert)}
      </a>
      <span>Prioridade {priorities[alert.priority].toLowerCase()} · {decisions[latest[alert.id]?.decision ?? 'pending']}</span>
    </li>)}</ul> : <p>Nenhum alerta na janela analisada.</p>}
    {omitted.length > 0 && <p role="status">Encurte a janela para inspecionar os alertas que excederam o limite desta execução.
      {omitted.map(count => ` ${kinds[count.kind]} (${count.returned} de ${count.detected}).`)}</p>}
    {alertId && !selected && <p role="alert">O alerta do link não pertence a esta execução.</p>}
    {selected && <AlertDetails key={selected.id} path={`${path}/${selected.id}`} report={report}
      back={link()} follow={follow} prepareAudio={prepareAudio} proposePause={proposePause}
      onDecision={updateLatest} />}
    <details className="sequence-review-receipt">
      <summary>Métodos e limites da análise</summary>
      <p>Quadros {report.startFrame}–{report.endFrame}, com fim exclusivo. A primeira imagem da janela não tem antecessor.
        Corte de cena a partir de {numbers.format(report.limits.sceneScore)}. Silêncio até {report.limits.silenceDbfs} dBFS
        em ambos os canais por pelo menos {report.limits.minimumSilenceSamples} amostras. Flashes podem gerar alertas.</p>
      <p>SHA-256 da fonte <code>{report.sourceSha256}</code></p>
    </details>
  </div>
}

function AlertDetails({ path, report, back, follow, prepareAudio, proposePause, onDecision }: {
  path: string; report: Perception['report']; back: string; follow: (event: MouseEvent<HTMLAnchorElement>) => void
  prepareAudio: (start: number, end: number, recoverNoise?: boolean) => void; onDecision: (id: string, entry?: Entry) => void
  proposePause: (id: string, marginFrames: number) => Promise<void>
}) {
  const { format } = useSequenceScreen()
  const [view, setView] = useState<AlertView | null>(null)
  const [failure, setFailure] = useState('')
  const [saveFailure, setSaveFailure] = useState('')
  const [notice, setNotice] = useState('')
  const [reload, setReload] = useState(0)
  const [note, setNote] = useState('')
  const [decision, setDecision] = useState<Decision>('confirmed')
  const [saving, setSaving] = useState(false)
  const [broken, setBroken] = useState<number[]>([])
  const pendingRequest = useRef<{ version: number; decision: Decision; note: string; id: string } | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const title = useId()
  const loaded = Boolean(view)

  useEffect(() => {
    const controller = new AbortController()
    void request<AlertView>(path, { signal: controller.signal }).then(result => {
      if (controller.signal.aborted) return
      setView(result)
      onDecision(result.alert.id, result.decisions[0])
    })
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path, reload, onDecision])

  useEffect(() => {
    if (!loaded) return
    heading.current?.scrollIntoView({ block: 'start' })
    heading.current?.focus({ preventScroll: true })
  }, [loaded])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!view || saving) return
    const version = view.decisions[0]?.version ?? 0
    const previous = pendingRequest.current
    const id = previous?.version === version && previous.decision === decision && previous.note === note
      ? previous.id : crypto.randomUUID()
    pendingRequest.current = { version, decision, note, id }
    setSaving(true)
    setSaveFailure('')
    setNotice('')
    try {
      const saved = await request<Entry>(path + '/decisions', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ schema: 'clipforge.sequence-alert-decision', version: 1, requestId: id,
          expectedVersion: version, decision, note: note || null }),
      })
      const next = await request<AlertView>(path)
      setView(next)
      onDecision(next.alert.id, next.decisions[0] ?? saved)
      setNote('')
      pendingRequest.current = null
      setNotice('Decisão registrada.')
    } catch (error) { setSaveFailure((error as Error).message) }
    finally { setSaving(false) }
  }

  function refresh() {
    setFailure('')
    setSaveFailure('')
    setReload(attempt => attempt + 1)
  }

  if (failure) return <div role="alert"><p>{failure}</p><button type="button" className="secondary" onClick={refresh}>Recarregar alerta</button></div>
  if (!view) return <p role="status">Carregando evidências…</p>
  const { alert } = view
  return <section className="sequence-alert" aria-labelledby={title}>
    <h4 id="editing-sequence-alert" ref={heading} tabIndex={-1}><span id={title}>{kinds[alert.kind]}</span> · {interval(alert)}</h4>
    <a href={back} onClick={follow}>Voltar aos alertas</a>
    <p>{alert.annotation.text}</p>
    <p>Método <code>{alert.method}</code>{alert.sceneScore != null && ` · escore ${numbers.format(alert.sceneScore)}`}</p>
    <div className="sequence-perception-frames" data-format={format.name}>{alert.frames.map(frame => {
      const evidence = report.frames.find(entry => entry.frame === frame)
      const url = API + path + '/frames/' + frame
      return <figure key={frame}>
        {broken.includes(frame)
          ? <p role="alert">Quadro {frame} indisponível. Execute novamente a análise desta janela.</p>
          : <img src={url} alt={`Quadro ${frame} da composição`} width={format.width / 4} height={format.height / 4}
            onError={() => setBroken(frames => [...frames, frame])} />}
        <figcaption><a href={url}>Quadro {frame}</a>
          <details className="sequence-review-receipt"><summary>SHA-256</summary><code>{evidence?.sha256}</code></details>
        </figcaption>
      </figure>
    })}</div>
    {alert.clock === 'sample' && <button type="button" className="secondary"
      onClick={() => prepareAudio(alert.start, alert.end)}>Preparar escuta do intervalo</button>}
    {alert.kind === 'silence' && <>
      <button type="button" className="secondary"
        onClick={() => prepareAudio(alert.start, alert.end, true)}>Comparar redução de ruído estacionário</button>
      <PauseForm alertId={alert.id} propose={proposePause} />
    </>}
    <details className="sequence-review-receipt">
      <summary>Origem da evidência</summary>
      {alert.annotation.origins.length ? <ul>{alert.annotation.origins.map(origin => <li key={origin.itemId}>
        <p>Faixa {origin.trackId} · saída {origin.outputStart}–{origin.outputEnd} {origin.outputUnit === 'sample' ? 'amostras' : 'quadros'}.</p>
        <p>Stream {origin.streamIndex} · item de origem PTS {origin.itemStartPts}–{origin.itemEndPts}
          {' '}({origin.timeBase.numerator}/{origin.timeBase.denominator} s por tick).</p>
        <p>Item <code>{origin.itemId}</code></p>
        {origin.transcript && <p>Transcrição <code>{origin.transcript.revisionId}</code>
          {origin.transcript.startWordIndex != null && ` · palavras do trecho ${origin.transcript.startWordIndex}–${origin.transcript.endWordIndex}`}</p>}
        {origin.wordSelection && <p>Seleção da montagem · palavras {origin.wordSelection.startWordIndex}–{origin.wordSelection.endWordIndex}
          {' '}na transcrição <code>{origin.wordSelection.transcriptRevisionId}</code></p>}
      </li>)}</ul> : <p>Intervalo sem item de origem nesta faixa da composição.</p>}
    </details>
    <form className="sequence-alert-decision" aria-label="Revisar alerta" onSubmit={event => void save(event)}>
      <label><span id={`${title}-decision`}>Decisão</span>
        <select aria-labelledby={`${title}-decision`} value={decision} onChange={event => setDecision(event.target.value as Decision)}>
          {Object.entries(actions).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label>Nota de revisão <textarea rows={2} maxLength={1000} value={note} onChange={event => setNote(event.target.value)} /></label>
      <button type="submit" className="primary" disabled={saving}>{saving ? 'Registrando…' : 'Registrar decisão'}</button>
    </form>
    {notice && <p role="status">{notice}</p>}
    {saveFailure && <div><p role="alert">{saveFailure}</p>
      <button type="button" className="secondary" onClick={refresh}>Recarregar alerta</button></div>}
    <details open><summary>Histórico de decisões</summary>
      {view.decisions.length ? <ol>{view.decisions.map(entry => <li key={entry.version}>
        <strong>{decisions[entry.decision]}</strong> · <time dateTime={entry.createdAt}>{new Date(entry.createdAt).toLocaleString('pt-BR')}</time>
        {entry.note && <p>{entry.note}</p>}
      </li>)}</ol> : <p>Nenhuma decisão registrada.</p>}
    </details>
  </section>
}

function PauseForm({ alertId, propose }: { alertId: string; propose: (id: string, margin: number) => Promise<void> }) {
  const [margin, setMargin] = useState('5')
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    setPending(true)
    setFailure('')
    try { await propose(alertId, Number(margin)) }
    catch (reason) { setFailure((reason as Error).message) }
    finally { setPending(false) }
  }

  return <form aria-label="Sugerir corte de pausa" className="sequence-alert-decision" onSubmit={event => void submit(event)}>
    <label>Margem por borda (quadros)<input type="number" min="2" max="30" step="1" value={margin} required
      onChange={event => setMargin(event.target.value)} /></label>
    <p>Aumente a margem para conservar mais tempo de pausa. Pela escuta, decida se a pausa deve ser mantida.</p>
    <button type="submit" className="secondary" disabled={pending}>{pending ? 'Enviando…' : 'Comparar corte de pausa (A/B)'}</button>
    {failure && <p role="alert">{failure}</p>}
  </form>
}
