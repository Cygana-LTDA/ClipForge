import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { toolOf } from './tools'
import type { ToolId } from './tools'
import ToolExample from './ToolExample'
import ToolIcon from './ToolIcon'
import { useToolExamples } from './toolExamples'

const wait = 350

/** A tool as a button: icon and name always there, and the example in a card while the pointer or the keyboard is on it. */
export default function ToolButton({ id, name, main, beside, stop, pressed, disabled, onClick, children }: {
  /** `beside`: the card opens at the right, over what is not another button of the same bar. */
  id: ToolId; name?: string; main?: boolean; beside?: boolean;
  /** Given in a list with one stop of the Tab key (src/shared/useOneStop.ts): whether it is this one. */
  stop?: boolean; pressed?: boolean; disabled?: boolean; onClick: () => void; children?: ReactNode
}) {
  const tool = toolOf(id)!
  const examples = useToolExamples()
  const [at, setAt] = useState<{ left: number; top: number } | null>(null)
  const timer = useRef(0)
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  function show() {
    window.clearTimeout(timer.current)
    if (!examples) return
    timer.current = window.setTimeout(() => {
      const box = button.current?.getBoundingClientRect()
      if (!box) return
      const rem = parseFloat(getComputedStyle(document.documentElement).fontSize)
      const [width, height] = [16.5 * rem, 15 * rem]
      if (beside) setAt({ left: box.right + 8, top: Math.max(8, Math.min(box.top, window.innerHeight - height)) })
      else setAt({ left: Math.max(8, Math.min(box.left, window.innerWidth - width - 8)), top: box.bottom + height > window.innerHeight ? Math.max(8, box.top - height) : box.bottom + 8 })
    }, wait)
  }
  function hide() {
    window.clearTimeout(timer.current)
    setAt(null)
  }

  return <>
    <button ref={button} type="button" className={main ? 'tool-button tool-main' : 'tool-button'} data-tool={id} data-stop={stop === undefined ? undefined : true} tabIndex={stop === false ? -1 : undefined} aria-pressed={pressed} disabled={disabled} aria-description={tool.phrase}
      onPointerEnter={show} onPointerLeave={hide} onBlur={hide} onFocus={event => { if (event.currentTarget.matches(':focus-visible')) show() }}
      onKeyDown={event => { if (event.key === 'Escape') hide() }} onClick={() => { hide(); onClick() }}>
      <ToolIcon name={tool.icon} />{name ?? tool.name}{children}
    </button>
    {at && createPortal(<div className="tool-tip" style={at} aria-hidden="true">
      <ToolExample id={id} />
      <div>{tool.shortcut && <kbd>{tool.shortcut}</kbd>}<strong>{tool.name}</strong><p>{tool.phrase}.</p></div>
    </div>, document.body)}
  </>
}
