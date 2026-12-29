import { readCaptionLayout, readWordCaptions } from '../captions/sequenceCaptionForms'
import type { Operation, WordRange, ZoomOperation, ZoomPreset } from '../base/sequenceAssembly'
import { isFinishing, readFinishing, readTitle } from '../base/sequenceFinishForm'
import { readFade } from '../finish/sequenceFade'

const value = (data: FormData, name: string) => String(data.get(name) ?? '')
const number = (data: FormData, name: string) => Number(value(data, name))

function readWords(data: FormData): WordRange {
  const transcriptRevisionId = value(data, 'transcriptRevisionId')
  if (!transcriptRevisionId) throw new Error('Este trecho não tem transcrição para escolher palavras.')
  if (!value(data, 'startWordIndex')) throw new Error('Toque na palavra em que começa.')
  return {
    transcriptRevisionId, contentHash: value(data, 'contentHash'),
    startWordIndex: number(data, 'startWordIndex'), endWordIndex: number(data, 'endWordIndex'),
  }
}

function readZoom(segmentId: string, data: FormData, usesWords: boolean): ZoomOperation {
  const command = {
    op: 'zoom' as const, segmentId, preset: value(data, 'zoomPreset') as ZoomPreset,
    factor: number(data, 'zoomFactor'), rampFrames: number(data, 'rampFrames'),
    region: { x: number(data, 'zoomX'), y: number(data, 'zoomY'), width: number(data, 'zoomWidth'), height: number(data, 'zoomHeight') },
    ...(value(data, 'returnFrame') && { returnFrame: number(data, 'returnFrame') }),
    ...(value(data, 'zoomCurve') && { curve: value(data, 'zoomCurve') }),
  }
  if (!usesWords) return { ...command, atFrame: number(data, 'atFrame') }
  const { transcriptRevisionId, contentHash, startWordIndex } = readWords(data)
  return { ...command, word: { transcriptRevisionId, contentHash, index: startWordIndex } }
}

/** The operation that the fields of its form say. */
export function readOperation(op: Operation['op'], segmentId: string, data: FormData, usesWords: boolean): Operation {
  if (isFinishing(op)) return readFinishing(op, segmentId, data)
  const kind = value(data, 'kind') === 'audio' ? 'audio' : 'video'
  const gap = value(data, 'gap') === 'close' ? 'close' : 'keep'
  const atFrame = number(data, 'atFrame')
  const cueId = value(data, 'cueId')
  switch (op) {
    case 'split': return { op, segmentId, newSegmentId: crypto.randomUUID(), atFrame }
    case 'trim': return usesWords ? { op, segmentId, gap, words: readWords(data) }
      : { op, segmentId, gap, fromFrame: number(data, 'fromFrame'), toFrame: number(data, 'toFrame') }
    case 'move': return { op, segmentId, atFrame }
    case 'insert': {
      const editRevisionId = value(data, 'editRevisionId')
      if (value(data, 'source') === 'cut' && !editRevisionId) throw new Error('Escolha um corte que já foi salvo.')
      return { op, newSegmentId: crypto.randomUUID(), editRevisionId: editRevisionId || null, atFrame,
        placement: value(data, 'placement') === 'ripple' ? 'ripple' : 'gap', ...(usesWords && { words: readWords(data) }) }
    }
    case 'delete': return { op, segmentId, gap }
    case 'add-track': return { op, kind, trackId: `${kind}-${crypto.randomUUID()}`, name: value(data, 'trackName').trim() }
    case 'route': return { op, segmentId, kind, trackId: value(data, 'trackId') || null }
    case 'fade': return { op, segmentId, kind, inFrames: number(data, 'inFrames'), outFrames: number(data, 'outFrames') }
    case 'captions': return { op, segmentId, enabled: value(data, 'enabled') === 'on' }
    case 'put-caption': return { op, segmentId, cueId: cueId || crypto.randomUUID(), text: value(data, 'text'),
      ...(value(data, 'editTiming') === 'on' && { fromFrame: number(data, 'fromFrame'), toFrame: number(data, 'toFrame') }) }
    case 'layout-caption': return readCaptionLayout(data, segmentId, cueId)
    case 'delete-caption': return { op, segmentId, cueId }
    case 'word-captions': return readWordCaptions(data, segmentId, usesWords)
    case 'zoom': return readZoom(segmentId, data, usesWords)
    case 'put-title': return readTitle(data)
    case 'delete-title': return { op, id: value(data, 'titleId') }
    case 'fast-fade': return readFade(data)
    case 'undo': return { op }
    default: throw new Error('Esta mudança tem o próprio painel.')
  }
}
