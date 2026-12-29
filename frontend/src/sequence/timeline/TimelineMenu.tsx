import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import ToolIcon from '../tools/ToolIcon'
import { toolOf } from '../tools/tools'
import type { GestureAct } from '../tools/tools'
import type { Subject } from './gestures'

const ofPiece: GestureAct[] = ['split', 'trim-start', 'trim-end', 'move-before', 'move-after', 'delete', 'delete-space']
const ofTime: GestureAct[] = ['trim-start', 'trim-end', 'move-before', 'move-after', 'delete']
/** What each kind of item takes. Never more than eight: a menu is read at once. */
const actsOf: Record<Subject['kind'], GestureAct[]> = { segment: ofPiece, title: ofTime, broll: ofTime, graphics: ['move-before', 'move-after', 'delete'], caption: ['delete'], music: ['delete'], fixed: [] }
/** What has a time of its own does not change places with anybody. */
const otherNames: Partial<Record<GestureAct, string>> = { 'move-before': 'Um pouco para antes', 'move-after': 'Um pouco para depois' }

/** The menu of the right button, over an item: the same gestures of the bar and of the keys, with their names. */
export default function TimelineMenu({ at, subject, onAct, onClose }: { at: { x: number; y: number }; subject: Subject; onAct: (act: GestureAct) => void; onClose: () => void }) {
  const menu = useRef<HTMLDivElement>(null)
  const [place, setPlace] = useState({ left: at.x, top: at.y })
  const close = useRef(onClose)
  useEffect(() => { close.current = onClose })
  useLayoutEffect(() => {
    const { width, height } = menu.current!.getBoundingClientRect()
    setPlace({ left: Math.max(4, Math.min(at.x, window.innerWidth - width - 4)), top: at.y + height + 4 > window.innerHeight ? Math.max(4, at.y - height) : at.y })
    // With nothing to choose the menu itself has the keyboard, or Esc would not get here.
    ;(menu.current!.querySelector('button') ?? menu.current!).focus()
  }, [at])
  useEffect(() => {
    const away = (event: Event) => { if (!(event.target instanceof Node) || !menu.current?.contains(event.target)) close.current() }
    const gone = () => close.current()
    window.addEventListener('pointerdown', away, true)
    window.addEventListener('blur', gone)
    window.addEventListener('resize', gone)
    return () => { window.removeEventListener('pointerdown', away, true); window.removeEventListener('blur', gone); window.removeEventListener('resize', gone) }
  }, [])

  return createPortal(<div ref={menu} className="timeline-menu" role="menu" tabIndex={-1} aria-label={`O que fazer com ${subject.called}`} style={place} onContextMenu={event => event.preventDefault()}
    onKeyDown={event => {
      const all = [...menu.current!.querySelectorAll('button')]
      const from = all.indexOf(event.target as HTMLButtonElement)
      const to = { ArrowDown: (from + 1) % all.length, ArrowUp: (from + all.length - 1) % all.length, Home: 0, End: all.length - 1 }[event.key]
      if (to !== undefined) all[to]?.focus()
      else if (event.key === 'Escape' || event.key === 'Tab') onClose()
      else return
      event.preventDefault()
    }}>
    {actsOf[subject.kind].map(id => {
      const tool = toolOf(id)!
      return <button key={id} type="button" role="menuitem" tabIndex={-1} data-act={id} onClick={() => { onClose(); onAct(id) }}>
        <ToolIcon name={tool.icon} /><span>{subject.kind === 'segment' ? tool.name : otherNames[id] ?? tool.name}</span>{tool.shortcut && <kbd>{tool.shortcut}</kbd>}
      </button>
    })}
    {!actsOf[subject.kind].length && <p>{subject.kind === 'fixed' && subject.why}</p>}
  </div>, document.body)
}
