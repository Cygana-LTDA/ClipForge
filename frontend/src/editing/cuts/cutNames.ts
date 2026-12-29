import type { CaptionStyle } from '../../shared/projectMedia'

export const captionStyles: Record<CaptionStyle, string> = {
  karaoke: 'Karaoke', minimal: 'Minimalista', tiktok: 'TikTok', gaming: 'Gaming', mrbeast: 'MrBeast', clean: 'Clean', custom: 'Personalizado',
}
export const clipStatuses: Record<string, string> = {
  draft: 'Rascunho', queued: 'Na fila', rendering: 'Renderizando', completed: 'Pronto', failed: 'Falhou', cancelled: 'Cancelado',
}
export const clipCount = (count: number) => count + (count === 1 ? ' corte' : ' cortes')
