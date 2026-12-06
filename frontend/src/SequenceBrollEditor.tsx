import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API, request, requestResponse } from './projectMedia'
import type { BrollAsset, BrollOperation, BrollPlacement } from './sequenceAssembly'

export function BrollCredits({ asset }: { asset: BrollAsset }) {
  const { credit } = asset
  return <dl className="sequence-times">
    <div><dt>Autoria</dt><dd>{credit.creator}</dd></div>
    <div><dt>Licença</dt><dd>{credit.license}</dd></div>
    <div><dt>Autorização</dt><dd>{credit.authorization}</dd></div>
    <div><dt>Data da consulta</dt><dd>{credit.accessedAt}</dd></div>
    {credit.sourceUrl && <div><dt>Origem</dt><dd><a href={credit.sourceUrl} target="_blank" rel="noreferrer">Consultar origem</a></dd></div>}
    {credit.licenseUrl && <div><dt>Licença na origem</dt><dd><a href={credit.licenseUrl} target="_blank" rel="noreferrer">Consultar licença</a></dd></div>}
    {credit.restrictions && <div><dt>Restrições</dt><dd>{credit.restrictions}</dd></div>}
    {credit.reviewFlags.length > 0 && <div><dt>Alertas de uso</dt><dd>{credit.reviewFlags.map(flag =>
      ({ brand: 'Marca', identifiable_person: 'Pessoa identificável', sensitive: 'Conteúdo sensível' })[flag] ?? flag).join(', ')}</dd></div>}
  </dl>
}

