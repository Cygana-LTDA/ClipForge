import { useCallback, useEffect, useMemo, useState } from 'react'
import './AssetLibrary.css'
import { facetChoices, facetLabel, facets, facetValue, noFilters, visibleItems } from './assetFilters'
import type { Facet, LibraryAnswer, LibraryItem, LibrarySearch } from './assetFilters'
import { API, request } from '../shared/projectMedia'

const facetNames: Record<Facet, string> = { kind: 'Tipo', style: 'Estilo', owner: 'Dono', license: 'Licença' }
const page = 60             // hundreds of pictures at once would make a phone wait for what nobody scrolled to
const pause = 350           // each search runs a command on this computer, so it waits for the typing to stop

function Picture({ item }: { item: LibraryItem }) {
  const [broken, setBroken] = useState(false)
  if (item.hasPicture && !broken)
    return <img className="asset-picture" loading="lazy" decoding="async" alt="" src={`${API}/library/picture?id=${encodeURIComponent(item.id)}`}
      onError={() => setBroken(true)} />
  const why = broken ? 'a imagem não abriu' : item.kind === 'voice' ? 'voz não tem imagem' : item.kind === 'track' ? 'trilha não tem imagem'
    : item.kind === 'sound' ? 'som não tem imagem' : item.withoutPicture || 'ainda não foi feita nesta máquina'
  return <div className="asset-picture asset-without"><strong>Sem imagem</strong><span>{why}</span></div>
}

function Card({ item, kinds, copied, onCopy }: { item: LibraryItem; kinds: Record<string, string>; copied: boolean; onCopy: (id: string) => void }) {
  return <li className="asset-card">
    <Picture item={item} />
    <div className="asset-body">
      <h2>{item.title}</h2>
      <p className="asset-kind">{facetLabel('kind', item.kind, kinds)}{item.style && ` · ${item.style}`}{item.version && ` · versão ${item.version}`}</p>
      {item.summary && <p>{item.summary}</p>}
      <dl>
        <div><dt>Dono</dt><dd>{facetLabel('owner', facetValue(item, 'owner'), kinds)}</dd></div>
        <div><dt>Licença</dt><dd>{item.license || 'Não dita'}</dd></div>
      </dl>
      <div className="asset-id">
        <code>{item.id}</code>
        <button type="button" onClick={() => onCopy(item.id)} aria-label={`Copiar o id de ${item.title}`}>{copied ? 'Copiado' : 'Copiar id'}</button>
      </div>
    </div>
  </li>
}

/** Read-only: what every module of ClipForge already has to reuse (docs/index.html#biblioteca). */
export default function AssetLibrary() {
  const [answer, setAnswer] = useState<LibraryAnswer | null>(null)
  const [error, setError] = useState('')
  const [filters, setFilters] = useState(noFilters)
  const [text, setText] = useState('')
  const [found, setFound] = useState<(LibrarySearch & { text: string }) | null>(null)
  const [searchError, setSearchError] = useState('')
  const [shown, setShown] = useState(page)
  const [copy, setCopy] = useState({ id: '', message: '' })
  const asked = text.trim()

  const load = useCallback(async (signal?: AbortSignal) => {
    try { setAnswer(await request<LibraryAnswer>('/library', { signal })); setError('') }
    catch (reason) {
      if (signal?.aborted) return
      setError(reason instanceof TypeError ? `Não foi possível conectar à API em ${API}. Confira se o backend está em execução.` : (reason as Error).message)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    // Initial data loading is the external synchronization performed by this effect.
    // oxlint-disable-next-line react/set-state-in-effect
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  useEffect(() => {
    if (!asked) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const result = await request<LibrarySearch>('/library/search?text=' + encodeURIComponent(asked), { signal: controller.signal })
        setFound({ ...result, text: asked }); setSearchError('')
      } catch (reason) { if (!controller.signal.aborted) setSearchError((reason as Error).message) }
    }, pause)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [asked])

  const items = useMemo(() => answer?.items ?? [], [answer])
  const result = asked ? found : null
  const searching = !!asked && found?.text !== asked && !searchError
  const visible = useMemo(() => visibleItems(items, filters, result?.ids ?? null), [items, filters, result])
  const pool = useMemo(() => visibleItems(items, noFilters, result?.ids ?? null), [items, result])
  const filtered = !!asked || facets.some(facet => filters[facet])

  function clear() { setText(''); setSearchError(''); setFilters(noFilters); setShown(page) }

  async function copyId(id: string) {
    try { await navigator.clipboard.writeText(id); setCopy({ id, message: `Copiado: ${id}` }) }
    catch { setCopy({ id: '', message: `O navegador não deixou copiar. O id é ${id}` }) }
  }

  return <main className="asset-library">
    <header>
      <h1>Acervo</h1>
      <p>Tudo o que os módulos do ClipForge já têm para reusar. Só leitura: copie o id e use no pedido do vídeo.</p>
    </header>

    {!answer && !error && <p className="workspace-loading" role="status">Carregando o acervo…</p>}
    {error && <div className="asset-problem" role="alert"><p>{error}</p><button type="button" onClick={() => { setError(''); void load() }}>Tentar de novo</button></div>}

    {answer && <>
      <div className="asset-tools">
        <label className="asset-search">Buscar
          <input type="search" value={text} maxLength={200} placeholder="balcão de loja, chuva, voz em inglês…"
            onChange={event => { setText(event.target.value); setSearchError(''); setShown(page) }} /></label>
        {facets.map(facet => <label key={facet}>{facetNames[facet]}
          <select value={filters[facet]} onChange={event => { setFilters({ ...filters, [facet]: event.target.value }); setShown(page) }}>
            <option value="">Todos</option>
            {facetChoices(pool, filters, facet, answer.kinds).map(choice => <option key={choice.value} value={choice.value}>{choice.label} ({choice.count})</option>)}
          </select></label>)}
      </div>

      <div className="asset-count">
        <p role="status">{searching ? 'Procurando…' : `${visible.length} ${visible.length === 1 ? 'item' : 'itens'}`}</p>
        {filtered && <button type="button" onClick={clear}>Limpar busca e filtros</button>}
      </div>
      {searchError && <p className="asset-problem" role="alert">A busca falhou: {searchError}</p>}
      {result?.only && !searching && <p className="asset-note">Nenhum item tem todas as palavras; estes têm «{result.only}».</p>}
      {result?.notice && !searching && <p className="asset-note">{result.notice}</p>}
      {!visible.length && !searching && !result?.notice && <p className="asset-empty">{items.length ? 'Nada encontrado com essa busca e esses filtros.' : 'O acervo está vazio nesta máquina.'}</p>}

      <ul className="asset-grid" aria-busy={searching}>
        {visible.slice(0, shown).map(item => <Card key={item.id} item={item} kinds={answer.kinds} copied={copy.id === item.id} onCopy={id => void copyId(id)} />)}
      </ul>
      {visible.length > shown && <button type="button" className="asset-more" onClick={() => setShown(shown + page)}>Mostrar mais {Math.min(page, visible.length - shown)}</button>}

      {!!answer.notices.length && <details className="asset-notices"><summary>O que falta nesta máquina ({answer.notices.length})</summary>
        <ul>{answer.notices.map(notice => <li key={notice}>{notice}</li>)}</ul></details>}
    </>}
    <p className="asset-copied" role="status" data-shown={!!copy.message} key={copy.message}>{copy.message}</p>
  </main>
}
