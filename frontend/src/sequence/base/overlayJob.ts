import { animationApi, apiRoot, followJob } from '../../animation/animationApi'
import type { RenderStatus } from '../../animation/animationApi'
import { plainReason } from '../../shared/plainReason'

/**
 * A stretch of a saved animation drawn with a transparent ground (render profile `overlay`, docs/index.html#animacao-overlay), which the server asks for
 * before the stretch goes into the sequence. The panel of the animations and the timeline ask for it here. Only the local API is called.
 */
export type OverlayStatus = Omit<RenderStatus, 'profile'> & { profile: string; overlay?: { startFrame: number; endFrame: number } }
export type Stretch = { project: string; revision: string; from: number; to: number }

const stages: Record<string, string> = {
  preparing: 'preparando', capture: 'desenhando a animação', pack: 'juntando as imagens', probing: 'conferindo o arquivo',
}
export const overlayStage = ({ job }: OverlayStatus) => job.status === 'queued' ? 'na fila' : stages[job.stage ?? ''] ?? 'preparando'
export const overlayFailure = ({ job, failure }: OverlayStatus) => `A animação falhou: ${plainReason(failure?.message ?? job.errorMessage ?? 'o ClipForge não disse por quê.')}`

/** Asks for the drawing. The same stretch asked again is the same job, and one that was already drawn answers at once. */
export async function startOverlay({ project, revision, from, to }: Stretch) {
  const response = await fetch(`${apiRoot}/animation/projects/${project}/revisions/${revision}/renders`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ profile: 'overlay', startFrame: from, endFrame: to }),
  }).catch(() => { throw new Error('A API local não respondeu. Inicie o ClipForge (scripts/start.ps1).') })
  const body = await response.json().catch(() => ({})) as OverlayStatus & {
    code?: string; error?: string; issues?: { code: string; path: string; message: string }[]
  }
  if (!response.ok) {
    const issues = body.issues?.map(issue => `${issue.code} em ${issue.path || '/'}: ${issue.message}`).join(' ')
    throw new Error(`${body.code ?? `http.${response.status}`}: ${body.error ?? 'Não foi possível preparar a animação.'}${issues ? ` ${issues}` : ''}`)
  }
  return body
}

export const cancelOverlay = async (job: string) => await animationApi.cancelRender(job) as OverlayStatus

/** Follows it until it ends. Giving up by `signal` leaves it going on in the server. */
export async function followOverlay(first: OverlayStatus, signal: AbortSignal, onStatus: (status: OverlayStatus) => void) {
  onStatus(first)
  return first.job.status === 'completed' ? first : await followJob(first.job.id, signal, status => { if (!signal.aborted) onStatus(status as OverlayStatus) }) as OverlayStatus
}
