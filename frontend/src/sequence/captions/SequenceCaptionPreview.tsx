import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { requestResponse } from '../../shared/projectMedia'
import type { CaptionPreview } from '../base/sequenceAssembly'
import { SecondsInput } from '../base/SequenceTimeFields'
import { clockText } from '../base/sequenceTime'
import { useSequenceScreen } from '../base/useSequenceScreen'

type Preview = CaptionPreview & { hintedFrame?: number }
function preferredFrame(sample?: Preview) {
  if (!sample) return ''
  const { startFrame, endFrame, hintedFrame } = sample
  return String(hintedFrame !== undefined && hintedFrame >= startFrame && hintedFrame < endFrame
    ? hintedFrame : startFrame + Math.floor((endFrame - startFrame) / 2))
}

export default function SequenceCaptionPreview({ path, body, previews }: { path: string; body: string; previews: Preview[] }) {
  const { format } = useSequenceScreen()
  const [index, setIndex] = useState(previews[0]?.operationIndex ?? -1)
  const [frame, setFrame] = useState(() => preferredFrame(previews[0]))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [image, setImage] = useState<{ url: string; frame: string } | null>(null)
  const pending = useRef<AbortController | null>(null)
  const selected = previews.find(sample => sample.operationIndex === index)
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => () => { if (image) URL.revokeObjectURL(image.url) }, [image])

  async function render(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    setImage(null)
    try {
      const response = await requestResponse(path + '/operations/preview/caption/' + index + '?frame=' + frame, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body, signal: controller.signal,
      })
      const png = await response.blob()
      if (!controller.signal.aborted) setImage({ url: URL.createObjectURL(png), frame })
    } catch (reason) { if (!controller.signal.aborted) setError((reason as Error).message) }
    finally {
      if (pending.current === controller && !controller.signal.aborted) setBusy(false)
      if (pending.current === controller) pending.current = null
    }
  }

  return <section className="sequence-zoom-preview sequence-caption-preview assembly-fields" data-format={format.name} aria-label="A legenda antes e depois">
    <h3>A legenda antes e depois</h3>
    {selected ? <>
      <form className="assembly-fields" onSubmit={event => void render(event)}>
        {previews.length > 1 && <label>Qual mudança<select value={index} disabled={busy} onChange={event => {
          const next = Number(event.target.value)
          setIndex(next)
          setFrame(preferredFrame(previews.find(item => item.operationIndex === next)))
          setImage(null)
          setError('')
        }}>
          {previews.map(item => <option key={item.operationIndex} value={item.operationIndex}>Mudança {item.operationIndex + 1}</option>)}
        </select></label>}
        <label>Ver em (segundos)<SecondsInput frames={frame === '' ? undefined : Number(frame)} min={selected.startFrame} max={selected.endFrame - 1}
          disabled={busy} onFrames={next => { setFrame(next === undefined ? '' : String(next)); setImage(null) }} /></label>
        <div className="assembly-actions">
          <button type="submit" className="secondary" disabled={busy}>Ver antes e depois</button>
          {busy && <button type="button" className="secondary" onClick={() => {
            pending.current?.abort()
            pending.current = null
            setBusy(false)
          }}>Cancelar</button>}
        </div>
      </form>
      {busy && <p role="status">Preparando as duas imagens…</p>}
      {error && <p role="alert">{error}</p>}
      {image && <figure>
        <img src={image.url} alt={'Legenda antes à esquerda e depois à direita, em ' + clockText(Number(image.frame))} />
        <figcaption className="assembly-pair"><span>Antes · {clockText(Number(image.frame))}</span><span>Depois · {clockText(Number(image.frame))}</span></figcaption>
      </figure>}
      {image && <a href={image.url} target="_blank" rel="noreferrer">Abrir em tamanho grande</a>}
    </> : <p>Esta legenda não aparece no mesmo momento das duas versões, então não há o que comparar.</p>}
  </section>
}
