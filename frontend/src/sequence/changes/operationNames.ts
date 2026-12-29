import { voiceNote } from '../../audio/sequence/sequenceVoice'
import { musicNote } from '../../audio/sequence/sequenceMusic'
import { zoomNames } from '../base/sequenceAssembly'
import type { Operation, SequenceDocument } from '../base/sequenceAssembly'
import type { Change } from './waitingChanges'
import { clockText, lengthText, spanText } from '../base/sequenceTime'
import { fadeNote } from '../finish/sequenceFade'

export const operationNames: Record<Operation['op'], string> = {
  split: 'Dividir', trim: 'Aparar', extend: 'Esticar', move: 'Mover', insert: 'Inserir', delete: 'Apagar trecho', 'add-track': 'Nova faixa', route: 'Trocar de faixa',
  fade: 'Entrar e sair suave', captions: 'Mostrar ou esconder legendas', 'put-caption': 'Escrever legenda', 'delete-caption': 'Apagar legenda',
  'layout-caption': 'Lugar e quebra da legenda', undo: 'Desfazer', redo: 'Refazer', 'finish-video': 'Ajustar a imagem', 'finish-audio': 'Ajustar a voz',
  'finish-text': 'Ajustar título e legenda', 'mix-track': 'Volume da faixa', 'fast-fade': 'Transparência', zoom: 'Zoom', 'word-captions': 'Legendar pela fala',
  'put-broll': 'Cobrir com B-roll', 'delete-broll': 'Tirar B-roll', 'put-graphics': 'Gráfico animado', 'delete-graphics': 'Tirar gráfico',
  'put-title': 'Título', 'delete-title': 'Tirar título', 'put-music': 'Música de fundo', 'delete-music': 'Tirar a música', 'grade-sequence': 'Cor do vídeo inteiro',
}

/** A change that waits to be saved, in a few words: what it does and where. */
export function describeOperation(operation: Operation, documents: SequenceDocument[]) {
  const segmentId = 'segmentId' in operation ? operation.segmentId : null
  const at = documents.map(document => document.segments.findIndex(segment => segment.id === segmentId)).find(index => index >= 0)
  const place = at === undefined ? '' : ` · trecho ${at + 1}`
  const name = operation.op === 'zoom' ? zoomNames[operation.preset] : operationNames[operation.op]
  const when = operation.op === 'put-broll' || operation.op === 'put-title' ? ` · ${spanText(operation.startFrame, operation.endFrame)}`
    : operation.op === 'put-graphics' ? ` · ${spanText(operation.startFrame, operation.startFrame + operation.toFrame - operation.fromFrame)}`
      : 'atFrame' in operation ? ` · em ${clockText(operation.atFrame)}` : operation.op === 'trim' && 'fromFrame' in operation ? ` · fica com ${lengthText(operation.toFrame - operation.fromFrame)}`
        : operation.op === 'extend' ? ` · mais ${lengthText(operation.startFrames + operation.endFrames)}` : ''
  const what = operation.op === 'put-title' ? ` «${operation.text}»` : operation.op === 'word-captions' ? ` · até ${operation.maxWords} palavra${operation.maxWords === 1 ? '' : 's'} por vez` : ''
  return name + what + place + when + voiceNote(operation) + musicNote(operation) + fadeNote(operation)
}

export const describeChange = ({ name, steps }: Change, documents: SequenceDocument[]) => name ?? describeOperation(steps[0], documents)

/** How a version is called when nobody gave it a name: what was done, and to what. */
const givenHere = /^(Dividir|Aparar|Esticar|Apagar|Mover)\b.* · /
const isGivenHere = (name: string) => givenHere.test(name) || [...Object.values(operationNames), ...Object.values(zoomNames)].some(start => name === start || name.startsWith(`${start} · `) || name.startsWith(`${start} «`))
/**
 * The name of a version made by these changes. The one that the person gave to the version before stays; one that only said which gesture had
 * made it would be about something else. The API takes 120 letters.
 */
export function nameOfChanges(changes: Change[], document: SequenceDocument, before?: string) {
  if (before && !isGivenHere(before)) return before
  const more = changes.length > 1 ? ` e mais ${changes.length - 1}` : ''
  return describeChange(changes[0], [document]).slice(0, 120 - more.length) + more
}
