import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import type { Said } from './adApi'

/** The names of files, numbers and commands: out of the way, and one click from whoever takes them to the agent. */
export function Technical({ children }: { children: ReactNode }) {
  return <details className="technical"><summary>Detalhes técnicos</summary>{children}</details>
}

/** What went wrong, in plain words, with the answer as it came one click away. */
export function Trouble({ said, onAgain, onSeen }: { said: Said; onAgain?: () => void; onSeen?: () => void }) {
  return <div className="ad-trouble">
    <p role="alert">{said.text}</p>
    {onAgain && <button type="button" className="secondary" onClick={onAgain}>Tentar de novo</button>}
    {onSeen && <button type="button" className="secondary" onClick={onSeen}>Entendi</button>}
    {said.technical && <Technical><p>{said.technical}</p></Technical>}
  </div>
}

/** What something waits for from the person, or tells them after an action. */
export type Notice = Said & { error?: boolean }
export function NoticeLine({ notice }: { notice: Notice | undefined }) {
  // The buttons stay in sight while the column scrolls, so what they answered comes into sight too.
  const line = useRef<HTMLDivElement>(null)
  useEffect(() => { if (notice) line.current?.scrollIntoView({ block: 'nearest' }) }, [notice])
  if (!notice) return null
  return <div ref={line} className="ad-notice">{notice.error ? <Trouble said={notice} /> : <p role="status">{notice.text}</p>}</div>
}

/** A request that left and was not answered: the same one goes again, with the same key, or it is given up. */
export function Unanswered({ children, disabled, onAgain, onDrop }: { children: ReactNode; disabled: boolean; onAgain: () => void; onDrop: () => void }) {
  return <div className="ad-unanswered">
    <p role="status">{children}</p>
    <button type="button" className="primary" disabled={disabled} onClick={onAgain}>Enviar de novo</button>
    <button type="button" className="secondary" disabled={disabled} onClick={onDrop}>Descartar</button>
  </div>
}
