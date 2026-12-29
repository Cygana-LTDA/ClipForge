import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import Problem from '../base/Problem'
import { API, request, requestResponse } from '../../shared/projectMedia'
import { boardWidth, pictureKey } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import SequencePictureFit from '../base/SequencePictureFit'
import SequenceAssetImport, { AssetCredits } from '../base/SequenceAssetImport'
import type { BrollAsset, BrollOperation, BrollPlacement } from '../base/sequenceAssembly'
import { TimeField } from '../base/SequenceTimeFields'
import { clockText, lengthText, spanText } from '../base/sequenceTime'
import { useLiveForm } from '../base/useLiveForm'
import { useOpening } from '../base/useOpening'
import { suggestedLength, useMarker } from '../base/usePlayhead'

export default function SequenceBrollEditor({ path, items, chosen, duration, canStage }: {
  path: string; items: BrollPlacement[]
  /** The one chosen on the timeline. */
  chosen?: string; duration: number; canStage: boolean
}) {
  const catalog = `${path}/broll-assets`
  const { format, pictures } = useSequenceScreen()
  const [assets, setAssets] = useState<BrollAsset[] | null>(null)
  const [id, setId] = useState('')
  // How many new ones went from here: each begins with empty fields.
  const [made, setMade] = useState(0)
  const [assetId, setAssetId] = useState('')
  const [picture, setPicture] = useState('')
  const [followed, setFollowed] = useState<string>()
  const [size, setSize] = useState<{ width: number; height: number } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const placement = items.find(item => item.id === id)
  const form = useRef<HTMLFormElement>(null)
  // Another file asks for its own authorization, and comes in by the button.
  const placed = placement !== undefined && assetId === placement.asset.id
  const opening = useOpening(id)
  const [round, setRound] = useState(opening.round)
  const held = opening.held && placement !== undefined
  const live = useLiveForm(form, { read, on: placed && !held, about: id })
  const asset = assets?.find(item => item.id === assetId) ?? (assetId === placement?.asset.id ? placement?.asset : undefined)
  const source = asset ? `${API}${catalog}/${asset.id}/content` : ''
  const maxDuration = asset?.media.durationSeconds == null ? duration : Math.floor((asset.media.durationSeconds + .000001) * 30)

  function edit(item?: BrollPlacement) {
    setId(item?.id ?? '')
    choose(item?.asset.id ?? '', pictureKey(item?.picture))
  }
  if (chosen !== followed) {
    setFollowed(chosen)
    const item = items.find(item => item.id === chosen)
    if (item) edit(item)
  }

  if (round !== opening.round) {
    setRound(opening.round)
    if (placement) edit(placement)
  }

  function choose(next: string, chosen = '') {
    setAssetId(next)
    setPicture(chosen)
    setSize(null)
    setError('')
  }

  useEffect(() => {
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
  }, [catalog])

  function stage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canStage || !asset) return
    if (placed) { live.settle(); return }
    const confirmation = event.currentTarget.elements.namedItem('creditsConfirmed')
    if (!(confirmation instanceof HTMLInputElement) || !confirmation.checked) return
    try { void put(read()!, confirmation) } catch (reason) { setError((reason as Error).message) }
  }
  async function put(operation: BrollOperation, confirmation: HTMLInputElement) {
    setError('')
    if (!await live.keep(operation)) return
    confirmation.checked = false
    if (!placement) { setId(''); setMade(made + 1) }
  }
  /** What the fields say. The ones of a file that is there keep the authorization that it came with. */
  function read(own = form.current!): BrollOperation | null {
    if (!asset) return null
    const fields = new FormData(own)
    const startFrame = Number(fields.get('startFrame'))
    const endFrame = Number(fields.get('endFrame'))
    if (endFrame <= startFrame || endFrame - startFrame > maxDuration) throw new Error('Escolha um fim depois do começo, sem passar da duração do arquivo.')
    // Kept as it was saved when nobody changed it: the API takes a fill with a background, which has no option of its own here.
    const chosen = picture && picture === pictureKey(placement?.picture) ? placement?.picture : pictures.find(item => item.key === picture)?.value
    return { op: 'put-broll', id: placement?.id ?? crypto.randomUUID(), assetId: asset.id, startFrame, endFrame, creditsConfirmed: true, ...(chosen && { picture: chosen }) }
  }

  return <div className="sequence-broll">
    {items.length > 0 && <label>Qual imagem
      <select value={placement?.id ?? ''} onChange={event => edit(items.find(item => item.id === event.target.value))}>
        <option value="">Uma nova</option>
        {items.map(item => <option key={item.id} value={item.id}>{item.asset.credit.title} · {spanText(item.startFrame, item.endFrame)}</option>)}
      </select>
    </label>}
    {id && !placement && <p role="alert">A imagem que você estava mudando saiu da montagem. O que está escrito aqui entra como uma nova.</p>}
    {loading && <p role="status">Carregando os arquivos do projeto…</p>}
    <form ref={form} className="sequence-form" onSubmit={stage}>
      <fieldset disabled={!canStage || held || duration === 0}>
        <label>Arquivo
          <select value={asset?.id ?? ''} onChange={event => choose(event.target.value)} required>
            <option value="">Escolha um arquivo</option>
            {asset && !assets?.some(item => item.id === asset.id) && <option value={asset.id}>{asset.credit.title}</option>}
            {assets?.map(item => <option key={item.id} value={item.id}>{item.credit.title} · {item.credit.creator}</option>)}
          </select>
        </label>
        <PlacementTimes key={id ? `${id} ${round}` : `nova ${made}`} placement={placement} duration={duration} most={maxDuration} />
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
          {asset.media.extension === 'mp4' && <p>Este vídeo dá para até {lengthText(maxDuration)}. O som dele não entra.</p>}
          {!placed && <label className="assembly-check" key={asset.id}><input type="checkbox" name="creditsConfirmed" required />
            Confirmei a autorização e os créditos deste arquivo
          </label>}
        </>}
        <div className="assembly-actions">
          {!placed && <button type="submit" className="primary" disabled={!asset}>{placement ? 'Trocar' : 'Cobrir a imagem'}</button>}
          {placement && <button type="button" className="secondary" onClick={() => {
            void live.keep({ op: 'delete-broll', id: placement.id })
            setId('')
          }}>Tirar esta imagem</button>}
        </div>
        {placed && <p className="form-live">Muda no vídeo na hora e já fica gravado. «Desfazer» volta.</p>}
      </fieldset>
    </form>
    <SequenceAssetImport<BrollAsset> catalog={catalog} fileLabel="Imagem ou vídeo" titleLabel="Nome do arquivo" accept=".jpg,.jpeg,.png,.webp,.mp4"
      onImported={result => { setAssets(previous => [...(previous ?? []).filter(item => item.id !== result.id), result]); choose(result.id) }} />
    {(error || live.problem) && <Problem>{error || live.problem}</Problem>}
  </div>
}

