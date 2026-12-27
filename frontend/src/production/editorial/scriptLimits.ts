import { frameFormat } from '../../shared/frameFormats.ts'
import type { FrameFormat } from '../../shared/frameFormats.ts'

/**
 * How long a script may be. The API decides (EnglishScriptLimits.cs) and does not publish the numbers, so this is the same
 * account over the same table of formats. Checking here spares the user from classifying hundreds of paragraphs to be refused.
 */
export function scriptLimits({ maxFrames, fps }: FrameFormat = frameFormat('horizontal')) {
  const minutes = Math.floor(maxFrames / (fps * 60))
  return { blocks: Math.max(40, minutes * 4), paragraphs: Math.max(200, minutes * 20) }
}

/** What stops a script text from being classified, or null. `blocks` has the number of paragraphs of each block. */
export function scriptTextProblem(title: string, blocks: number[], structure: 'free' | 'blocks') {
  const limits = scriptLimits()
  const paragraphs = blocks.reduce((sum, count) => sum + count, 0)
  if (blocks.length > limits.blocks) return `O texto tem ${blocks.length} blocos, e o limite é ${limits.blocks}. Junte blocos ou divida o assunto em dois vídeos.`
  if (paragraphs > limits.paragraphs)
    return `O texto tem ${paragraphs} parágrafos, e o limite é ${limits.paragraphs}. Junte frases no mesmo parágrafo ou divida o assunto em dois vídeos.`
  if (title.trim() && blocks.length && blocks.every(count => count > 0)) return null
  return structure === 'free' ? 'Preencha o título e o texto, sem deixar bloco vazio.' : 'Preencha o título e os quatro blocos.'
}
