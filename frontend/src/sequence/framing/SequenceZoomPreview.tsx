import { useEffect, useRef, useState } from 'react'
import { requestResponse } from '../../shared/projectMedia'
import { boardWidth } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import type { ZoomPreview } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime'

export default function SequenceZoomPreview({ path, body, previews }: {
  path: string; body: string; previews: ZoomPreview[]
}) {
  const { format } = useSequenceScreen()
  const [operationIndex, setOperationIndex] = useState(previews[0]?.operationIndex ?? -1)
  const [image, setImage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const selected = previews.find(preview => preview.operationIndex === operationIndex)
  const frames = selected ? [
    { name: 'Antes', frame: selected.frames.before },
    { name: 'Durante', frame: selected.frames.during },
    { name: 'Depois', frame: selected.frames.after },
  ] : []
  const available = frames.filter(sample => sample.frame !== null)

  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => () => { if (image) URL.revokeObjectURL(image) }, [image])

  async function render() {
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    try {
      const response = await requestResponse(`${path}/operations/preview/zoom/${operationIndex}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal: controller.signal,
      })
      const png = await response.blob()
      if (!controller.signal.aborted) setImage(URL.createObjectURL(png))
    } catch (reason) { if (!controller.signal.aborted) setError((reason as Error).message) }
    finally {
      if (pending.current === controller) { setBusy(false); pending.current = null }
    }
  }

  return <section className="sequence-zoom-preview assembly-fields" aria-label="O zoom em três momentos">
    <h3>O zoom em três momentos</h3>
    {!selected ? <p>As mudanças seguintes tiraram este zoom do vídeo.</p> : <>
      {previews.length > 1 && <label>Qual zoom<select value={operationIndex} disabled={busy} onChange={event => {
        setOperationIndex(Number(event.target.value)); setImage(''); setError('')
      }}>
        {previews.map(preview => <option key={preview.operationIndex} value={preview.operationIndex}>Mudança {preview.operationIndex + 1}</option>)}
      </select></label>}
      {!image && <div className="assembly-actions">
        <button type="button" className="secondary" disabled={busy} onClick={() => void render()}>Ver as imagens do zoom</button>
        {busy && <button type="button" className="secondary" onClick={() => pending.current?.abort()}>Cancelar</button>}
      </div>}
      {busy && <p role="status">Preparando as imagens…</p>}
      {error && <p role="alert">{error}</p>}
      {image && <figure style={{ maxWidth: boardWidth(format, available.length) }}>
        <img src={image} alt={available.map(sample => `${sample.name}, ${clockText(sample.frame!)}`).join('. ')} />
        <figcaption style={{ gridTemplateColumns: `repeat(${available.length}, minmax(0, 1fr))` }}>
          {available.map(sample => <span key={sample.name}>{sample.name} · {clockText(sample.frame!)}</span>)}
        </figcaption>
      </figure>}
      {frames.filter(sample => sample.frame === null).map(sample => <p key={sample.name}>{sample.name}: não há imagem neste trecho.</p>)}
      {image && <a href={image} target="_blank" rel="noreferrer">Abrir em tamanho grande</a>}
    </>}
  </section>
}
