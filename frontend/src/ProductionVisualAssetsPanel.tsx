import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  chooseVisualAsset, downloadVisualAsset, importVisualFile, readVisualAssets, readVisualCredits, searchVisualAssets, visualAssetContent,
} from './productionAssetsApi'
import type {
  AssetDownload, AssetLocalImport, AssetReviewFlag, AssetScene, AssetSearchItem, AssetSearchResult, AssetSelection, LocalVisualAsset,
  VisualAssetCredits, VisualAssetsState,
} from './productionAssetsApi'
import { isDefinitiveMediaError, productionMediaError } from './productionMediaApi'
import './ProductionMediaPanels.css'

const providerNames = { local: 'Acervo local', pexels: 'Pexels', pixabay: 'Pixabay' }
const orientationNames = { landscape: 'Horizontal', portrait: 'Vertical', square: 'Quadrada' }
const flagNames: Record<AssetReviewFlag, string> = { brand: 'Marca visível', identifiable_person: 'Pessoa identificável', sensitive: 'Conteúdo sensível' }
const flags = Object.keys(flagNames) as AssetReviewFlag[]
const dateTimeFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

type AssetCommand =
  | { kind: 'import'; file: File; value: AssetLocalImport }
  | { kind: 'download'; value: AssetDownload }
  | { kind: 'select'; value: AssetSelection }
type PendingAssetCommand = { key: string; command: AssetCommand }
type SelectionTarget = { scene: AssetScene; asset?: LocalVisualAsset }

function optional(values: FormData, key: string) { return String(values.get(key) ?? '').trim() || undefined }

function authorization(values: FormData) {
  return { authorization: String(values.get('authorization') ?? '').trim(), authorized: true as const,
    restrictions: optional(values, 'restrictions'), reviewFlags: values.getAll('reviewFlags') as AssetReviewFlag[] }
}

function AssetFlagList({ list }: { list: AssetReviewFlag[] }) {
  return list.length > 0 && <ul className="production-media-flags" aria-label="Alertas de revisão">{list.map(flag => <li key={flag} className="production-status" data-status="pending_review">{flagNames[flag]}</li>)}</ul>
}

