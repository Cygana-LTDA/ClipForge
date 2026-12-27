import type { Operation, SequenceDocument } from '../base/sequenceAssembly'

/** How the transparency is drawn (docs/index.html#transparencia-rapida). `none` follows the project, or keeps what it always was. */
export type FadeChoice = 'none' | 'exact' | 'fast'
export type FadeOperation = { op: 'fast-fade'; segmentId: string | null; fast: boolean | null }

export const fadeNames: Record<Exclude<FadeChoice, 'none'>, string> = { exact: 'exata', fast: 'rápida' }

/** An empty segment is the whole project. */
export function currentFade(document: SequenceDocument, segmentId: string): FadeChoice {
  const assembly = document.assembly
  const fast = segmentId ? assembly?.segments.find(entry => entry.input.id === segmentId)?.fastFade : assembly?.fastFade
  return fast === undefined ? 'none' : fast ? 'fast' : 'exact'
}

export function readFade(data: FormData): FadeOperation {
  const choice = data.get('fadeChoice')
  return { op: 'fast-fade', segmentId: String(data.get('fadeSegment') ?? '') || null, fast: choice === 'fast' ? true : choice === 'exact' ? false : null }
}

export const fadeNote = (operation: Operation) => operation.op !== 'fast-fade' ? ''
  : ` · ${operation.fast === null ? 'sem escolha' : fadeNames[operation.fast ? 'fast' : 'exact']}${operation.segmentId ? '' : ' · projeto inteiro'}`
