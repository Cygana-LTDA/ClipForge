import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import JobWaitReason from '../../shared/JobWaitReason'
import { requestResponse } from '../../shared/projectMedia'
import { boardWidth } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { animationApi, apiRoot, errorText, isAbort } from '../../animation/animationApi'
import type { AnimationProject, AnimationRevision, RenderStatus } from '../../animation/animationApi'
import type { GraphicsItem, GraphicsOperation } from '../base/sequenceAssembly'

/**
 * Graphics track of the sequence (clipforge.sequence-document v5, docs/index.html#animacao-overlay): picks a saved
 * animation revision and a frame range, asks the local API for its overlay (render profile `overlay`, RGBA MOV, no
 * audio) and stages `put-graphics` / `delete-graphics` in the assembly batch. The overlay job must be completed
 * before the item is accepted: the API pins its hash in the sequence document, so preview and export read the same
 * file. Rendering, progress and cancellation stay visible here; only the local API is called.
 */

type OverlayStatus = Omit<RenderStatus, 'profile'> & { profile: string; overlay?: { startFrame: number; endFrame: number } }

const terminal = (status: string) => status === 'completed' || status === 'failed' || status === 'cancelled'
const stageLabels: Record<string, string> = {
  preparing: 'preparando', capture: 'capturando quadros com alpha', pack: 'montando o MOV', probing: 'conferindo o MOV',
}

async function startOverlay(project: string, revision: string, startFrame: number, endFrame: number) {
  const response = await fetch(`${apiRoot}/animation/projects/${project}/revisions/${revision}/renders`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ profile: 'overlay', startFrame, endFrame }),
  }).catch(() => { throw new Error('A API local não respondeu. Inicie o ClipForge (scripts/start.ps1).') })
  const body = await response.json().catch(() => ({})) as OverlayStatus & {
    code?: string; error?: string; issues?: { code: string; path: string; message: string }[]
  }
  if (!response.ok) {
    const issues = body.issues?.map(issue => `${issue.code} em ${issue.path || '/'}: ${issue.message}`).join(' ')
    throw new Error(`${body.code ?? `http.${response.status}`}: ${body.error ?? 'Falha ao pedir o overlay.'}${issues ? ` ${issues}` : ''}`)
  }
  return body
}