function SourceLink({ url, children }: { url: string | null; children: string }) {
  if (!url || !/^https?:\/\//i.test(url)) return null
  return <a href={url} target="_blank" rel="noreferrer">{children}</a>
}

/** Pexels and Pixabay ask for a visible credit to the author and the provider wherever their material is shown. */
function ProviderCredit({ asset }: { asset: Pick<LocalVisualAsset, 'provider' | 'creator' | 'sourceUrl'> & { kind?: 'image' | 'video' } }) {
  if (asset.provider === 'local') return <>{asset.creator}</>
  const label = `${asset.kind === 'video' ? 'Vídeo' : asset.kind === 'image' ? 'Foto' : 'Material'} de ${asset.creator} no ${providerNames[asset.provider]}`
  return asset.sourceUrl ? <SourceLink url={asset.sourceUrl}>{label}</SourceLink> : <>{label}</>
}

function AuthorizationFields({ remote = false }: { remote?: boolean }) {
  return <>
    <label>Base da autorização<textarea name="authorization" required rows={2} maxLength={1000} /></label>
    <label>Restrições conhecidas (opcional)<textarea name="restrictions" rows={2} maxLength={1000} /></label>
    <fieldset className="production-media-choices">
      <legend>Alertas de revisão</legend>
      {flags.map(flag => <label key={flag}><input type="checkbox" name="reviewFlags" value={flag} /> {flagNames[flag]}</label>)}
    </fieldset>
    <label className="production-media-checkbox"><input type="checkbox" name="authorized" required />
      {remote ? 'Confirmo que posso baixar e guardar este material localmente.' : 'Confirmo autorização para importar este material.'}</label>
  </>
}

function LocalAssetForm({ disabled, onImport }: { disabled: boolean; onImport: (file: File, value: AssetLocalImport) => void }) {
  const [fileError, setFileError] = useState('')
  const [latestAccessDate] = useState(() => new Date().toISOString().slice(0, 10))

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const file = values.get('file')
    if (!(file instanceof File) || !file.size || file.size > 256 * 1024 * 1024) {
      setFileError('Selecione JPEG, PNG, WebP ou MP4 de até 256 MiB.')
      return
    }
    setFileError('')
    onImport(file, { ...authorization(values), title: String(values.get('title')).trim(), creator: String(values.get('creator')).trim(),
      sourceUrl: optional(values, 'sourceUrl'), license: String(values.get('license')).trim(), licenseUrl: optional(values, 'licenseUrl'),
      accessedAt: String(values.get('accessedAt')) })
  }

  return <details className="production-media-collapse">
    <summary>Importar material local</summary>
    <form className="production-form" onSubmit={submit}>
      <fieldset disabled={disabled}>
        <div className="production-media-local-fields">
          <label>Arquivo local<input name="file" type="file" accept="image/jpeg,image/png,image/webp,video/mp4,.jpg,.jpeg,.png,.webp,.mp4"
            required onChange={() => setFileError('')} /></label>
          <label>Título do material<input name="title" required maxLength={200} /></label>
          <label>Autor ou acervo<input name="creator" required maxLength={200} /></label>
          <label>Página de origem (opcional)<input name="sourceUrl" type="url" maxLength={2048} /></label>
          <label>Licença<input name="license" required maxLength={300} /></label>
          <label>Página da licença (opcional)<input name="licenseUrl" type="url" maxLength={2048} /></label>
          <label>Data de acesso<input name="accessedAt" type="date" max={latestAccessDate} required /></label>
        </div>
        <AuthorizationFields />
        {fileError && <p className="production-feedback is-error" role="alert">{fileError}</p>}
        <button type="submit" className="production-button is-primary production-media-fit">Salvar material local</button>
      </fieldset>
    </form>
  </details>
}

function DownloadDialog({ candidate, onClose, onConfirm }: { candidate: AssetSearchItem; onClose: () => void; onConfirm: (value: AssetDownload) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    dialog.current?.close()
    onConfirm({ ...authorization(values), provider: candidate.provider, resultId: candidate.id })
  }

  return <dialog ref={dialog} className="production-dialog" aria-labelledby="asset-download-title" onClose={onClose}>
    <form className="production-form" onSubmit={submit}>
      <h2 id="asset-download-title">Baixar material para o acervo</h2>
      <p>{candidate.title} · <ProviderCredit asset={candidate} /> · {candidate.license}</p>
      <fieldset><AuthorizationFields /></fieldset>
      <div className="production-actions">
        <button type="button" className="production-button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button type="submit" className="production-button is-primary">Confirmar download</button>
      </div>
    </form>
  </dialog>
}

