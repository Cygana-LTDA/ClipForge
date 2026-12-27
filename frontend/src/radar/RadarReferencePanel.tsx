import { useEffect, useRef, useState } from 'react'
import type { DownloadFormat } from '../projects/downloadBatchApi'
import { cancelDownloadJob, downloadAuthorizationTypes, maxBatchLinks, videoQualities } from '../projects/downloadBatchApi'
import { radarDownload, radarRequest } from './radarApi'
import './RadarReferencePanel.css'

type Source = { id: string; platform: string; url: string; query: string }
type Selection = {
  evidenceId: string; format: DownloadFormat; quality?: string; authorizationType: string
  authorizationConfirmed: boolean; authorizationNotes?: string
}
type ReferenceItem = {
  index: number; source: Source; format: DownloadFormat; fileName?: string
  job?: { id: string; status: string; progress: number; errorMessage?: string }
}
type ReferenceBatch = { id: string; createdAt: string; items: ReferenceItem[] }
type References = { sources: Source[]; batches: ReferenceBatch[] }

const statusLabels: Record<string, string> = {
  queued: 'Na fila', running: 'Baixando', completed: 'Concluído', cancelled: 'Cancelado', failed: 'Falhou',
}

const isActive = (item: ReferenceItem) => item.job?.status === 'queued' || item.job?.status === 'running'

