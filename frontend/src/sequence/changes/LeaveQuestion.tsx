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
  const waiting = many === 1 ? 'A mudança que espera' : `As ${many} mudanças que esperam`
  const writing = busy === 'apply'
  const title = question.overtaken ? 'Outra versão foi gravada' : many === 0 ? 'Ainda falta gravar o que você fez' : many === 1 ? 'Há 1 mudança sem gravar' : `Há ${many} mudanças sem gravar`
  const text = question.overtaken
    ? many === 0 ? 'O que você acabou de fazer parte de uma versão que não é mais a atual e não pode ser gravado por cima da nova.'
      : `${waiting} ${many === 1 ? 'parte' : 'partem'} de uma versão que não é mais a atual e não ${many === 1 ? 'pode' : 'podem'} ser ${many === 1 ? 'gravada' : 'gravadas'} por cima da nova.`
    : many === 0 ? 'O último gesto na linha do tempo se perde se você sair agora.' : `${waiting} ${many === 1 ? 'se perde' : 'se perdem'} se você sair agora.`
  return <dialog ref={dialog} className="leave-question" aria-labelledby={`${id}-title`} aria-describedby={`${id}-text`}
    onCancel={event => { event.preventDefault(); if (!writing) question.stay() }}>
    <h2 id={`${id}-title`}>{title}</h2>
    <p id={`${id}-text`}>{text}</p>
    {many === 0 && failure && <p role="alert">{failure.message}</p>}
    {(writing || busy === 'save') && <p role="status">Gravando a versão…</p>}
    <div>
      {!question.overtaken && <button type="button" className="primary" disabled={many > 0 ? !changes.applicable : busy === 'save'} onClick={() => void question.save()}>{many > 0 ? 'Aplicar' : 'Gravar e sair'}</button>}
      <button type="button" className="secondary" disabled={writing} onClick={() => question.discard()}>{question.overtaken ? 'Descartar e abrir a nova' : 'Descartar'}</button>
      <button type="button" className="secondary" ref={safest} disabled={writing} onClick={() => question.stay()}>Ficar aqui</button>
    </div>
  </dialog>
}
