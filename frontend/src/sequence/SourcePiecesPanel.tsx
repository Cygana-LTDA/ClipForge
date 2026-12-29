import { useCallback, useEffect, useState } from 'react'
import Problem from './base/Problem'
import { formatTime, request } from '../shared/projectMedia'
import JobWaitReason from '../shared/JobWaitReason'
import { formatBytes, intervalProblem, readClock } from '../shared/sourceTime'
import { plainReason } from '../shared/plainReason'

type Range = { startSeconds: number; endSeconds: number }
type Release = {
  ready: boolean; notReadyBecause: string | null; deletesOriginal: boolean; keepsOriginalBecause: string | null; sourceBytes: number; freesBytes: number
}
type Retention = { id: string; jobId: string; jobStatus: string; progress: number; error: string | null; bytes: number | null; ranges: Range[] | null }
type State = {
  kind: 'original' | 'external' | 'pieces'; fileName: string; bytes: number
  uses: (Range & { reason: string })[]; retention: Retention | null; release: Release | null
}

const kinds: Record<State['kind'], string> = {
  original: 'cópia do ClipForge', external: 'arquivo seu, lido onde está', pieces: 'só os trechos guardados',
}
const span = (range: Range) => formatTime(range.startSeconds) + ' a ' + formatTime(range.endSeconds)
const post = (body: object): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

/** Keeps the used stretches of a long video and, after a confirmation, lets the original go (docs/index.html#fonte-trechos). */
export default function SourcePiecesPanel({ projectId, codec }: { projectId: string; codec: string }) {
  const path = `/projects/${projectId}/source-pieces`
  const [state, setState] = useState<State | null>(null)
  const [margin, setMargin] = useState('3')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await request<State>(path, { signal })
      if (!signal?.aborted) setState(next)
    } catch (reason) { if (!signal?.aborted) setError((reason as Error).message) }
  }, [path])

  const working = state?.retention != null && ['queued', 'running'].includes(state.retention.jobStatus)
  useEffect(() => {
    const controller = new AbortController()
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    const timer = working ? window.setInterval(() => void load(controller.signal), 1500) : 0
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [working, load])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try { await action() }
    catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  const problem = intervalProblem(start, end)
  const keep = () => run(async () => {
    const extra = start.trim() ? [{ startSeconds: readClock(start), endSeconds: readClock(end) }] : []
    setState(await request<State>(path, post({ requestId: crypto.randomUUID(), marginSeconds: Number(margin), extraRanges: extra })))
    setConfirmed(false)
  })
  const cancel = (jobId: string) => run(async () => {
    await request('/jobs/' + jobId + '/cancel', { method: 'POST' })
    await load()
  })
  const release = (id: string, offer: Release) => run(async () => {
    const result = await request<{ freedBytes: number; originalDeleted: boolean; warning: string | null }>(path + '/' + id + '/release',
      post({ confirm: true, deleteOriginal: offer.deletesOriginal, sourceBytes: offer.sourceBytes }))
    setNotice(result.originalDeleted ? `Original apagado: ${formatBytes(result.freedBytes)} livres.` : 'O projeto passou a usar só os trechos. ' + (result.warning ?? ''))
    setConfirmed(false)
    await load()
  })

  const offer = state?.release
  const kept = state?.retention
  return <div className="source-pieces">
    {!state && !error && <p role="status">Consultando o vídeo original…</p>}
    {state && <>
      <p><strong>{state.fileName}</strong> · {formatBytes(state.bytes)} · {kinds[state.kind]}</p>
      {state.kind === 'pieces' ? <p>O original foi liberado. Cortes e exportações usam os trechos: {kept?.ranges?.map(span).join('; ')}.</p> : <>
        {state.uses.length > 0 ? <details>
          <summary>{state.uses.length} {state.uses.length === 1 ? 'uso' : 'usos'} do vídeo nos cortes e na montagem</summary>
          <ul>{state.uses.map((use, index) => <li key={index}>{span(use)} · {plainReason(use.reason)}</li>)}</ul>
        </details> : <p>Nenhum corte usa este vídeo ainda. Para guardar um trecho assim mesmo, informe-o abaixo.</p>}
        <fieldset disabled={busy || working}>
          <legend>Guardar os trechos usados</legend>
          <label>Sobra antes e depois (s)<input type="number" min={2} max={60} step={0.5} value={margin} onChange={event => setMargin(event.target.value)} /></label>
          <label>Outro trecho, do<input value={start} placeholder="1:02:03" inputMode="numeric" onChange={event => setStart(event.target.value)} /></label>
          <label>até<input value={end} placeholder="1:03:10" inputMode="numeric" onChange={event => setEnd(event.target.value)} /></label>
          <button type="button" className="secondary" disabled={!!problem || (!state.uses.length && !start.trim())} onClick={() => void keep()}>
            {kept?.ranges ? 'Guardar de novo' : 'Guardar trechos'}
          </button>
          {problem && <p role="alert">{problem}</p>}
        </fieldset>
        <p>Guardar não apaga nada: cria um arquivo menor, com a mesma imagem e o mesmo som.</p>
      </>}
      {kept && working && <div>
        <progress aria-label="Progresso dos trechos" max={100} value={kept.progress} />
        <JobWaitReason jobId={kept.jobId} status={kept.jobStatus} />
        <button type="button" className="danger-button" disabled={busy} onClick={() => void cancel(kept.jobId)}>Cancelar</button>
      </div>}
      {kept?.error && <Problem>{kept.error}</Problem>}
      {kept && offer && <div className="source-release">
        <p>Trechos guardados: {kept.ranges?.map(span).join('; ')} · {formatBytes(kept.bytes ?? 0)}</p>
        {offer.notReadyBecause ? <p role="status">{offer.notReadyBecause}</p> : <>
          <p>{offer.keepsOriginalBecause ?? `Liberar apaga o original e devolve ${formatBytes(offer.freesBytes)}. Isso não tem volta: fora dos trechos, o vídeo deixa de existir neste projeto.`}</p>
          <ul>
            <li>Versões que nunca foram exportadas podem não funcionar mais: só continuam as que usam apenas esses trechos.</li>
            <li>Transcrever este vídeo de novo pode não ser mais possível. A transcrição que já existe continua valendo.</li>
          </ul>
          <label className="source-release-confirm"><input type="checkbox" checked={confirmed} disabled={busy} onChange={event => setConfirmed(event.target.checked)} />
            {offer.deletesOriginal ? `Entendi: apagar «${state.fileName}» (${formatBytes(offer.sourceBytes)})` : 'Entendi: o projeto passa a usar só os trechos'}</label>
          <button type="button" className={offer.deletesOriginal ? 'danger-button' : 'secondary'} disabled={!confirmed || busy} onClick={() => void release(kept.id, offer)}>
            {offer.deletesOriginal ? 'Apagar o original' : 'Usar só os trechos'}
          </button>
        </>}
      </div>}
    </>}
    <details className="technical"><summary>Detalhes técnicos</summary><p>Formato do vídeo: {codec}</p></details>
    {notice && <p role="status">{notice}</p>}
    {error && <Problem>{error}</Problem>}
  </div>
}
