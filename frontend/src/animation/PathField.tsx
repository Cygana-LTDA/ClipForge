import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { trackAt } from '@clipforge/animation'
import { MAX_PATH_NODES, pathAt, pathHandles, resolvePath } from '../../../animation/src/time/path.ts'
import type { PathPoint } from '../../../animation/src/time/path.ts'
import DragHandle from '../shared/DragHandle'
import { asArr, asObj } from './documentModel'
import type { Obj } from './documentModel'
import { readTrack } from './layerClock'
import type { LayerClock, StageSheet, StageView } from './layerClock'
import NumberInput from './NumberInput'
import { aligned, closedPath, kindOf, moved, nodeAdded, nodeRemoved, nodesOf, placeOf, pulled, viewOf, withKind } from './pathNodes'
import type { Handles, NodeKind, Side } from './pathNodes'

/** Pixels of the page between a node and its handle, or a short one would be under the finger of the node. */
const STEM = 44
/** Frames shown as dots along the line. */
const MOST_DOTS = 600
const KINDS: Record<NodeKind, string> = { auto: 'Suave (sozinha)', free: 'Com puxadores', corner: 'Canto' }
const SIDES: Record<Side, string> = { in: 'de chegada', out: 'de saída' }

/** A path: how many nodes in one line and, opened, its nodes over the picture of the preview. The line is the one of the engine. */
export default function PathField({ name, props, along, pointer, label, clock, sheet, undo, onChange }: {
  /** Key of the path in the props of the layer, and of the value that walks along it. */
  name: string; props: Obj; along: string | undefined
  pointer: string; label: string; clock: LayerClock; sheet: StageSheet; undo?: { can: boolean; run: () => void }
  onChange: (props: Obj) => void
}) {
  const path = asObj(props[name])
  const count = asArr(path.nodes).length
  const open = sheet.editing === pointer
  return <div className="animation-row" data-pointer={pointer} tabIndex={-1}>
    <span>Caminho{path.closed === true && ' fechado'} de {count} nós.</span>
    <button type="button" aria-expanded={open} onClick={() => {
      sheet.onEditing(open ? null : pointer)
      if (!open && clock.start !== null) clock.onSeek(Math.max(clock.start, Math.min(clock.start + clock.timing.durationFrames! - 1, clock.frame)))
    }}>{open ? 'Fechar o caminho' : 'Arrastar na prévia'}</button>
    {open && sheet.over && sheet.below && <PathSheet key={pointer} over={sheet.over} below={sheet.below}
      {...{ name, props, along, path, label, clock, sheet, undo, onChange }} />}
  </div>
}