export default function SequenceBrollEditor({ path, items, duration, canStage, onStage }: {
  path: string; items: BrollPlacement[]; duration: number; canStage: boolean; onStage: (operation: BrollOperation) => void
}) {
  const catalog = `${path}/broll-assets`
  const [open, setOpen] = useState(false)
  const [assets, setAssets] = useState<BrollAsset[] | null>(null)
  const [id, setId] = useState('')
  const [assetId, setAssetId] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [uploading, setUploading] = useState(false)
  const [notice, setNotice] = useState('')
  const [today] = useState(() => new Date().toISOString().slice(0, 10))
  const pending = useRef<AbortController | null>(null)
  const placement = items.find(item => item.id === id)
  const asset = assets?.find(item => item.id === assetId) ?? (assetId === placement?.asset.id ? placement?.asset : undefined)
  const source = asset ? `${API}${catalog}/${asset.id}/content` : ''
  const maxDuration = asset?.media.durationSeconds == null ? duration : Math.floor((asset.media.durationSeconds + .000001) * 30)

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setLoading(true)
      setError('')
      void request<BrollAsset[]>(catalog, { signal: controller.signal })
        .then(result => {
          if (!controller.signal.aborted) setAssets(previous => [...new Map([...result, ...(previous ?? [])]
            .map(item => [item.id, item])).values()])
        })
        .catch(reason => { if (!controller.signal.aborted) setError((reason as Error).message) })
        .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    }, 0)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [catalog, open])
  useEffect(() => () => pending.current?.abort(), [])

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (uploading) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const body = new FormData()
    const file = fields.get('file')
    if (!(file instanceof File) || file.size === 0) return
    const optional = (name: string) => String(fields.get(name) ?? '').trim() || undefined
    body.set('file', file)
    body.set('metadata', JSON.stringify({
      title: fields.get('title'), creator: fields.get('creator'), license: fields.get('license'),
      authorization: fields.get('authorization'), accessedAt: fields.get('accessedAt'),
      authorized: fields.has('authorized'), sourceUrl: optional('sourceUrl'), licenseUrl: optional('licenseUrl'),
      restrictions: optional('restrictions'),
    }))
    const controller = new AbortController()
    pending.current = controller
    setUploading(true)
    setError('')
    setNotice('')
    try {
      const result = await request<BrollAsset>(catalog, { method: 'POST', body, signal: controller.signal })
      if (controller.signal.aborted) return
      setAssets(previous => [...(previous ?? []).filter(item => item.id !== result.id), result])
      setAssetId(result.id)
      setNotice(`${result.credit.title} adicionado ao catálogo.`)
      form.reset()
    } catch (reason) {
      if (!controller.signal.aborted) setError((reason as Error).message)
    } finally {
      if (pending.current === controller) {
        pending.current = null
        if (!controller.signal.aborted) setUploading(false)
      }
    }
  }

  function stage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canStage || !asset) return
    const fields = new FormData(event.currentTarget)
    const startFrame = Number(fields.get('startFrame'))
    const endFrame = Number(fields.get('endFrame'))
    if (endFrame <= startFrame || endFrame - startFrame > maxDuration) {
      setError('Escolha um fim depois do início que caiba na duração do asset.')
      return
    }
    if (!fields.has('creditsConfirmed')) return
    const confirmation = event.currentTarget.elements.namedItem('creditsConfirmed')
    if (confirmation instanceof HTMLInputElement) confirmation.checked = false
    setError('')
    setNotice('Inserção adicionada ao lote. Simule para conferir as bordas.')
    onStage({ op: 'put-broll', id: placement?.id ?? crypto.randomUUID(), assetId: asset.id, startFrame, endFrame, creditsConfirmed: true })
  }

  return <details className="finish-details sequence-broll" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>B-roll com fala contínua</summary>
    {items.length > 0 && <label>Inserção de B-roll
      <select value={placement?.id ?? ''} onChange={event => {
        const item = items.find(item => item.id === event.target.value)
        setId(item?.id ?? '')
        setAssetId(item?.asset.id ?? '')
        setError('')
      }}>
        <option value="">Nova inserção</option>
        {items.map(item => <option key={item.id} value={item.id}>{item.asset.credit.title} · quadros {item.startFrame}–{item.endFrame}</option>)}
      </select>
    </label>}
    {loading && <p role="status">Carregando catálogo local…</p>}
    <form className="sequence-form" onSubmit={stage}>
      <fieldset disabled={!canStage || duration === 0}>
        <label>Asset visual
          <select value={asset?.id ?? ''} onChange={event => { setAssetId(event.target.value); setError('') }} required>
            <option value="">Selecione um asset</option>
            {asset && !assets?.some(item => item.id === asset.id) && <option value={asset.id}>{asset.credit.title}</option>}
            {assets?.map(item => <option key={item.id} value={item.id}>{item.credit.title} · {item.credit.creator}</option>)}
          </select>
        </label>
        <div className="assembly-pair" key={placement?.id ?? 'new'}>
          <label>Quadro inicial do B-roll
            <input type="number" min={0} max={duration - 1} name="startFrame" defaultValue={placement?.startFrame ?? 0} required />
          </label>
          <label>Fim exclusivo do B-roll
            <input type="number" min={1} max={duration} name="endFrame" defaultValue={placement?.endFrame ?? Math.min(30, duration)} required />
          </label>
        </div>
        {asset && <>
          {asset.media.extension === 'mp4' ?
            <video className="sequence-broll-media" aria-label={asset.credit.title} src={source} controls muted preload="metadata" /> :
            <img className="sequence-broll-media" src={source} alt={asset.credit.title} loading="lazy" />}
          <BrollCredits asset={asset} />
          {asset.media.extension === 'mp4' && <p>Até {maxDuration} quadros na sequência. O áudio do asset fica fora da mixagem.</p>}
          <label className="assembly-check" key={asset.id}><input type="checkbox" name="creditsConfirmed" required />
            Confirmei a autorização e os créditos desta inserção
          </label>
        </>}
        <div className="assembly-actions">
          <button type="submit" className="secondary" disabled={!asset}>Adicionar B-roll ao lote</button>
          {placement && <button type="button" className="secondary" onClick={() => {
            onStage({ op: 'delete-broll', id: placement.id })
            setNotice('Remoção da inserção adicionada ao lote.')
          }}>Remover inserção no lote</button>}
        </div>
      </fieldset>
    </form>
    <details className="finish-details">
      <summary>Importar arquivo autorizado</summary>
      <form className="sequence-form" onSubmit={upload}>
        <fieldset disabled={uploading}>
          <label>Arquivo visual<input name="file" type="file" accept=".jpg,.jpeg,.png,.webp,.mp4" required /></label>
          <div className="assembly-pair">
            <label>Título do asset<input name="title" maxLength={200} required /></label>
            <label>Autor ou responsável<input name="creator" maxLength={200} required /></label>
            <label>Licença ou permissão<input name="license" maxLength={300} required /></label>
            <label>Data da consulta<input name="accessedAt" type="date" defaultValue={today} required /></label>
          </div>
          <label>Registro da autorização<textarea name="authorization" maxLength={1000} rows={2} required /></label>
          <label>Restrições de uso<textarea name="restrictions" maxLength={1000} rows={2} /></label>
          <div className="assembly-pair">
            <label>URL da origem<input name="sourceUrl" type="url" maxLength={2048} /></label>
            <label>URL da licença<input name="licenseUrl" type="url" maxLength={2048} /></label>
          </div>
          <label className="assembly-check"><input name="authorized" type="checkbox" required />Confirmo a autorização para usar este arquivo</label>
          <button type="submit" className="secondary">Importar para o catálogo local</button>
        </fieldset>
      </form>
      {uploading && <button type="button" className="secondary" onClick={() => {
        pending.current?.abort()
        setUploading(false)
        setNotice('Importação cancelada.')
      }}>Cancelar importação</button>}
    </details>
    {uploading && <p role="status">Importando e conferindo o arquivo…</p>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </details>
}

