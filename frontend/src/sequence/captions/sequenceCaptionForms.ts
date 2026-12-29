/** What the forms of the captions ask for: the text and place of one, or captions made from the words of a transcript. */
import type { CaptionLayout, WordCaptions } from '../base/sequenceAssembly'

export function readCaptionLayout(data: FormData, segmentId: string, cueId: string): CaptionLayout {
  const placement = data.get('layoutPlacement')
  return {
    op: 'layout-caption', segmentId, cueId, text: String(data.get('layoutText') ?? ''),
    ...(placement === 'set' && { position: { x: Number(data.get('layoutX')), y: Number(data.get('layoutY')) } }),
    ...(placement === 'clear' && { clearPosition: true }),
  }
}

export function readWordCaptions(data: FormData, segmentId: string, range: boolean): WordCaptions {
  const transcriptRevisionId = String(data.get('transcriptRevisionId') ?? '')
  if (!transcriptRevisionId) throw new Error('Este trecho não tem transcrição para legendar.')
  if (range && !data.get('startWordIndex')) throw new Error('Toque na primeira palavra e depois na última.')
  return {
    op: 'word-captions', segmentId, transcriptRevisionId, contentHash: String(data.get('contentHash') ?? ''),
    maxWords: Number(data.get('maxWords')),
    ...(range && { startWordIndex: Number(data.get('startWordIndex')), endWordIndex: Number(data.get('endWordIndex')) }),
    ...(data.has('wordPlacement') && { position: { x: Number(data.get('wordX')), y: Number(data.get('wordY')) } }),
  }
}