export default function SequenceGraphicsEditor({ items, duration, canStage, onStage }: {
  items: GraphicsItem[]; duration: number; canStage: boolean; onStage: (operation: GraphicsOperation) => void
}) {
  const [open, setOpen] = useState(false)
  const [projects, setProjects] = useState<AnimationProject[] | null>(null)
  const [projectId, setProjectId] = useState('')
  const [revisions, setRevisions] = useState<AnimationRevision[] | null>(null)
  const [revisionId, setRevisionId] = useState('')
  const [itemId, setItemId] = useState('')
  const [range, setRange] = useState({ from: 0, to: 30 })
  const [job, setJob] = useState<OverlayStatus | null>(null)
  const [busy, setBusy] = useState<'' | 'catalog' | 'start' | 'cancel'>('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const follow = useRef<AbortController | null>(null)
  const item = items.find(entry => entry.id === itemId)
  const revision = revisions?.find(entry => entry.id === revisionId)
  const ready = job?.job.status === 'completed' && job.revisionId === revisionId &&
    job.overlay?.startFrame === range.from && job.overlay?.endFrame === range.to
  const running = job !== null && !terminal(job.job.status)

  useEffect(() => {
    if (!open) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      setBusy('catalog')
      void animationApi.projects(controller.signal)
        .then(result => { setProjects(result); setError('') })
        .catch(reason => { if (!isAbort(reason)) setError(errorText(reason)) })
        .finally(() => { if (!controller.signal.aborted) setBusy('') })
    }, 0)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [open])

  useEffect(() => {
    if (!projectId) return
    const controller = new AbortController()
    void animationApi.project(projectId, controller.signal)
      .then(detail => setRevisions(detail.revisions))
      .catch(reason => { if (!isAbort(reason)) setError(errorText(reason)) })
    return () => controller.abort()
  }, [projectId])

  useEffect(() => () => follow.current?.abort(), [])

  // Follows the overlay job like the Studio's render panel: long poll while queued, one read per second while it runs.
  async function track(first: OverlayStatus) {
    follow.current?.abort()
    const controller = new AbortController()
    follow.current = controller
    let current = first
    setJob(current)
    try {
      while (!terminal(current.job.status)) {
        if (current.job.status === 'queued') current = await animationApi.waitRender(current.job.id, controller.signal) as OverlayStatus
        else {
          await new Promise<void>((resolve, reject) => {
            const timer = window.setTimeout(resolve, 1000)
            controller.signal.addEventListener('abort', () => { window.clearTimeout(timer); reject(new DOMException('aborted', 'AbortError')) },
              { once: true })
          })
          current = await animationApi.render(current.job.id, controller.signal) as OverlayStatus
        }
        if (controller.signal.aborted) return
        setJob(current)
      }
      if (current.job.status === 'completed') setNotice('Overlay pronto. Adicione o gráfico ao lote e simule para ver as bordas.')
    } catch (reason) {
      if (!isAbort(reason)) setError(errorText(reason))
    }
  }

  async function render() {
    if (!projectId || !revisionId) return
    setBusy('start'); setError(''); setNotice('')
    try {
      await track(await startOverlay(projectId, revisionId, range.from, range.to))
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setBusy('')
    }
  }

  async function cancel() {
    if (!job) return
    setBusy('cancel')
    try {
      follow.current?.abort()
      setJob(await animationApi.cancelRender(job.job.id) as OverlayStatus)
      setNotice('Overlay cancelado; os parciais foram apagados.')
    } catch (reason) {
      setError(errorText(reason))
    } finally {
      setBusy('')
    }
  }

  function choose(id: string) {
    const chosen = items.find(entry => entry.id === id)
    setItemId(chosen?.id ?? '')
    setJob(null); setError(''); setNotice('')
    if (!chosen) return
    setProjectId(chosen.animationProjectId)
    setRevisionId(chosen.animationRevisionId)
    setRange({ from: chosen.fromFrame, to: chosen.toFrame })
  }

  function stage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canStage || !ready) return
    const fields = new FormData(event.currentTarget)
    const startFrame = Number(fields.get('startFrame'))
    const opacity = Number(fields.get('opacity')) / 100
    if (startFrame < 0 || startFrame + range.to - range.from > duration) {
      setError('O gráfico precisa caber inteiro na sequência: escolha um quadro inicial menor.')
      return
    }
    setError('')
    setNotice('Gráfico adicionado ao lote. Simule para conferir as bordas.')
    onStage({
      op: 'put-graphics', id: item?.id ?? crypto.randomUUID(), animationProjectId: projectId, animationRevisionId: revisionId,
      fromFrame: range.from, toFrame: range.to, startFrame, ...(opacity < 1 && { opacity }),
    })
  }

  return <details className="finish-details sequence-graphics" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Gráficos do motor de animação (overlay)</summary>
    <p>O trecho da animação é renderizado com transparência, sem áudio, e entra acima do vídeo e do B-roll, abaixo das
      legendas. Quadros da animação e da sequência correspondem um a um, a 30 fps.</p>
    {items.length > 0 && <label>Item de gráfico
      <select value={item?.id ?? ''} onChange={event => choose(event.target.value)}>
        <option value="">Novo gráfico</option>
        {items.map(entry => <option key={entry.id} value={entry.id}>
          Animação quadros {entry.fromFrame}–{entry.toFrame} · sequência {entry.startFrame}–{entry.endFrame}</option>)}
      </select>
    </label>}
    {busy === 'catalog' && <p role="status">Carregando projetos de animação…</p>}
    <form className="sequence-form" onSubmit={stage}>
      <fieldset disabled={!canStage || duration === 0}>
        <div className="assembly-pair">
          <label>Projeto de animação
            <select value={projectId} required onChange={event => {
              setProjectId(event.target.value); setRevisions(null); setRevisionId(''); setJob(null); setError('')
            }}>
              <option value="">Selecione um projeto</option>
              {projects?.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
              {projectId && !projects?.some(project => project.id === projectId) && <option value={projectId}>Projeto {projectId.slice(0, 8)}</option>}
            </select>
          </label>
          <label>Revisão salva
            <select value={revisionId} required disabled={!revisions} onChange={event => { setRevisionId(event.target.value); setJob(null) }}>
              <option value="">Selecione uma revisão</option>
              {revisions?.map(entry => <option key={entry.id} value={entry.id}>
                Revisão {entry.number} · {entry.durationFrames} quadros</option>)}
            </select>
          </label>
        </div>
        <div className="assembly-pair">
          <label>Primeiro quadro da animação
            <input type="number" min={0} max={(revision?.durationFrames ?? 1) - 1} value={range.from} required
              onChange={event => { setRange(previous => ({ ...previous, from: Number(event.target.value) })); setJob(null) }} />
          </label>
          <label>Fim exclusivo na animação
            <input type="number" min={1} max={revision?.durationFrames ?? undefined} value={range.to} required
              onChange={event => { setRange(previous => ({ ...previous, to: Number(event.target.value) })); setJob(null) }} />
          </label>
        </div>
        <div className="assembly-actions">
          <button type="button" className="secondary" disabled={!revision || range.to <= range.from || running || busy === 'start'}
            onClick={() => void render()}>{busy === 'start' ? 'Pedindo overlay…' : 'Renderizar overlay do trecho'}</button>
          {running && <button type="button" className="secondary" disabled={busy === 'cancel'} onClick={() => void cancel()}>
            {busy === 'cancel' ? 'Cancelando…' : 'Cancelar overlay'}</button>}
        </div>
        {running && <p role="status">Overlay {job.job.status === 'queued' ? 'na fila' : stageLabels[job.job.stage ?? ''] ?? 'renderizando'}
          {' · '}<progress max={100} value={job.job.progress} aria-label="Progresso do overlay" /> {job.job.progress}%</p>}
        {job && <JobWaitReason jobId={job.job.id} status={job.job.status} />}
        {job?.job.status === 'failed' && <p role="alert">O overlay falhou: {job.failure?.code ?? ''} {job.failure?.message ?? job.job.errorMessage}</p>}
        <div className="assembly-pair" key={item?.id ?? 'new'}>
          <label>Quadro inicial na sequência
            <input type="number" min={0} max={Math.max(0, duration - 1)} name="startFrame" defaultValue={item?.startFrame ?? 0} required />
          </label>
          <label>Opacidade (%)
            <input type="number" min={1} max={100} name="opacity" defaultValue={Math.round((item?.opacity ?? 1) * 100)} required />
          </label>
        </div>
        <div className="assembly-actions">
          <button type="submit" className="secondary" disabled={!ready}>Adicionar gráfico ao lote</button>
          {item && <button type="button" className="secondary" onClick={() => {
            onStage({ op: 'delete-graphics', id: item.id })
            setNotice('Remoção do gráfico adicionada ao lote.')
          }}>Remover gráfico no lote</button>}
        </div>
        {!ready && revision && <p>Renderize o overlay deste trecho (ou reabra um já pronto) antes de adicioná-lo.</p>}
      </fieldset>
    </form>
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </details>
}

