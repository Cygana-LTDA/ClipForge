import { useEffect, useRef, useState } from 'react'
import type { FrameFormat } from '../shared/frameFormats'
import { animationApi, errorText, isAbort } from './animationApi'
import { sizeLabel } from './documentFormat'

/**
 * Parity check (docs/index.html#animacao-principios): the backend renders the PNG of a
 * frame with the real renderer (headless-shell, same bundle) and the Studio
 * shows it next to, or over, the Player at the same frame.
 *
 * "Diferença" uses `mix-blend-mode: difference` on the PNG drawn over the
 * Player: identical pixels turn black, so any light area is a divergence.
 * Capturing the Player's DOM into a canvas for a numeric diff is not done: it
 * would need re-rendering the DOM outside the browser compositor, which is
 * itself a source of differences.
 */

export type ParityMode = 'side' | 'overlay' | 'difference'

export type ParityShot = { revisionId: string; frame: number; url: string }

type Props = {
  format: FrameFormat
  projectId: string
  revisionId: string | null
  revisionNumber: number | null
  frame: number
  /** Why the comparison cannot run now (unsaved edits, no revision…). */
  blockedReason: string | null
  shot: ParityShot | null
  onShot: (shot: ParityShot | null) => void
  mode: ParityMode
  onMode: (mode: ParityMode) => void
  opacity: number
  onOpacity: (opacity: number) => void
  onSeek: (frame: number) => void
}

export default function ParityCheck({ format, projectId, revisionId, revisionNumber, frame, blockedReason, shot, onShot, mode, onMode, opacity, onOpacity, onSeek }: Props) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const controller = useRef<AbortController | null>(null)

  useEffect(() => () => controller.current?.abort(), [])
  // Object URLs are released when the shot is replaced or the panel unmounts.
  useEffect(() => () => { if (shot) URL.revokeObjectURL(shot.url) }, [shot])

  async function capture() {
    if (!revisionId) return
    controller.current?.abort()
    const request = new AbortController()
    controller.current = request
    setLoading(true); setError('')
    try {
      const blob = await animationApi.frame(projectId, revisionId, frame, request.signal)
      onShot({ revisionId, frame, url: URL.createObjectURL(blob) })
    } catch (err) {
      if (!isAbort(err)) setError(errorText(err))
    } finally {
      if (controller.current === request) { setLoading(false); controller.current = null }
    }
  }

  const stale = shot && (shot.revisionId !== revisionId || !!blockedReason)
  return <section className="animation-panel" aria-labelledby="animation-parity-title">
    <h2 id="animation-parity-title">Paridade com o render</h2>
    <p className="animation-muted">Pede ao backend o PNG {sizeLabel(format)} do quadro atual{revisionNumber ? ' da revisão ' + revisionNumber : ''} e compara com o Player.</p>
    {blockedReason && <p className="animation-note">{blockedReason}</p>}
    <div className="animation-row">
      <button type="button" className="animation-primary" disabled={!!blockedReason || !revisionId || loading} onClick={() => void capture()}>
        {loading ? 'Renderizando o quadro ' + frame + '…' : 'Comparar o quadro ' + frame}
      </button>
      {loading && <button type="button" onClick={() => controller.current?.abort()}>Cancelar</button>}
      {shot && <button type="button" onClick={() => onShot(null)}>Fechar comparação</button>}
    </div>
    {loading && <p role="status" className="animation-muted">O backend abre um navegador por vez; o primeiro quadro pode levar alguns segundos.</p>}
    {error && <p role="alert" className="animation-error">{error}</p>}
    {shot && <>
      {stale && <p className="animation-note">O PNG é de outra revisão ou o documento mudou depois da captura: compare de novo.</p>}
      {shot.frame !== frame && <p className="animation-note">O PNG é do quadro {shot.frame}; o Player está no {frame}. <button type="button" className="animation-link" onClick={() => onSeek(shot.frame)}>Voltar ao quadro {shot.frame}</button></p>}
      <div className="animation-segmented" role="radiogroup" aria-label="Modo de comparação">
        {([['side', 'Lado a lado'], ['overlay', 'Sobrepor'], ['difference', 'Diferença']] as const).map(([value, label]) =>
          <label key={value}><input type="radio" name="animation-parity-mode" checked={mode === value} onChange={() => onMode(value)} /> {label}</label>)}
      </div>
      {mode === 'overlay' && <label className="animation-inline">Opacidade do PNG
        <input type="range" min={0} max={1} step={0.05} value={opacity} onChange={event => onOpacity(Number(event.target.value))} />
      </label>}
      {mode === 'difference' && <p className="animation-muted">Preto = igual. Áreas claras mostram onde o Player e o render divergem (antialiasing de borda costuma aparecer como contorno fraco).</p>}
    </>}
  </section>
}

/** The PNG drawn over the Player stage (overlay and difference modes). */
export function ParityOverlay({ shot, mode, opacity }: { shot: ParityShot; mode: ParityMode; opacity: number }) {
  if (mode === 'side') return null
  return <img className="animation-parity-overlay" src={shot.url} alt="" aria-hidden="true"
    style={mode === 'difference' ? { mixBlendMode: 'difference', opacity: 1 } : { opacity }} />
}