export function SequenceBrollPreview({ path, body, items, duration }: {
  path: string; body: string; items: BrollPlacement[]; duration: number
}) {
  const [chosen, setChosen] = useState(items[0].id)
  const [image, setImage] = useState('')
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const item = items.find(item => item.id === chosen) ?? items[0]
  const frames = Array.from(new Set([item.startFrame - 1, item.startFrame, item.endFrame - 1, item.endFrame]
    .filter(frame => frame >= 0 && frame < duration)))
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => () => { if (image) URL.revokeObjectURL(image) }, [image])

  async function render() {
    const controller = new AbortController()
    pending.current = controller
    setFailure('')
    setBusy(true)
    try {
      const response = await requestResponse(`${path}/operations/preview/broll/${item.id}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal: controller.signal,
      })
      const png = await response.blob()
      if (!controller.signal.aborted) setImage(URL.createObjectURL(png))
    } catch (reason) {
      if (!controller.signal.aborted) setFailure((reason as Error).message)
    } finally {
      if (pending.current === controller) setBusy(false)
    }
  }

  return <section className="sequence-zoom-preview assembly-fields" aria-label="Quadros da inserção de B-roll">
    <h3>Quadros da inserção de B-roll</h3>
    {items.length > 1 && <label>Inserção na prévia<select value={chosen} disabled={busy} onChange={event => {
      setChosen(event.target.value); setImage(''); setFailure('')
    }}>
      {items.map(item => <option key={item.id} value={item.id}>{item.asset.credit.title} · quadro {item.startFrame}</option>)}
    </select></label>}
    {!image && <div className="assembly-actions">
      <button type="button" className="secondary" disabled={busy} onClick={() => void render()}>Gerar quadros do B-roll</button>
      {busy && <button type="button" className="secondary" onClick={() => pending.current?.abort()}>Cancelar prévia</button>}
    </div>}
    {busy && <p role="status">Renderizando as bordas…</p>}
    {failure && <p role="alert">{failure}</p>}
    {image && <figure style={{ maxWidth: 4 + frames.length * 274 }}>
      <img src={image} alt={`B-roll nos quadros ${frames.join(', ')}, da esquerda para a direita`} />
      <figcaption style={{ gridTemplateColumns: `repeat(${frames.length}, minmax(0, 1fr))` }}>
        {frames.map(frame => <span key={frame}>{frame} · {frame < item.startFrame ? 'Antes' : frame >= item.endFrame ? 'Depois' : 'Durante'}</span>)}
      </figcaption>
    </figure>}
  </section>
}
