import { useEffect, useState } from 'react'
import { readPreviewImage, skillPaths, verticalAdError, verticalAdPreviewUrl } from './verticalAdsApi'
import type { VerticalAdDetail } from './verticalAdsApi'

type PreviewState = { status: 'loading' } | { status: 'missing' } | { status: 'error'; message: string } | { status: 'ready'; url: string; size: number }

export default function VerticalAdPreview({ ad }: { ad: VerticalAdDetail }) {
  const [state, setState] = useState<PreviewState>({ status: 'loading' })
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let objectUrl = ''
    readPreviewImage(ad.slug, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      if (!blob) { setState({ status: 'missing' }); return }
      objectUrl = URL.createObjectURL(blob)
      setState({ status: 'ready', url: objectUrl, size: blob.size })
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setState({ status: 'error', message: verticalAdError(failure) })
    })
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [ad.slug, reload])

  return <div className="va-section">
    <div className="production-media-heading">
      <h2>Prévia de quadros</h2>
      <button type="button" className="production-button" disabled={state.status === 'loading'}
        onClick={() => { setState({ status: 'loading' }); setReload(value => value + 1) }}>Atualizar prévia</button>
    </div>
    <p className="va-note">A prancha mostra quadros amostrados do mesmo <code>edit.json</code> que gera o vídeo, para conferir enquadramento, legendas e zonas seguras antes do render completo.</p>
    {state.status === 'loading' && <p className="production-feedback" role="status">Carregando a prancha de prévia…</p>}
    {state.status === 'error' && <p className="production-feedback is-error" role="alert">{state.message}</p>}
    {state.status === 'missing' && <div className="production-empty">
      <p>Este workspace ainda não tem prancha de prévia (<code>review/preview.png</code>). Gere amostras de quadros pela Skill:</p>
      <pre className="va-command">python skills/clipforge-vertical-ad/scripts/preview.py {skillPaths(ad).edit} --work {skillPaths(ad).work} --sample 12</pre>
      <p>Use <code>--frames 12,40,…</code> para escolher quadros específicos.{!skillPaths(ad).known && ' A pasta de trabalho é build/ quando existe build/timing.js; senão, a própria pasta do anúncio.'}</p>
    </div>}
    {state.status === 'ready' && <figure className="va-preview">
      <img src={state.url} alt={`Prancha de prévia com quadros amostrados de ${ad.title}`} />
      <figcaption><a className="va-link" href={verticalAdPreviewUrl(ad.slug)} target="_blank" rel="noreferrer">Abrir em tamanho real</a>
        <span className="va-muted"> · {(state.size / 1024 / 1024).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB</span></figcaption>
    </figure>}
  </div>
}
