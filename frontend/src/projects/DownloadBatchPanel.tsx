import { useEffect, useRef, useState } from 'react'
import type { BatchLink, BatchSummary, DownloadBatch, DownloadFormat } from './downloadBatchApi'
import { audioDownloadHref, beginBatch, cancelDownloadJob, downloadAuthorizationTypes, listBatches, listDependencies, maxBatchLinks, readBatch, retryLink, videoQualities } from './downloadBatchApi'
import { projectPath } from '../shared/navigation'
import { formatTime } from '../shared/projectMedia'
import { intervalProblem, readClock } from '../shared/sourceTime'
import { ffmpegNotice, youtubeNotice } from './youtubeHealth'
import type { YoutubeNotice } from './youtubeHealth'
import './DownloadBatchPanel.css'

type DraftLink = BatchLink & { key: string; from: string; to: string }
const draftProblem = (item: DraftLink) => item.format === 'video' ? intervalProblem(item.from, item.to) : ''

const batchStatuses: Record<string, string> = {
  pending: 'Consultando o link',
  queued: 'Na fila',
  running: 'Baixando',
  completed: 'Concluído',
  cancelled: 'Cancelado',
  failed: 'Falhou',
  rejected: 'Recusado',
  existing: 'Projeto já importado',
  unavailable: 'Download indisponível',
}
const activeStatuses = ['pending', 'queued', 'running']
const isActive = (status: string) => activeStatuses.includes(status)
const isReadyVideo = (item: DownloadBatch['items'][number]) =>
  item.format === 'video' && !!item.projectId && ['completed', 'existing'].includes(item.status)

/** If YouTube is downloading, and if the FFmpeg is the tested one. Read when the window opens and after each batch: a real download shows it before the daily check. */
function YoutubeStatus({ open, batchesEnded, onImportFile }: { open: boolean; batchesEnded: number; onImportFile: () => void }) {
  const [notice, setNotice] = useState<YoutubeNotice | null>(null)
  const [ffmpeg, setFfmpeg] = useState<string | null>(null)
  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    void listDependencies(controller.signal).then(found => { setNotice(youtubeNotice(found)); setFfmpeg(ffmpegNotice(found)) }).catch(() => {
      if (!controller.signal.aborted) setNotice({ tone: 'neutral', text: 'Não foi possível saber como está o YouTube.' })
    })
    return () => controller.abort()
  }, [open, batchesEnded])
  return <>
    <YoutubeLine notice={notice} onImportFile={onImportFile} />
    {ffmpeg && <p role="status" className="youtube-status" data-tone="neutral">{ffmpeg}</p>}
  </>
}

function YoutubeLine({ notice, onImportFile }: { notice: YoutubeNotice | null; onImportFile: () => void }) {
  if (!notice) return null
  const at = notice.at && new Date(notice.at).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
  if (notice.tone !== 'warning') return <p role="status" className="youtube-status" data-tone={notice.tone}>{notice.text}{at && (notice.tone === 'quiet' ? ` · visto em ${at}` : ` Visto em ${at}.`)}</p>
  return <div role="status" className="youtube-status" data-tone="warning">
    <p>{notice.text}</p>
    {notice.more && <p>{notice.more}</p>}
    <div><button type="button" className="secondary" onClick={onImportFile}>Importar um arquivo</button>{at && <span>Visto em {at}</span>}</div>
  </div>
}