export default function RadarReferencePanel({ runId }: { runId: string }) {
  const path = '/runs/' + runId + '/references'
  const [workspace, setWorkspace] = useState<References>()
  const [selection, setSelection] = useState<Record<string, Selection>>({})
  const [pollKey, setPollKey] = useState(0)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState('')
  const [readFailure, setReadFailure] = useState('')
  const requestId = useRef<string | null>(null)
  const items = Object.values(selection)

  useEffect(() => {
    const controller = new AbortController()
    let timer: number
    async function load() {
      try {
        const result = await radarRequest<References>(path, { signal: controller.signal })
        if (controller.signal.aborted) return
        setWorkspace(result)
        setReadFailure('')
        if (result.batches.some(batch => batch.items.some(item => !item.job || isActive(item)))) {
          timer = window.setTimeout(load, 1200)
        }
      } catch (error) {
        if (!controller.signal.aborted) setReadFailure((error as Error).message)
      }
    }
    void load()
    return () => { controller.abort(); window.clearTimeout(timer) }
  }, [path, pollKey])

  function toggle(source: Source, include: boolean) {
    requestId.current = null
    setSelection(previous => {
      const next = { ...previous }
      if (include) next[source.id] = {
        evidenceId: source.id, format: 'video', quality: 'best', authorizationType: '', authorizationConfirmed: false,
      }
      else delete next[source.id]
      return next
    })
  }

  function change(id: string, change: Partial<Selection>) {
    requestId.current = null
    setSelection(previous => ({ ...previous, [id]: { ...previous[id], ...change } }))
  }

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setFailure('')
    try { await action(); setPollKey(current => current + 1) }
    catch (error) { setFailure((error as Error).message) }
    finally { setBusy(false) }
  }

  function start() {
    requestId.current ??= crypto.randomUUID()
    void run(async () => {
      await radarRequest<ReferenceBatch>(path, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: requestId.current, items }),
      })
      requestId.current = null
      setSelection({})
    })
  }

  return <section className="radar-reference-panel" aria-label="Referências em vídeo">
    {readFailure && <>
      <p className="radar-error" role="alert">{readFailure}</p>
      <button type="button" onClick={() => setPollKey(current => current + 1)}>Atualizar referências</button>
    </>}
    {!workspace && !readFailure && <p role="status">Consultando referências…</p>}
    {workspace && <>
      {workspace.sources.length === 0 && <p className="radar-muted">Esta pesquisa não registrou links diretos de vídeos que possam ser baixados.</p>}
      {workspace.sources.length > 0 && <>
        <p>Selecione os vídeos e confirme o direito de baixá-los. Os arquivos e o briefing ficam na pasta desta pesquisa.</p>
        <ul className="radar-reference-list">
          {workspace.sources.map(source => {
            const item = selection[source.id]
            return <li key={source.id}>
              <label className="radar-reference-check">
                <input type="checkbox" checked={!!item} disabled={busy || (!item && items.length >= maxBatchLinks)}
                  onChange={event => toggle(source, event.target.checked)} />
                Selecionar {source.query}
              </label>
              <a href={source.url} target="_blank" rel="noreferrer">{source.url}</a>
              {item && <fieldset disabled={busy} aria-label={'Formato e autorização para ' + source.query}>
                <div className="radar-reference-fields">
                  <label>Formato
                    <select value={item.format} onChange={event => change(source.id, { format: event.target.value as DownloadFormat })}>
                      <option value="video">Vídeo (MP4)</option>
                      <option value="audio">Só áudio (MP3)</option>
                    </select>
                  </label>
                  {item.format === 'video' && <label>Qualidade
                    <select value={item.quality} onChange={event => change(source.id, { quality: event.target.value })}>
                      {videoQualities.map(value => <option key={value} value={value}>{value === 'best' ? 'Melhor disponível' : 'Até ' + value}</option>)}
                    </select>
                  </label>}
                  <label>Tipo de autorização
                    <select value={item.authorizationType} onChange={event => change(source.id, { authorizationType: event.target.value, authorizationConfirmed: false })}>
                      <option value="">Selecione</option>
                      {downloadAuthorizationTypes.map(type => <option key={type}>{type}</option>)}
                    </select>
                  </label>
                </div>
                {item.authorizationType && <label>Referência da autorização (opcional)
                  <input maxLength={1000} value={item.authorizationNotes ?? ''} onChange={event => change(source.id, { authorizationNotes: event.target.value })} />
                </label>}
                <label className="radar-reference-check">
                  <input type="checkbox" checked={item.authorizationConfirmed} disabled={!item.authorizationType}
                    onChange={event => change(source.id, { authorizationConfirmed: event.target.checked })} />
                  Autorização confirmada
                </label>
              </fieldset>}
            </li>
          })}
        </ul>
        <button type="button" className="radar-primary" disabled={busy || !items.length || items.some(item => !item.authorizationConfirmed)}
          onClick={start}>Baixar referências selecionadas</button>
      </>}
      {workspace.batches.map(batch => <section key={batch.id} className="radar-reference-batch">
        <h4>Referências de {new Date(batch.createdAt).toLocaleString('pt-BR')}</h4>
        <div className="radar-downloads">
          <a href={radarDownload(path + '/' + batch.id + '/briefing')}>Baixar briefing</a>
          <a href={radarDownload(path + '/' + batch.id + '/manifest')}>Baixar manifesto</a>
        </div>
        <ul className="radar-reference-list">
          {batch.items.map(item => {
            const itemPath = path + '/' + batch.id + '/items/' + item.index
            return <li key={item.index}>
              <strong>{item.source.query} · {item.format === 'audio' ? 'MP3' : 'MP4'}</strong>
              <span role="status">{item.job ? statusLabels[item.job.status] ?? item.job.status : 'Preparando job'}</span>
              {isActive(item) && <progress max={100} value={item.job?.progress} aria-label={'Progresso: ' + item.source.query} />}
              {item.job?.errorMessage && <p className="radar-error">{item.job.errorMessage}</p>}
              <div className="radar-downloads">
                {item.fileName && <a href={radarDownload(itemPath + '/media')}>Salvar {item.fileName}</a>}
                {isActive(item) && item.job && <button type="button" disabled={busy} onClick={() => {
                  const id = item.job!.id
                  void run(() => cancelDownloadJob(id))
                }}>Cancelar</button>}
                {item.job && ['cancelled', 'failed'].includes(item.job.status) && <button type="button" disabled={busy}
                  onClick={() => void run(() => radarRequest(itemPath + '/retry', { method: 'POST' }))}>Tentar novamente</button>}
              </div>
            </li>
          })}
        </ul>
      </section>)}
    </>}
    {failure && <p role="alert" className="radar-error">{failure}</p>}
  </section>
}
