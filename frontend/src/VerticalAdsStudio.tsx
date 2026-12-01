import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import ProductionNavigation from './ProductionNavigation'
import VerticalAdListening from './VerticalAdListening'
import VerticalAdMusicPanel from './VerticalAdMusicPanel'
import VerticalAdPreview from './VerticalAdPreview'
import VerticalAdTakes from './VerticalAdTakes'
import VerticalAdVoices from './VerticalAdVoices'
import {
  isPendingItem, listVerticalAds, readVerticalAd, seconds, verticalAdError, verticalAdPath, verticalAdsPath,
} from './verticalAdsApi'
import type { VerticalAdDetail, VerticalAdSummary } from './verticalAdsApi'
import './ProductionStudio.css'
import './ProductionMediaPanels.css'
import './VerticalAdsStudio.css'

const tabs = [
  { id: 'escuta', label: 'Escuta assistida' },
  { id: 'vozes', label: 'Vozes' },
  { id: 'trechos', label: 'Trechos e fontes' },
  { id: 'trilha', label: 'Trilha' },
  { id: 'previa', label: 'Prévia' },
] as const
type TabId = typeof tabs[number]['id']

function currentTab(): TabId {
  const value = new URLSearchParams(window.location.search).get('aba')
  return tabs.find(tab => tab.id === value)?.id ?? 'escuta'
}

/** `neutral` is for optional resources whose absence is not a problem (stems, speaker map, preview). */
function Flag({ on, yes, no, neutral = false }: { on: boolean; yes: string; no: string; neutral?: boolean }) {
  return <span className="va-flag" data-on={on ? 'true' : neutral ? 'neutral' : 'false'}>{on ? yes : no}</span>
}

