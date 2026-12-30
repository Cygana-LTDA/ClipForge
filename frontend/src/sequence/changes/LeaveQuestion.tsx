import { useEffect, useId, useRef } from 'react'
import type { Changes } from './useChanges'

/** Asked before what is not saved yet goes off the screen with the project, the version or the page. */
export default function LeaveQuestion({ changes, question }: { changes: Changes; question: NonNullable<Changes['question']> }) {
  const id = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const safest = useRef<HTMLButtonElement>(null)
  // The dialog gives the keyboard to its first button when it opens.
  useEffect(() => { dialog.current?.showModal(); safest.current?.focus() }, [])
  const { busy, failure } = changes
  const many = changes.list.length
  const gestures = changes.unsaved
  const total = many + gestures
  const waiting = [
    many > 0 && (many === 1 ? 'a mudança que espera' : `as ${many} mudanças que esperam`),
    // None is one that was saved while the question was coming up.
    (gestures > 0 || many === 0) && (gestures > 1 ? `os ${gestures} últimos gestos na linha do tempo` : 'o último gesto na linha do tempo'),
  ].filter(Boolean).join(' e ')
  const lost = waiting[0].toUpperCase() + waiting.slice(1)
  const one = total <= 1
  const writing = busy === 'apply'
  const title = question.overtaken ? 'Outra versão foi gravada' : many === 0 ? 'Ainda falta gravar o que você fez' : one ? 'Há 1 mudança sem gravar' : `Há ${total} mudanças sem gravar`
  const text = question.overtaken
    ? `${lost} ${one ? 'parte' : 'partem'} de uma versão que não é mais a atual e não ${one ? 'pode' : 'podem'} ser ${gestures > 0 || many === 0 ? 'gravado' : 'gravada'}${one ? '' : 's'} por cima da nova.`
    : `${lost} ${one ? 'se perde' : 'se perdem'} se você sair agora.`
  return <dialog ref={dialog} className="leave-question" aria-labelledby={`${id}-title`} aria-describedby={`${id}-text`}
    onCancel={event => { event.preventDefault(); if (!writing) question.stay() }}>
    <h2 id={`${id}-title`}>{title}</h2>
    <p id={`${id}-text`}>{text}</p>
    {many === 0 && failure && <p role="alert">{failure.message}</p>}
    {changes.prepares && <p role="status">Preparando a animação no tamanho novo…</p>}
    {(writing || busy === 'save') && <p role="status">Gravando a versão…</p>}
    <div>
      {!question.overtaken && <button type="button" className="primary" disabled={many > 0 ? !changes.applicable : busy === 'save'} onClick={() => void question.save()}>{many > 0 ? 'Aplicar' : 'Gravar e sair'}</button>}
      <button type="button" className="secondary" disabled={writing} onClick={() => question.discard()}>{question.overtaken ? 'Descartar e abrir a nova' : 'Descartar'}</button>
      <button type="button" className="secondary" ref={safest} disabled={writing} onClick={() => question.stay()}>Ficar aqui</button>
    </div>
  </dialog>
}
