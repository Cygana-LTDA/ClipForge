import { useEffect, useRef, useState } from 'react'
import { findTools } from './tools'
import type { Tool } from './tools'
import { ToolCards } from './ToolCard'
import { showToolExamples, useToolExamples } from './toolExamples'

/** «O que dá para fazer?»: every tool of Edição, found by any word about it. */
export default function ToolSearch({ among, hint = 'Escreva legenda, zoom, música…', unavailable, onOpen, onClose }: {
  /** The tools of what is open, when it is not a project. */
  among?: readonly Tool[]; hint?: string
  unavailable: (tool: Tool) => string | undefined; onOpen: (tool: Tool) => void; onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [typed, setTyped] = useState('')
  const examples = useToolExamples()
  const found = findTools(typed, among).filter(tool => !('act' in tool.opens && tool.opens.act === 'search'))
  const first = found.find(tool => !unavailable(tool))
  useEffect(() => { dialog.current?.showModal() }, [])

  return <dialog ref={dialog} className="tool-search" aria-labelledby="tool-search-title" onClose={onClose}
    onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close() }}>
    <header>
      <h2 id="tool-search-title">O que dá para fazer?</h2>
      <input type="search" value={typed} placeholder={hint} aria-label="Procurar uma ferramenta" autoFocus onChange={event => setTyped(event.target.value)}
        onKeyDown={event => {
          // The browser would only clear the words, and a second Esc would close.
          if (event.key === 'Escape') { event.preventDefault(); dialog.current?.close(); return }
          if (event.key !== 'Enter' || !typed.trim() || !first) return
          event.preventDefault()
          onOpen(first)
        }} />
      <label><input type="checkbox" checked={examples} onChange={event => showToolExamples(event.target.checked)} /> Mostrar exemplos ao passar o mouse</label>
      <button type="button" className="secondary" onClick={() => dialog.current?.close()}>Fechar</button>
    </header>
    <div>
      <p role="status" className="visually-hidden">{found.length === 1 ? '1 ferramenta' : `${found.length} ferramentas`}</p>
      {found.length ? <ToolCards tools={found} unavailable={unavailable} onOpen={onOpen} /> : <p>Nada com essas palavras. Tente outra, como «legenda» ou «música».</p>}
    </div>
  </dialog>
}
