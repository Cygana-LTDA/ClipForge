import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { API, request, requestResponse } from '../../shared/projectMedia'
import { boardWidth, pictureKey } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import SequencePictureFit from '../base/SequencePictureFit'
import SequenceAssetImport, { AssetCredits } from '../base/SequenceAssetImport'
import type { BrollAsset, BrollOperation, BrollPlacement } from '../base/sequenceAssembly'

export default function SequenceBrollEditor({ path, items, duration, canStage, onStage }: {
  path: string; items: BrollPlacement[]; duration: number; canStage: boolean; onStage: (operation: BrollOperation) => void
}) {
  const catalog = `${path}/broll-assets`
  const { format, pictures } = useSequenceScreen()
  const [open, setOpen] = useState(false)
  const [assets, setAssets] = useState<BrollAsset[] | null>(null)
  const [id, setId] = useState('')
  const [assetId, setAssetId] = useState('')
  const [picture, setPicture] = useState('')
  const [size, setSize] = useState<{ width: number; height: number } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const placement = items.find(item => item.id === id)
  const asset = assets?.find(item => item.id === assetId) ?? (assetId === placement?.asset.id ? placement?.asset : undefined)
  const source = asset ? `${API}${catalog}/${asset.id}/content` : ''
  const maxDuration = asset?.media.durationSeconds == null ? duration : Math.floor((asset.media.durationSeconds + .000001) * 30)

  function choose(next: string, chosen = '') {
    setAssetId(next)
    setPicture(chosen)
    setSize(null)
    setError('')
  }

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
    // Kept as it was saved when nobody changed it: the API takes a fill with a background, which has no option of its own here.
    const chosen = picture && picture === pictureKey(placement?.picture) ? placement?.picture : pictures.find(item => item.key === picture)?.value
    onStage({ op: 'put-broll', id: placement?.id ?? crypto.randomUUID(), assetId: asset.id, startFrame, endFrame, creditsConfirmed: true,
      ...(chosen && { picture: chosen }) })
  }

  return <details className="finish-details sequence-broll" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>B-roll com fala contínua</summary>
    {items.length > 0 && <label>Inserção de B-roll
      <select value={placement?.id ?? ''} onChange={event => {
        const item = items.find(item => item.id === event.target.value)
        setId(item?.id ?? '')
        choose(item?.asset.id ?? '', pictureKey(item?.picture))
      }}>
        <option value="">Nova inserção</option>
        {items.map(item => <option key={item.id} value={item.id}>{item.asset.credit.title} · quadros {item.startFrame}–{item.endFrame}</option>)}
      </select>
    </label>}
    {loading && <p role="status">Carregando catálogo local…</p>}
    <form className="sequence-form" onSubmit={stage}>
      <fieldset disabled={!canStage || duration === 0}>
        <label>Asset visual
          <select value={asset?.id ?? ''} onChange={event => choose(event.target.value)} required>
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
            <video className="sequence-broll-media" aria-label={asset.credit.title} src={source} controls muted preload="metadata"
              onLoadedMetadata={({ currentTarget }) => setSize({ width: currentTarget.videoWidth, height: currentTarget.videoHeight })} /> :
            <img className="sequence-broll-media" src={source} alt={asset.credit.title} loading="lazy"
              onLoad={({ currentTarget }) => setSize({ width: currentTarget.naturalWidth, height: currentTarget.naturalHeight })} />}
          <AssetCredits credit={asset.credit} />
          {pictures.length > 0 && <>
            <SequencePictureFit label="Imagem que não tem a forma da tela" none="Sem escolha" choices={pictures} value={picture} onChange={setPicture} />
            {size && <p>Este arquivo tem {size.width} × {size.height}, e a tela tem {format.width} × {format.height}.</p>}
          </>}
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
    <SequenceAssetImport<BrollAsset> catalog={catalog} fileLabel="Arquivo visual" titleLabel="Título do asset" accept=".jpg,.jpeg,.png,.webp,.mp4"
      onImported={result => { setAssets(previous => [...(previous ?? []).filter(item => item.id !== result.id), result]); choose(result.id) }} />
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </details>
}

export function SequenceBrollPreview({ path, body, items, duration }: {
  path: string; body: string; items: BrollPlacement[]; duration: number
}) {
  const { format } = useSequenceScreen()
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
    {image && <figure style={{ maxWidth: boardWidth(format, frames.length) }}>
      <img src={image} alt={`B-roll nos quadros ${frames.join(', ')}, da esquerda para a direita`} />
      <figcaption style={{ gridTemplateColumns: `repeat(${frames.length}, minmax(0, 1fr))` }}>
        {frames.map(frame => <span key={frame}>{frame} · {frame < item.startFrame ? 'Antes' : frame >= item.endFrame ? 'Depois' : 'Durante'}</span>)}
      </figcaption>
    </figure>}
  </section>
}