/** For a new one, 3 s from where the video is, or what the file has. */
function PlacementTimes({ placement, duration, most }: { placement?: BrollPlacement; duration: number; most: number }) {
  const [typed, setTyped] = useState(false)
  // Of one that was taken away, the times stay for the new one that the fields can still make.
  const [last, setLast] = useState(placement)
  if (placement && placement !== last) setLast(placement)
  const marker = useMarker(0, duration - 1, 0, typed)
  const mine = () => setTyped(true)
  return <div className="assembly-pair">
    <TimeField follows label="Aparece em" name="startFrame" max={Math.max(0, duration - 1)} initial={last?.startFrame ?? marker} from={0} onFrames={mine} />
    <TimeField follows label="Some em" name="endFrame" min={1} max={duration} initial={last?.endFrame ?? Math.min(duration, marker + Math.min(suggestedLength, most))} from={0} onFrames={mine} />
  </div>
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

  return <section className="sequence-zoom-preview assembly-fields" aria-label="A imagem entrando e saindo">
    <h3>A imagem entrando e saindo</h3>
    {items.length > 1 && <label>Qual imagem<select value={chosen} disabled={busy} onChange={event => {
      setChosen(event.target.value); setImage(''); setFailure('')
    }}>
      {items.map(item => <option key={item.id} value={item.id}>{item.asset.credit.title} · {clockText(item.startFrame)}</option>)}
    </select></label>}
    {!image && <div className="assembly-actions">
      <button type="button" className="secondary" disabled={busy} onClick={() => void render()}>Ver as imagens</button>
      {busy && <button type="button" className="secondary" onClick={() => pending.current?.abort()}>Cancelar</button>}
    </div>}
    {busy && <p role="status">Preparando as imagens…</p>}
    {failure && <p role="alert">{failure}</p>}
    {image && <figure style={{ maxWidth: boardWidth(format, frames.length) }}>
      <img src={image} alt={`O vídeo em ${frames.map(clockText).join('; ')}, da esquerda para a direita`} />
      <figcaption style={{ gridTemplateColumns: `repeat(${frames.length}, minmax(0, 1fr))` }}>
        {frames.map(frame => <span key={frame}>{clockText(frame)} · {frame < item.startFrame ? 'Antes' : frame >= item.endFrame ? 'Depois' : 'Durante'}</span>)}
      </figcaption>
    </figure>}
  </section>
}