export function SequenceGraphicsPreview({ path, body, items, duration }: {
  path: string; body: string; items: GraphicsItem[]; duration: number
}) {
  const { format } = useSequenceScreen()
  const [chosen, setChosen] = useState(items[0].id)
  const [image, setImage] = useState('')
  const [failure, setFailure] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const item = items.find(entry => entry.id === chosen) ?? items[0]
  // Same frames as the API's board (SequenceOperationPreview.RenderGraphicsPreviewAsync).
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
      const response = await requestResponse(`${path}/operations/preview/graphics/${item.id}`, {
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

  return <section className="sequence-zoom-preview assembly-fields" aria-label="Quadros do gráfico">
    <h3>Quadros do gráfico sobre o vídeo</h3>
    {items.length > 1 && <label>Gráfico na prévia<select value={chosen} disabled={busy} onChange={event => {
      setChosen(event.target.value); setImage(''); setFailure('')
    }}>
      {items.map(entry => <option key={entry.id} value={entry.id}>Sequência {entry.startFrame}–{entry.endFrame}</option>)}
    </select></label>}
    {!image && <div className="assembly-actions">
      <button type="button" className="secondary" disabled={busy} onClick={() => void render()}>Gerar quadros do gráfico</button>
      {busy && <button type="button" className="secondary" onClick={() => pending.current?.abort()}>Cancelar prévia</button>}
    </div>}
    {busy && <p role="status">Compondo o overlay com o FFmpeg…</p>}
    {failure && <p role="alert">{failure}</p>}
    {image && <figure style={{ maxWidth: boardWidth(format, frames.length) }}>
      <img src={image} alt={`Gráfico nos quadros ${frames.join(', ')}, da esquerda para a direita`} />
      <figcaption style={{ gridTemplateColumns: `repeat(${frames.length}, minmax(0, 1fr))` }}>
        {frames.map(frame => <span key={frame}>{frame} · {frame < item.startFrame ? 'Antes' : frame >= item.endFrame ? 'Depois' : 'Durante'}</span>)}
      </figcaption>
    </figure>}
  </section>
}
