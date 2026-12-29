import { useEffect, useId, useRef } from 'react'
import type { Changes } from './useChanges'

/** Asked before the changes that wait go off the screen with the project, the version or the page. */
export default function LeaveQuestion({ changes, question }: { changes: Changes; question: NonNullable<Changes['question']> }) {
  const id = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const safest = useRef<HTMLButtonElement>(null)
  // The dialog gives the keyboard to its first button when it opens.
  useEffect(() => { dialog.current?.showModal(); safest.current?.focus() }, [])
  const { busy } = changes
  const many = changes.list.length
  const waiting = many === 1 ? 'A mudança que espera' : `As ${many} mudanças que esperam`
  return <dialog ref={dialog} className="leave-question" aria-labelledby={`${id}-title`} aria-describedby={`${id}-text`}
    onCancel={event => { event.preventDefault(); if (busy !== 'apply') question.stay() }}>
    <h2 id={`${id}-title`}>{question.overtaken ? 'Outra versão foi gravada' : many === 1 ? 'Há 1 mudança sem gravar' : `Há ${many} mudanças sem gravar`}</h2>
    <p id={`${id}-text`}>{question.overtaken
      ? `${waiting} ${many === 1 ? 'parte' : 'partem'} de uma versão que não é mais a atual e não ${many === 1 ? 'pode' : 'podem'} ser ${many === 1 ? 'gravada' : 'gravadas'} por cima da nova.`
      : `${waiting} ${many === 1 ? 'se perde' : 'se perdem'} se você sair agora.`}</p>
    {busy === 'apply' && <p role="status">Gravando a versão…</p>}
    <div>
      {!question.overtaken && <button type="button" className="primary" disabled={!changes.ready} onClick={() => question.apply()}>Aplicar</button>}
      <button type="button" className="secondary" disabled={busy === 'apply'} onClick={() => question.discard()}>{question.overtaken ? 'Descartar e abrir a nova' : 'Descartar'}</button>
      <button type="button" className="secondary" ref={safest} disabled={busy === 'apply'} onClick={() => question.stay()}>Ficar aqui</button>
    </div>
  </dialog>
}