function SelectionDialog({ target, onClose, onConfirm }: { target: SelectionTarget; onClose: () => void; onConfirm: (reason?: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const flagged = !!target.asset?.reviewFlags.length
  useEffect(() => { dialog.current?.showModal() }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = optional(new FormData(event.currentTarget), 'reason')
    dialog.current?.close()
    onConfirm(reason)
  }

  return <dialog ref={dialog} className="production-dialog" aria-labelledby="asset-select-title" onClose={onClose}>
    <form className="production-form" onSubmit={submit}>
      <h2 id="asset-select-title">{target.asset ? 'Confirmar material da cena' : 'Remover material da cena'}</h2>
      <p>{target.scene.sectionTitle} · <span lang="en">{target.scene.text}</span></p>
      {target.asset && <>
        <p>{target.asset.title} · <ProviderCredit asset={target.asset} /> · {target.asset.license}</p>
        {target.asset.restrictions && <p>{target.asset.restrictions}</p>}
        <AssetFlagList list={target.asset.reviewFlags} />
      </>}
      <fieldset>
        {flagged && <label className="production-media-checkbox"><input type="checkbox" required /> Conferi os alertas deste material para a cena.</label>}
        <label>{flagged ? 'Justificativa para uso na cena' : 'Motivo (opcional)'}<textarea name="reason" required={flagged} maxLength={1000} rows={3} /></label>
      </fieldset>
      <div className="production-actions">
        <button type="button" className="production-button" autoFocus onClick={() => dialog.current?.close()}>Voltar</button>
        <button type="submit" className={`production-button ${target.asset ? 'is-primary' : 'is-danger'}`}>{target.asset ? 'Confirmar seleção' : 'Confirmar remoção'}</button>
      </div>
    </form>
  </dialog>
}

function AssetSearch({ projectId, providers, query, onQuery, disabled, onDownload }: {
  projectId: string; providers: VisualAssetsState['providers']; query: string; onQuery: (value: string) => void;
  disabled: boolean; onDownload: (asset: AssetSearchItem) => void;
}) {
  const [result, setResult] = useState<AssetSearchResult>()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [kind, setKind] = useState('image')
  const pending = useRef<AbortController | null>(null)
  const enabled = providers.filter(provider => provider.configured)
  useEffect(() => () => pending.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const filters = new URLSearchParams()
    for (const [key, value] of values) if (typeof value === 'string' && value.trim()) filters.set(key, value.trim())
    const controller = new AbortController()
    pending.current?.abort()
    pending.current = controller
    setLoading(true)
    setError('')
    setResult(undefined)
    try {
      const response = await searchVisualAssets(projectId, filters, controller.signal)
      if (!controller.signal.aborted) setResult(response)
    } catch (failure) {
      if (!controller.signal.aborted) setError(productionMediaError(failure))
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }

  return <section id="production-assets-search" className="production-media-group" aria-labelledby="assets-search-heading">
    <h3 id="assets-search-heading">Buscar em bancos de mídia</h3>
    <ul className="production-media-providers" aria-label="Provedores disponíveis">
      {providers.map(provider => <li key={provider.id}>{providerNames[provider.id]} · {provider.configured ? 'Configurado' : 'Sem credenciais'}</li>)}
    </ul>
    {!enabled.length && <p>Use a importação local para adicionar imagens ou vídeos.</p>}
    {enabled.length > 0 && <form className="production-form" onSubmit={event => void submit(event)}>
      <fieldset className="production-media-fields" disabled={disabled || loading}>
        <label>Provedor<select name="provider">{enabled.map(provider => <option key={provider.id} value={provider.id}>{providerNames[provider.id]}</option>)}</select></label>
        <label>Palavras-chave da busca<input name="q" value={query} required minLength={2} maxLength={100} onChange={event => onQuery(event.target.value)} /></label>
        <label>Tipo de material<select name="kind" value={kind} onChange={event => setKind(event.target.value)}><option value="image">Imagem</option><option value="video">Vídeo</option></select></label>
        <label>Orientação<select name="orientation"><option value="">Qualquer</option>
          {Object.entries(orientationNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Largura mínima (px)<input name="minWidth" min={1} type="number" /></label>
        <label>Altura mínima (px)<input name="minHeight" min={1} type="number" /></label>
        {kind === 'video' && <>
          <label>Duração mínima (s)<input name="minDurationSeconds" min={0} step={0.1} type="number" /></label>
          <label>Duração máxima (s)<input name="maxDurationSeconds" min={0} step={0.1} type="number" /></label>
        </>}
        <button className="production-button is-primary production-media-fit" type="submit">Buscar materiais</button>
      </fieldset>
    </form>}
    {loading && <p role="status">Consultando o provedor pela API local…</p>}
    {error && <p className="production-feedback is-error" role="alert">{error}</p>}
    {result && <div className="production-media-spacing">
      <p role="status">{result.items.length} resultado(s) para “{result.query}”. Cache até {dateTimeFormat.format(new Date(result.expiresAt))}.</p>
      <p><SourceLink url={providers.find(provider => provider.id === result.provider)?.sourceUrl ?? null}>{`Resultados fornecidos por ${providerNames[result.provider]}`}</SourceLink></p>
      <ul className="production-media-list">{result.items.map(asset => <li className="production-media-item" key={asset.id}>
        <strong>{asset.title}</strong>
        <p><ProviderCredit asset={asset} /> · {asset.license} · {asset.width}×{asset.height}{asset.durationSeconds != null && ` · ${asset.durationSeconds} s`}</p>
        <div className="production-actions">
          <SourceLink url={asset.sourceUrl}>Abrir página de origem</SourceLink>
          <button className="production-button" type="button" disabled={disabled} onClick={() => onDownload(asset)}>Baixar para o acervo</button>
        </div>
      </li>)}</ul>
    </div>}
  </section>
}

function LibraryEntry({ asset, projectId }: { asset: LocalVisualAsset; projectId: string }) {
  const [open, setOpen] = useState(false)
  const media = visualAssetContent(projectId, asset.id)
  return <li className="production-media-item">
    <details onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>{asset.title}</summary>
      <p><ProviderCredit asset={asset} /> · {asset.width}×{asset.height}
        {asset.durationSeconds != null && ` · ${asset.durationSeconds} s`}</p>
      {open && (asset.kind === 'video' ? <video className="production-media-visual" controls preload="none" src={media} aria-label={asset.title} />
        : <img className="production-media-visual" src={media} alt={asset.title} loading="lazy" />)}
      <AssetFlagList list={asset.reviewFlags} />
      <dl className="production-media-provenance">
        <div><dt>Licença</dt><dd>{asset.license} <SourceLink url={asset.licenseUrl}>Ver licença</SourceLink></dd></div>
        <div><dt>Autorização</dt><dd>{asset.authorization}</dd></div>
        <div><dt>Data de acesso</dt><dd>{asset.accessedAt} <SourceLink url={asset.sourceUrl}>Ver origem</SourceLink></dd></div>
        {asset.restrictions && <div><dt>Restrições</dt><dd>{asset.restrictions}</dd></div>}
        <div><dt>SHA-256</dt><dd><code>{asset.sha256}</code></dd></div>
      </dl>
    </details>
  </li>
}

function SceneEntry({ scene, number, library, disabled, onSearch, onSelect }: {
  scene: AssetScene; number: number; library: LocalVisualAsset[]; disabled: boolean; onSearch: (keywords: string[]) => void; onSelect: (target: SelectionTarget) => void;
}) {
  const selected = library.find(asset => asset.id === scene.selection?.assetId)
  const [choice, setChoice] = useState(selected?.id ?? '')
  return <li className="production-media-item">
    <details>
      <summary>Cena {number} · {scene.sectionTitle}{selected ? ` · ${selected.title}` : ''}</summary>
      <p lang="en">{scene.text}</p>
      {scene.keywords.length > 0 && <div className="production-media-scene-keywords">
        <span>{scene.keywords.join(' · ')}</span>
        <button type="button" className="production-button" onClick={() => onSearch(scene.keywords)}>Usar palavras-chave na busca</button>
      </div>}
      {selected && <AssetFlagList list={selected.reviewFlags} />}
      {!library.length && <p>Adicione material ao acervo para selecionar nesta cena.</p>}
      {!!library.length && <div className="production-form production-media-scene-select">
        <label>Material para a cena {number}<select value={choice} disabled={disabled} onChange={event => setChoice(event.target.value)}>
          <option value="">Sem material selecionado</option>
          {library.map(asset => <option key={asset.id} value={asset.id}>{asset.title} · {providerNames[asset.provider]}</option>)}
        </select></label>
        <button className="production-button" type="button" disabled={disabled || choice === (selected?.id ?? '')}
          onClick={() => onSelect({ scene, asset: library.find(asset => asset.id === choice) })}>Conferir seleção</button>
      </div>}
    </details>
  </li>
}

function Credits({ projectId, revisionId }: { projectId: string; revisionId: string | null }) {
  const [credits, setCredits] = useState<VisualAssetCredits>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function load() {
    const controller = new AbortController()
    pending.current?.abort()
    pending.current = controller
    setError('')
    setBusy(true)
    try {
      const result = await readVisualCredits(projectId, controller.signal)
      if (!controller.signal.aborted) setCredits(result)
    } catch (failure) {
      if (!controller.signal.aborted) setError(productionMediaError(failure))
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  const current = credits?.scriptRevisionId === revisionId ? credits : undefined
  function download() {
    if (!current) return
    const objectUrl = URL.createObjectURL(new Blob([JSON.stringify(current, null, 2)], { type: 'application/json' }))
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = `creditos-${projectId}.json`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
  }

  return <section className="production-media-group" aria-labelledby="production-credits-heading">
    <h3 id="production-credits-heading">Créditos e restrições</h3>
    <div className="production-actions">
      <button className="production-button" type="button" disabled={busy} onClick={() => void load()}>Consultar créditos</button>
      {current && <button className="production-button" type="button" onClick={download}>Exportar créditos JSON</button>}
    </div>
    {busy && <p role="status">Consultando créditos…</p>}
    {error && <p className="production-feedback is-error" role="alert">{error}</p>}
    {current && (current.credits.length > 0 ? <ul className="production-media-list">{current.credits.map(entry => <li className="production-media-item" key={entry.assetId}>
      <strong>{entry.title}</strong>
      <p><ProviderCredit asset={entry} /> · {entry.license} · {entry.sceneIds.length} cena(s)</p>
      {entry.restrictions && <p>{entry.restrictions}</p>}
      <AssetFlagList list={entry.reviewFlags} />
      <SourceLink url={entry.sourceUrl}>Ver origem</SourceLink>
    </li>)}</ul> : <p role="status">Nenhum material selecionado nas cenas.</p>)}
  </section>
}

export default function ProductionVisualAssetsPanel({ projectId, refreshKey, disabled = false, onTimelineSourceChange }: {
  projectId: string; refreshKey?: string; disabled?: boolean; onTimelineSourceChange?: () => void;
}) {
  const [state, setState] = useState<VisualAssetsState>()
  const [refresh, setRefresh] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean }>()
  const [pending, setPending] = useState<PendingAssetCommand>()
  const [candidate, setCandidate] = useState<AssetSearchItem>()
  const [selection, setSelection] = useState<SelectionTarget>()
  const [query, setQuery] = useState('')
  const inFlight = useRef(false)
  const transfer = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      setLoading(true)
      setLoadError('')
      try {
        const value = await readVisualAssets(projectId, controller.signal)
        if (!controller.signal.aborted) setState(value)
      } catch (error) {
        if (!controller.signal.aborted) setLoadError(productionMediaError(error))
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void load()
    return () => controller.abort()
  }, [projectId, refreshKey, refresh])
  useEffect(() => () => transfer.current?.abort(), [])

  async function run({ key, command }: PendingAssetCommand) {
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setFeedback(undefined)
    setPending({ key, command })
    const controller = new AbortController()
    transfer.current = command.kind === 'select' ? null : controller
    try {
      let result: VisualAssetsState | undefined
      // A prior transfer may already have committed before its browser response was interrupted.
      if (pending?.key === key) {
        const current = await readVisualAssets(projectId, controller.signal)
        if (current.audit.some(event => event.requestId === key)) result = current
      }
      result ??= command.kind === 'import' ? await importVisualFile(projectId, command.file, command.value, key, controller.signal)
        : command.kind === 'download' ? await downloadVisualAsset(projectId, command.value, key, controller.signal)
          : await chooseVisualAsset(projectId, command.value, key)
      setState(result)
      if (command.kind === 'select') onTimelineSourceChange?.()
      setPending(undefined)
      setFeedback({ message: command.kind === 'select' ? 'Escolha confirmada no histórico da cena.' : 'Material confirmado no acervo local.' })
    } catch (failure) {
      if (isDefinitiveMediaError(failure)) { setPending(undefined); setRefresh(value => value + 1) }
      const message = controller.signal.aborted ? 'Transferência interrompida no navegador. Consulte o estado antes de repetir.' : productionMediaError(failure)
      setFeedback({ message, error: true })
    } finally {
      transfer.current = null
      setBusy(false)
      inFlight.current = false
    }
  }

  function submit(command: AssetCommand) { if (!pending) void run({ key: crypto.randomUUID(), command }) }
  const locked = disabled || loading || busy || !!loadError || !!pending

  return <section id="production-assets" className="production-panel production-media-panel" aria-labelledby="production-assets-heading">
    <div className="production-media-heading production-media-top">
      <h2 id="production-assets-heading">Assets visuais</h2>
      <button type="button" className="production-button" disabled={loading || busy} onClick={() => setRefresh(value => value + 1)}>Atualizar assets</button>
    </div>
    {loading && <p role="status">Consultando cenas e acervo…</p>}
    {loadError && <p className="production-feedback is-error" role="alert">{loadError}</p>}
    {feedback && <p className={`production-feedback is-${feedback.error ? 'error' : 'success'}`} role={feedback.error ? 'alert' : 'status'}>{feedback.message}</p>}
    {pending && <div className="production-feedback production-pending">
      <p role="status">{busy ? pending.command.kind === 'select' ? 'Confirmando a seleção…' : 'Guardando e verificando o material localmente…' : 'Há uma confirmação de material pendente.'}</p>
      {busy && pending.command.kind !== 'select' && <button type="button" className="production-button is-danger" onClick={() => transfer.current?.abort()}>Interromper transferência</button>}
      {!busy && <button type="button" className="production-button" disabled={disabled || loading} onClick={() => void run(pending)}>Retomar operação de material</button>}
    </div>}
    {!!state?.blockers.length && <ul className="production-media-blocks">{state.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul>}
    {state && <>
      <section className="production-media-group" aria-labelledby="production-visual-scenes-heading">
        <h3 id="production-visual-scenes-heading">Cenas do roteiro</h3>
        {state.scenes.length > 0 ? <ol className="production-media-list">{state.scenes.map((scene, index) => <SceneEntry
          key={`${scene.id}:${scene.selection?.id ?? ''}`} scene={scene} number={index + 1} library={state.library}
          disabled={locked || !state.capabilities.canCurate} onSearch={keywords => {
            setQuery(keywords.join(' ')); document.getElementById('production-assets-search')?.scrollIntoView()
          }} onSelect={setSelection} />)}</ol> : <p>Nenhuma cena disponível para seleção.</p>}
      </section>
      <AssetSearch projectId={projectId} providers={state.providers} query={query} onQuery={setQuery}
        disabled={locked || !state.capabilities.canImport} onDownload={setCandidate} />
      <section className="production-media-group" aria-labelledby="production-visual-library-heading">
        <h3 id="production-visual-library-heading">Acervo local ({state.library.length})</h3>
        <LocalAssetForm key={state.library.length} disabled={locked || !state.capabilities.canImport} onImport={(file, value) => submit({ kind: 'import', file, value })} />
        {state.library.length > 0 ? <ul className="production-media-list">{state.library.map(asset => <LibraryEntry asset={asset} projectId={projectId} key={asset.id} />)}</ul>
          : <p>Nenhum material no acervo.</p>}
      </section>
      <Credits key={`${state.scriptRevisionId}:${state.scenes.map(scene => scene.selection?.id ?? '').join(',')}`} projectId={projectId} revisionId={state.scriptRevisionId} />
    </>}
    {candidate && <DownloadDialog candidate={candidate} onClose={() => setCandidate(undefined)} onConfirm={value => submit({ kind: 'download', value })} />}
    {selection && state?.scriptRevisionId && <SelectionDialog target={selection} onClose={() => setSelection(undefined)} onConfirm={reason => submit({ kind: 'select', value: {
      sceneId: selection.scene.id, expectedScriptRevisionId: state.scriptRevisionId!, expectedSelectionId: selection.scene.selection?.id ?? null,
      assetId: selection.asset?.id ?? null, confirmed: true, reason,
    } })} />}
  </section>
}
