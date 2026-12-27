import type { FrameFormatName } from '../../shared/frameFormats'

export const reviewModes = {
  frame: 'Quadro',
  segment: 'Trecho em vídeo',
  board: 'Prancha',
  audio: 'Áudio',
  'voice-comparison': 'Tratamento de voz (A/B)',
  'audio-recovery': 'Redução de ruído (A/B)',
  'audio-level': 'Nível de áudio do MP4',
  'pause-cut': 'Encurtamento de pausa (A/B)',
  comparison: 'Comparação lado a lado',
  qc: 'Controle de qualidade',
  'text-legibility': 'Legibilidade de legendas',
  reframing: 'Reenquadramento assistido 9:16',
  perception: 'Percepção assistida',
  export: 'Exportação MP4',
  'color-source': 'Vídeo leve para o painel Cor',
  'mask-follow': 'Seguir o rosto, para o painel Cor',
  'person-mask': 'Recorte da pessoa, para o painel Cor',
} as const

export type ReviewMode = keyof typeof reviewModes

/** The name of a mode, with the shape of the screen where the name says it. */
export const reviewModeName = (mode: ReviewMode, format: FrameFormatName) =>
  mode === 'reframing' && format === 'horizontal' ? 'Reenquadramento assistido 16:9' : reviewModes[mode]
export type ReviewStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
export type ReviewJob = {
  id: string; status: ReviewStatus; progress: number
  error?: string; reused: boolean; cacheStatus?: string
  spec: { mode: ReviewMode; startFrame: number; endFrame: number; frames: number[]; trackId?: string; itemId?: string; referenceRevisionId?: string
    audioLevel?: { exportJobId: string; adjustment: 'measure' | 'gain' | 'normalize' }
    pause?: { perceptionJobId: string; alertId: string; marginFrames: number } }
  result?: { signature: string; artifact: { name: string; sha256: string; contentType: string } }
}

export const reviewStatuses: Record<ReviewStatus, string> = {
  queued: 'Na fila', running: 'Processando', completed: 'Concluído', failed: 'Falhou', cancelled: 'Cancelado',
}

export const reviewIsActive = (job: Pick<ReviewJob, 'status'>) => job.status === 'queued' || job.status === 'running'
export const jsonPost = (body: object): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
})

export function reviewStatusText(status: ReviewStatus, progress: number, cacheStatus?: string | null) {
  return [reviewStatuses[status], reviewIsActive({ status }) ? progress + '%' : null,
    cacheStatus === 'reused' ? 'Cache reutilizado' : cacheStatus === 'recovered' ? 'Resultado recuperado' : null]
    .filter(Boolean).join(' · ')
}