function PathSheet({ name, props, along, path, label, clock, sheet, over, below, undo, onChange }: {
  name: string; props: Obj; along: string | undefined; path: Obj; label: string; clock: LayerClock; sheet: StageSheet; over: HTMLElement; below: HTMLElement
  undo?: { can: boolean; run: () => void }; onChange: (props: Obj) => void
}) {
  const box = useRef<HTMLDivElement>(null)
  const [picked, setPicked] = useState(0)
  const [all, setAll] = useState(false)
  // null: as they are, together when they are in one line.
  const [joined, setJoined] = useState<boolean | null>(null)
  // The document and the scale when something was taken: a drag is always counted from there.
  const [held, setHeld] = useState<StageView | null>(null)
  const taken = useRef<{ path: Obj; handles: Handles; together: boolean } | null>(null)
  const [across, setAcross] = useState(over.clientWidth)

  const { size, onView } = sheet
  const nodes = nodesOf(path)
  const at = Math.min(picked, nodes.length - 1)
  const node = nodes[at] ?? {}
  const line = useMemo(() => resolvePath(path).path, [path])
  const handles = useMemo(() => pathHandles(path), [path])
  const mine: Handles = handles?.[at] ?? {}
  const kind = kindOf(node)
  const together = joined ?? aligned(mine)

  const screen = { x: 0, y: 0, ...size }
  const wanted = viewOf(size, path, line)
  const view = held ?? wanted ?? screen
  // Pixels of the document in one of the page.
  const unit = view.width / (across || 1)
  const shown = held || wanted ? `${view.x} ${view.y} ${view.width} ${view.height}` : ''
  useLayoutEffect(() => {
    const [x, y, width, height] = shown.split(' ').map(Number)
    onView(shown ? { x, y, width, height } : null)
  }, [shown, onView])
  useEffect(() => () => onView(null), [onView])
  // The picture at the top, and the buttons of the node under it.
  useEffect(() => { over.scrollIntoView({ block: 'start' }) }, [over])
  useEffect(() => {
    const observer = new ResizeObserver(() => setAcross(over.clientWidth))
    observer.observe(over)
    return () => observer.disconnect()
  }, [over])

  const track = along === undefined ? null : readTrack(props[along], clock)
  const dots = useMemo(() => {
    const frames = Math.min(MOST_DOTS, clock.timing.durationFrames ?? 0)
    return line && track ? Array.from({ length: frames }, (_, frame) => pathAt(line, trackAt(track, frame) * line.total)) : []
  }, [line, track, clock.timing.durationFrames])

  const write = (next: Obj) => onChange({ ...props, [name]: next })
  const place = ({ x, y }: PathPoint) => ({ x: (x - view.x) / view.width, y: (y - view.y) / view.height })
  const take = () => {
    taken.current = { path, handles: mine, together }
    setHeld(view)
  }
  const drop = () => setHeld(null)

  /** Where a handle is drawn: a short one stays at reach, and still pulls from where it really is. */
  function tip(from: PathPoint, handle: PathPoint): PathPoint {
    const length = Math.sqrt(handle.x * handle.x + handle.y * handle.y)
    const share = length > 0 ? Math.max(1, STEM * unit / length) : 1
    return { x: from.x + handle.x * share, y: from.y + handle.y * share }
  }
  const here = placeOf(node)
  const pullers = here && kind !== 'corner'
    ? (['in', 'out'] as const).flatMap(side => { const handle = mine[side]; return handle && (handle.x || handle.y) ? [{ side, handle, tip: tip(here, handle) }] : [] }) : []

  const least = path.closed === true ? 3 : 2
  function remove() {
    onChange(nodeRemoved(props, name, along, at))
    setPicked(Math.max(0, at - 1))
  }
  const d = (points: readonly PathPoint[]) => points.map(({ x, y }, index) => `${index ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('')

  return <>
    {createPortal(<div className="animation-path" ref={box}>
      <svg viewBox={`${view.x} ${view.y} ${view.width} ${view.height}`} preserveAspectRatio="none" aria-hidden="true">
        {line && <><path className="is-edge" d={d(line.points)} /><path className="is-line" d={d(line.points)} /></>}
        <path className="is-dots" d={dots.map(({ x, y }) => `M${x.toFixed(1)} ${y.toFixed(1)}h0`).join('')} />
        {here && pullers.map(({ side, tip: end }) => <path key={side} className="is-arm" d={d([here, end])} />)}
      </svg>
      {nodes.map((item, index) => {
        const spot = placeOf(item)
        if (!spot) return null
        const text = `x ${spot.x}, y ${spot.y}`
        return <DragHandle key={index} box={box} at={place(spot)} shape="node" selected={index === at} label={`Nó ${index + 1}${typeof item.id === 'string' ? ` (${item.id})` : ''}`}
          now={spot.x} min={view.x} max={view.x + view.width} text={text}
          onStart={() => { setPicked(index); if (index !== at) setJoined(null); take() }} onEnd={drop}
          onDrag={(_, by) => write(moved(taken.current!.path, all ? null : index, { x: by.x * unit, y: by.y * unit }))}
          onNudge={(right, up) => { setPicked(index); write(moved(path, all ? null : index, { x: right, y: -up })) }}
          onRemove={nodes.length > least && index === at ? remove : undefined} />
      })}
      {pullers.map(({ side, handle, tip: end }) => <DragHandle key={side} box={box} at={place(end)} shape="square" selected label={`Puxador ${SIDES[side]} do nó ${at + 1}`}
        now={handle.x} min={-size.width} max={size.width} text={`x ${Math.round(handle.x)}, y ${Math.round(handle.y)}`}
        onStart={take} onEnd={drop}
        onDrag={(_, by) => {
          const { path: start, handles: old, together: both } = taken.current!
          write(pulled(start, at, side, { x: old[side]!.x + by.x * unit, y: old[side]!.y + by.y * unit }, old, both))
        }}
        onNudge={(right, up) => write(pulled(path, at, side, { x: handle.x + right, y: handle.y - up }, mine, together))} />)}
    </div>, over)}
    {createPortal(<div className="animation-point" role="group" aria-label={`Nós de ${label}`}>
      <div className="animation-row">
        <button type="button" disabled={at === 0} onClick={() => { setPicked(at - 1); setJoined(null) }} aria-label="Nó anterior">‹</button>
        <strong>Nó {at + 1} de {nodes.length}{typeof node.id === 'string' && ` · ${node.id}`}</strong>
        <button type="button" disabled={at >= nodes.length - 1} onClick={() => { setPicked(at + 1); setJoined(null) }} aria-label="Próximo nó">›</button>
        <button type="button" disabled={!line || nodes.length >= MAX_PATH_NODES} onClick={() => { const next = nodeAdded(path, at); if (next) { write(next); setPicked(at + 1) } }}>Pôr nó depois</button>
        <button type="button" disabled={nodes.length <= least} onClick={remove}>Apagar nó</button>
        {undo && <button type="button" disabled={!undo.can} onClick={undo.run}>Desfazer</button>}
        <button type="button" onClick={() => sheet.onEditing(null)}>Fechar</button>
      </div>
      <div className="animation-segmented" role="radiogroup" aria-label={`Como a linha passa no nó ${at + 1}`}>
        {(Object.keys(KINDS) as NodeKind[]).map(item => <label key={item}><input type="radio" checked={kind === item} disabled={!line && kind !== item} onChange={() => { setJoined(null); write(withKind(path, at, item)) }} /> {KINDS[item]}</label>)}
      </div>
      <div className="animation-segmented">
        {mine.in && mine.out && kind !== 'corner' && <label><input type="checkbox" checked={together} onChange={event => setJoined(event.target.checked)} /> Puxadores juntos</label>}
        <label><input type="checkbox" checked={all} onChange={event => setAll(event.target.checked)} /> Mover o caminho inteiro</label>
        <label><input type="checkbox" checked={path.closed === true} disabled={nodes.length < 3} onChange={event => write(closedPath(path, event.target.checked))} /> Volta ao começo</label>
      </div>
      <div className="animation-numbers" key={at}>
        {(['x', 'y'] as const).map(axis => <label key={axis} className="animation-field"><span>{axis}</span>
          <NumberInput label={`Nó ${at + 1}, ${axis}`} value={node[axis]} onChange={next => write({ ...path, nodes: asArr(path.nodes).map((raw, index) => (index === at ? { ...asObj(raw), [axis]: next } : raw)) })} /></label>)}
        {kind === 'free' && (['in', 'out'] as const).flatMap(side => (Array.isArray(node[side]) ? [0, 1].map(part => {
          const pair = node[side] as number[]
          return <label key={side + part} className="animation-field"><span>{side === 'in' ? 'chegada' : 'saída'} {'xy'[part]}</span>
            <NumberInput label={`Puxador ${SIDES[side]}, ${'xy'[part]}`} value={pair[part]} onChange={next => write({ ...path, nodes: asArr(path.nodes).map((raw, index) => (index === at ? { ...asObj(raw), [side]: pair.map((old, i) => (i === part ? next : old)) } : raw)) })} /></label>
        }) : []))}
      </div>
      {!line && <p className="animation-error" role="alert">{resolvePath(path).issues[0]?.message}</p>}
      {clock.carried && <p className="animation-note">Outra camada leva esta: na prévia o desenho pode sair deslocado desta linha.</p>}
      <p className="animation-muted">Arraste os nós sobre a imagem, use as setas do teclado (Shift anda 10 px) ou digite. {dots.length > 0 && 'Cada pontinho é um quadro: perto, devagar; longe, rápido.'}</p>
    </div>, below)}
  </>
}