export default function DownloadBatchPanel({ open, onVideoAvailable, onImportFile }: {
  open: boolean; onVideoAvailable: () => void | Promise<void>; onImportFile: () => void
}) {
  const [pasted, setPasted] = useState('')
  const [draft, setDraft] = useState<DraftLink[]>([])
  const [error, setError] = useState('')
  const [statusError, setStatusError] = useState('')
  const [saving, setSaving] = useState(false)
  const [history, setHistory] = useState<BatchSummary[]>([])
  const [historyError, setHistoryError] = useState('')
  const [selectedId, setSelectedId] = useState('')
  const [batch, setBatch] = useState<DownloadBatch | null>(null)
  const [changing, setChanging] = useState<number | null>(null)
  const [batchesEnded, setBatchesEnded] = useState(0)
  const submitted = useRef<{ id: string; items: BatchLink[] } | null>(null)
  const running = useRef(false)
  const reportedVideos = useRef(new Set<string>())
  const refreshProjects = useRef(onVideoAvailable)

  useEffect(() => { refreshProjects.current = onVideoAvailable }, [onVideoAvailable])

  useEffect(() => {
    const controller = new AbortController()
    void listBatches(controller.signal).then(saved => {
      setHistory(previous => [...previous, ...saved.filter(item => !previous.some(batch => batch.id === item.id))])
      setSelectedId(current => current || saved[0]?.id || '')
    }).catch((reason: Error) => {
      if (!controller.signal.aborted) setHistoryError(reason.message)
    })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!selectedId) return
    const controller = new AbortController()
    let timer = 0

    async function poll() {
      try {
        const current = await readBatch(selectedId, controller.signal)
        if (controller.signal.aborted) return
        setBatch(current)
        setStatusError('')
        const newProjects = current.items.filter(isReadyVideo)
          .map(item => item.projectId!).filter(id => !reportedVideos.current.has(id))
        if (newProjects.length) {
          newProjects.forEach(id => reportedVideos.current.add(id))
          void refreshProjects.current()
        }
        if (current.items.some(item => isActive(item.status))) {
          running.current = true
          timer = window.setTimeout(poll, 1200)
        } else if (running.current) {
          running.current = false
          setBatchesEnded(count => count + 1)
        }
      } catch (reason) {
        if (controller.signal.aborted) return
        setStatusError((reason as Error).message)
        timer = window.setTimeout(poll, 2500)
      }
    }

    void poll()
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [selectedId, changing])

  const visibleBatch = batch?.id === selectedId ? batch : null
  const authorized = draft.filter(item => item.authorizationConfirmed && item.authorizationType).length

  function addLinks() {
    const urls = pasted.split(/\r?\n/).map(url => url.trim()).filter(Boolean)
    if (!urls.length) return
    if (draft.length + urls.length > maxBatchLinks) {
      setError('Adicione até ' + maxBatchLinks + ' links por lote.')
      return
    }
    setDraft(previous => [...previous, ...urls.map(url => ({
      key: crypto.randomUUID(), url, format: 'video' as const, quality: 'best',
      authorizationConfirmed: false, authorizationType: '', from: '', to: '',
    }))])
    setPasted('')
    setError('')
  }

  function changeLink(key: string, change: Partial<DraftLink>) {
    submitted.current = null
    setDraft(previous => previous.map(item => item.key === key ? { ...item, ...change } : item))
  }

  async function startBatch() {
    setSaving(true)
    setError('')
    try {
      const items = draft.map(({ url, format, quality, authorizationConfirmed, authorizationType, authorizationNotes, from, to }) => ({
        url, format, quality: format === 'video' ? quality : undefined, authorizationConfirmed, authorizationType,
        authorizationNotes,
        startSeconds: format === 'video' ? readClock(from) ?? undefined : undefined,
        endSeconds: format === 'video' ? readClock(to) ?? undefined : undefined,
      }))
      submitted.current ??= { id: crypto.randomUUID(), items }
      const next = await beginBatch(submitted.current.id, submitted.current.items)
      submitted.current = null
      running.current = true
      setDraft([])
      setHistory(previous => [{ id: next.id, createdAt: next.createdAt, itemCount: next.items.length }, ...previous.filter(item => item.id !== next.id)])
      setSelectedId(next.id)
      setBatch(next)
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setSaving(false)
    }
  }

  async function updateLink(action: 'retry' | 'cancel', item: DownloadBatch['items'][number]) {
    if (!visibleBatch) return
    setChanging(item.index)
    setStatusError('')
    try {
      if (action === 'retry') {
        await retryLink(visibleBatch.id, item.index)
        running.current = true
      } else if (item.job) await cancelDownloadJob(item.job.id)
      setBatch(await readBatch(visibleBatch.id))
    } catch (reason) {
      setStatusError((reason as Error).message)
    } finally {
      setChanging(null)
    }
  }

  return <section aria-label="Importação por links" className="download-batch">
    <YoutubeStatus open={open} batchesEnded={batchesEnded} onImportFile={onImportFile} />
    <div className="download-batch-paste">
      <label>Links de vídeo (um por linha)
        <textarea rows={4} value={pasted} disabled={saving} onChange={event => setPasted(event.target.value)}
          placeholder={'https://www.instagram.com/reel/…\nhttps://www.youtube.com/watch?v=…'} />
      </label>
      <button type="button" className="secondary" disabled={!pasted.trim() || saving} onClick={addLinks}>Adicionar links</button>
    </div>

    {draft.length > 0 && <div className="download-batch-draft">
      {draft.map((item, index) => <fieldset key={item.key} disabled={saving}>
        <legend>Link {index + 1}</legend>
        <div className="download-batch-row">
          <label>URL
            <input value={item.url} maxLength={2048} onChange={event => changeLink(item.key, { url: event.target.value, authorizationConfirmed: false })} />
          </label>
          <button type="button" className="mini-button" aria-label={'Remover link ' + (index + 1)} onClick={() => {
            submitted.current = null
            setDraft(previous => previous.filter(row => row.key !== item.key))
          }}>Remover</button>
        </div>
        <div className="download-batch-formats">
          <label>Formato
            <select value={item.format} onChange={event => changeLink(item.key, { format: event.target.value as DownloadFormat })}>
              <option value="video">Vídeo (MP4)</option>
              <option value="audio">Só áudio (MP3)</option>
            </select>
          </label>
          {item.format === 'video' && <label>Qualidade
            <select value={item.quality} onChange={event => changeLink(item.key, { quality: event.target.value })}>
              {videoQualities.map(quality => <option key={quality} value={quality}>{quality === 'best' ? 'Melhor disponível' : 'Até ' + quality}</option>)}
            </select>
          </label>}
          {item.format === 'video' && <>
            <label>Só um trecho, do<input value={item.from} placeholder="1:02:03" onChange={event => changeLink(item.key, { from: event.target.value })} /></label>
            <label>até<input value={item.to} placeholder="1:12:00" onChange={event => changeLink(item.key, { to: event.target.value })} /></label>
          </>}
          <label>Tipo de autorização
            <select value={item.authorizationType} onChange={event => changeLink(item.key, { authorizationType: event.target.value, authorizationConfirmed: false })}>
              <option value="">Selecione</option>
              {downloadAuthorizationTypes.map(type => <option key={type}>{type}</option>)}
            </select>
          </label>
        </div>
        {draftProblem(item) && <p role="alert" className="download-batch-error">{draftProblem(item)}</p>}
        {item.authorizationType && <label>Referência da autorização (opcional)
          <input value={item.authorizationNotes ?? ''} maxLength={1000}
            onChange={event => changeLink(item.key, { authorizationNotes: event.target.value })} />
        </label>}
        <label className="download-batch-authorization">
          <input type="checkbox" checked={item.authorizationConfirmed} disabled={!item.authorizationType}
            onChange={event => changeLink(item.key, { authorizationConfirmed: event.target.checked })} />
          Autorização confirmada
        </label>
      </fieldset>)}
      {authorized < draft.length && <p>Links sem autorização serão recusados. Os demais seguem para a fila.</p>}
      <button type="button" className="primary" disabled={authorized === 0 || saving || draft.some(item => draftProblem(item))} onClick={() => void startBatch()}>
        {saving ? 'Enviando…' : 'Iniciar lote'}
      </button>
    </div>}
    {error && <p role="alert" className="download-batch-error">{error}</p>}

    {historyError && <p role="alert" className="download-batch-error">{historyError}</p>}
    {history.length > 0 && <section className="download-batch-history" aria-label="Histórico de importação">
      <label>Lotes recentes
        <select value={selectedId} disabled={changing !== null} onChange={event => { setStatusError(''); setSelectedId(event.target.value) }}>
          {history.map(item => <option key={item.id} value={item.id}>
            {new Date(item.createdAt).toLocaleString('pt-BR')} · {item.itemCount} {item.itemCount === 1 ? 'link' : 'links'}
          </option>)}
        </select>
      </label>
      {statusError && <p role="alert" className="download-batch-error">{statusError}</p>}
      {!visibleBatch && !statusError && <p role="status">Consultando lote…</p>}
      {visibleBatch && <ul className="download-batch-results">
        {visibleBatch.items.map(item => <li key={item.index}>
          <div>
            <strong>Link {item.index + 1}{item.format ? ' · ' + (item.format === 'audio' ? 'MP3' : 'MP4') : ''}{item.startSeconds != null && item.endSeconds != null
              ? ' · ' + formatTime(item.startSeconds) + ' a ' + formatTime(item.endSeconds) : ''}</strong>
            <span className="download-batch-url">{item.url}</span>
          </div>
          <span role="status">{item.job?.stage === 'postprocessing' && item.status === 'running' ? 'Preparando arquivo' : batchStatuses[item.status] ?? item.status}</span>
          {item.job && isActive(item.status) && <progress aria-label={'Download do link ' + (item.index + 1)} max={100} value={item.job.progress} />}
          {item.error && <p className="download-batch-error">{item.error}</p>}
          <div className="download-batch-actions">
            {isReadyVideo(item) && <a className="secondary" href={projectPath(item.projectId!)}>Abrir na edição</a>}
            {item.format === 'audio' && item.status === 'completed' && item.job && <a className="secondary" href={audioDownloadHref(item.job.id)}>Salvar MP3</a>}
            {item.job && isActive(item.status) && <button type="button" className="mini-button" disabled={changing !== null} onClick={() => void updateLink('cancel', item)}>Cancelar</button>}
            {item.canRetry && <button type="button" className="mini-button" disabled={changing !== null} onClick={() => void updateLink('retry', item)}>Tentar novamente</button>}
            {['failed', 'unavailable'].includes(item.status) && <button type="button" className="mini-button" onClick={onImportFile}>Importar um arquivo</button>}
          </div>
        </li>)}
      </ul>}
    </section>}
  </section>
}
