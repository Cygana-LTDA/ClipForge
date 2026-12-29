export const reviewModes = {
  frame: 'Um instante',
  segment: 'Pedaço do vídeo',
  board: 'Vários instantes',
  audio: 'Som',
  'voice-comparison': 'Voz: antes e depois',
  'audio-recovery': 'Menos ruído: escuta',
  'audio-level': 'Volume do vídeo pronto',
  'pause-cut': 'Pausa mais curta',
  comparison: 'Comparação',
  qc: 'Procura de defeitos',
  'text-legibility': 'Dá para ler?',
  reframing: 'Seguir a pessoa',
  perception: 'Pausas e mudanças de cena',
  export: 'Vídeo exportado',
  'color-source': 'Vídeo leve para o painel Cor',
  'mask-follow': 'Seguir o rosto, para o painel Cor',
  'person-mask': 'Recorte da pessoa, para o painel Cor',
} as const

export type ReviewMode = keyof typeof reviewModes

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
    cacheStatus === 'reused' ? 'Já estava pronto' : cacheStatus === 'recovered' ? 'Resultado recuperado' : null]
    .filter(Boolean).join(' · ')
}

/**
 * Why the saved version is not all that the screen shows. What comes out of the saved one (a video, a check, a package) would come out
 * without it. `waits`: it ends by itself in a moment.
 */
export type Hold = { why: string; waits: boolean } | null