function WorkspaceList() {
  const [ads, setAds] = useState<VerticalAdSummary[]>()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    listVerticalAds(controller.signal).then(value => {
      if (!controller.signal.aborted) { setAds(value); setError('') }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(verticalAdError(failure))
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [reload])

  return <>
    <div className="production-intro">
      <div><h1>Anúncios verticais</h1>
        <p>Workspaces da Skill de anúncio vertical. O app lê o <code>edit.json</code> de cada um, conduz a escuta e aplica trilhas licenciadas sem publicar nada.</p></div>
      <div className="production-connection">
        <span>{loading ? 'Consultando API local…' : error ? 'Falha na consulta' : 'API local conectada'}</span>
        <button type="button" className="production-button" disabled={loading} onClick={() => { setLoading(true); setReload(value => value + 1) }}>Atualizar lista</button>
      </div>
    </div>
    {loading && <p className="production-feedback" role="status">Consultando workspaces…</p>}
    {error && <p className="production-feedback is-error" role="alert">{error}</p>}
    {ads && (ads.length === 0
      ? <div className="production-empty"><p>Nenhum workspace encontrado. Cada anúncio fica em uma pasta com <code>edit.json</code> dentro da raiz configurada em <code>VerticalAds:WorkspaceRoot</code> (padrão <code>artifacts/vertical-ad</code>). Pastas que começam com <code>_</code> são ignoradas.</p></div>
      : <section className="production-panel" aria-labelledby="va-list-title">
        <h2 id="va-list-title">Workspaces ({ads.length})</h2>
        <div className="va-table-scroll">
          <table className="va-table">
            <thead><tr><th scope="col">Anúncio</th><th scope="col">Marca</th><th scope="col">Edit</th><th scope="col">Saída</th>
              <th scope="col">Escuta</th><th scope="col">Recursos</th></tr></thead>
            <tbody>{ads.map(ad => <tr key={ad.slug}>
              <th scope="row"><a className="va-link" href={verticalAdPath(ad.slug)}>{ad.title ?? ad.slug}</a><span className="va-muted va-block">{ad.slug}</span>
                {ad.error && <span className="va-error-text va-block" role="note"><span className="va-flag" data-on="false">edit.json inválido</span> {ad.error}</span>}</th>
              <td>{ad.brand ?? '—'}</td>
              <td>{ad.version == null ? '—' : `v${ad.version}`}</td>
              <td>{ad.error ? '—' : <><Flag on={ad.outputExists} yes="MP4 gerado" no="MP4 ausente" />
                {ad.outputPath && <span className="va-muted va-block va-path">{ad.outputPath}</span>}</>}</td>
              <td>{ad.listening?.error ? <span className="va-flag" data-on="false" title={ad.listening.error}>Fila ilegível</span>
                : !ad.listening || ad.listening.total === 0 ? <span className="va-muted">Sem itens na fila</span>
                : ad.listening.pending > 0 ? <span className="va-flag" data-on="warn">{ad.listening.pending} de {ad.listening.total} a decidir</span>
                : <span className="va-flag" data-on="true">{ad.listening.total} decididos</span>}</td>
              <td><ul className="va-flags">
                <li><Flag on={ad.hasStems} yes="Stems" no="Sem stems" neutral /></li>
                <li><Flag on={ad.hasSpeakerMap} yes="Mapa de vozes" no="Sem mapa de vozes" neutral /></li>
                <li><Flag on={ad.hasPreview} yes="Prévia" no="Sem prévia" neutral /></li>
              </ul></td>
            </tr>)}</tbody>
          </table>
        </div>
      </section>)}
  </>
}

function WorkspaceSummary({ ad }: { ad: VerticalAdDetail }) {
  const colors = Object.entries(ad.colors ?? {})
  return <section className="production-panel va-summary" aria-label="Resumo do workspace">
    <dl className="va-facts">
      <div><dt>Marca</dt><dd>{ad.brand}</dd></div>
      <div><dt>Edit</dt><dd>v{ad.version} · {ad.version >= 2 ? 'fonte por trecho' : 'fonte única'} · {ad.fps} fps
        {ad.timeline && <> · {seconds(ad.timeline.total)}</>}</dd></div>
      {ad.workPath && <div><dt>Pasta de trabalho</dt><dd><code>{ad.workPath}</code></dd></div>}
      <div className="is-wide"><dt>Saída</dt><dd><Flag on={ad.output.exists} yes="MP4 gerado" no="MP4 ausente" />{' '}
        {ad.output.path ? <code>{ad.output.path}</code> : <span className="va-muted">sem caminho no edit</span>}</dd></div>
      <div><dt>Stems</dt><dd>{ad.stemsError ? <span className="va-error-text">{ad.stemsError}</span>
        : ad.stems ? <>{ad.stems.frames ?? '—'} quadros · {seconds(ad.stems.total)}{ad.stems.videoExists === false && <> · <span className="va-error-text">vídeo sem áudio ausente</span></>}</>
        : 'Sem stems (o vídeo vem do MP4 entregue)'}</dd></div>
      <div><dt>Trilha no edit</dt><dd>{ad.music ? <>{ad.music.file}{ad.music.dropOn && <> · virada em <code>{ad.music.dropOn}</code></>}</> : 'Sem trilha (voz e efeitos)'}</dd></div>
      {colors.length > 0 && <div className="is-wide"><dt>Cores próprias deste vídeo</dt><dd><ul className="va-swatches">
        {colors.map(([key, value]) => <li key={key}><span className="va-swatch" style={{ background: value }} aria-hidden="true" />{key} <code>{value}</code></li>)}
      </ul></dd></div>}
    </dl>
  </section>
}

function WorkspaceDetail({ slug }: { slug: string }) {
  const [ad, setAd] = useState<VerticalAdDetail>()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [tab, setTab] = useState<TabId>(currentTab)
  const tabRefs = useRef<Partial<Record<TabId, HTMLButtonElement | null>>>({})

  useEffect(() => {
    const controller = new AbortController()
    readVerticalAd(slug, controller.signal).then(value => {
      if (!controller.signal.aborted) { setAd(value); setError('') }
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setError(verticalAdError(failure))
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [slug, reload])

  useEffect(() => {
    // Fixed area title while loading or on failure; the ad title only once the document was read.
    document.title = ad?.title ? `${ad.title} · Anúncios verticais · ClipForge` : 'Anúncios verticais · ClipForge'
  }, [ad?.title])

  useEffect(() => {
    const onPopState = () => setTab(currentTab())
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  // A quiet refresh keeps the current document on screen so the player and forms do not remount.
  const refresh = useCallback(() => { setLoading(true); setReload(value => value + 1) }, [])

  function select(next: TabId, focus = false) {
    setTab(next)
    const url = new URL(window.location.href)
    url.searchParams.set('aba', next)
    window.history.replaceState(null, '', url)
    if (focus) tabRefs.current[next]?.focus()
  }

  function onTabKey(event: KeyboardEvent<HTMLDivElement>) {
    const index = tabs.findIndex(entry => entry.id === tab)
    const moves: Record<string, number> = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: tabs.length - 1 }
    if (!(event.key in moves)) return
    event.preventDefault()
    select(tabs[(moves[event.key] + tabs.length) % tabs.length].id, true)
  }

  return <>
    <a className="production-back" href={verticalAdsPath}>← Todos os anúncios</a>
    <div className="production-intro va-intro">
      <div><h1>{ad?.title ?? (error && !loading ? 'Workspace indisponível' : slug)}</h1>{ad ? <p>{ad.slug} · {ad.brand}</p> : error && !loading && <p><code>{slug}</code></p>}</div>
      <div className="production-connection">
        <span>{loading ? 'Consultando API local…' : error ? (ad ? 'Falha ao atualizar' : 'Workspace não carregado') : 'Documento lido do workspace'}</span>
        <button type="button" className="production-button" disabled={loading} onClick={refresh}>Atualizar workspace</button>
      </div>
    </div>
    {loading && !ad && <p className="production-feedback" role="status">Lendo o edit.json do workspace…</p>}
    {error && <div className="production-feedback is-error" role="alert"><p>{error}</p>
      {!ad && <p><a href={verticalAdsPath}>Voltar para a lista de anúncios</a></p>}</div>}
    {ad && <>
      <WorkspaceSummary ad={ad} />
      <div className="va-tabs" role="tablist" aria-label="Seções do anúncio" onKeyDown={onTabKey}>
        {tabs.map(entry => <button key={entry.id} type="button" role="tab" id={`va-tab-${entry.id}`} aria-controls={`va-panel-${entry.id}`}
          aria-selected={tab === entry.id} tabIndex={tab === entry.id ? 0 : -1} ref={element => { tabRefs.current[entry.id] = element }}
          onClick={() => select(entry.id)}>{entry.label}
          {entry.id === 'escuta' && !!ad.listening?.items.some(isPendingItem) && <span className="va-tab-count"
            aria-label={`${ad.listening.items.filter(isPendingItem).length} a decidir`}>{ad.listening.items.filter(isPendingItem).length}</span>}
        </button>)}
      </div>
      <section className="production-panel va-tab-panel" role="tabpanel" id={`va-panel-${tab}`} aria-labelledby={`va-tab-${tab}`}>
        {tab === 'escuta' && <VerticalAdListening ad={ad} onDecided={refresh} />}
        {tab === 'vozes' && <VerticalAdVoices ad={ad} />}
        {tab === 'trechos' && <VerticalAdTakes ad={ad} />}
        {tab === 'trilha' && <VerticalAdMusicPanel ad={ad} />}
        {tab === 'previa' && <VerticalAdPreview ad={ad} />}
      </section>
    </>}
  </>
}

export default function VerticalAdsStudio({ slug }: { slug?: string }) {
  useEffect(() => {
    if (!slug) document.title = 'Anúncios verticais · ClipForge'
  }, [slug])

  return <div className="production-studio">
    <ProductionNavigation section="vertical-ads" />
    <main className="production-main va-main">
      {slug ? <WorkspaceDetail key={slug} slug={slug} /> : <WorkspaceList />}
    </main>
  </div>
}
