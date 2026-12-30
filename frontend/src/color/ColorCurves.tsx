import { useEffect, useMemo, useRef, useState } from 'react'
import DragHandle from '../shared/DragHandle'
import { ColorNumber } from './ColorControl'
import { curveChoices, setCurve, written } from './sequenceColor'
import type { ColorCurveSpec, ColorLayer, ColorPoint } from './sequenceColor'
import { addPoint, colorCurve, dropPoint, movePoint, neutralAt, restingCurve } from './sequenceColorCurve'

/** Where a point is on the drawing, from 0 to 1, with 0 at the top. */
const across = (spec: ColorCurveSpec, x: number) => (x - spec.minX) / (spec.maxX - spec.minX)
const down = (spec: ColorCurveSpec, y: number) => 1 - (y - spec.minY) / (spec.maxY - spec.minY)

/** The curves of a layer: press the drawing to make a point, drag it, Delete takes it away. The list below does the same with numbers. */
export default function ColorCurves({ layer, specs: every, only, most, old, change }: {
  layer: ColorLayer; specs: Record<string, ColorCurveSpec>; most: number
  /** The curves that are offered here. Left out, all of them. */
  only?: (name: string) => boolean
  /** The curves drawn with the formulas from before. */
  old?: string[]
  change: (layer: ColorLayer) => void
}) {
  const specs = useMemo(() => (only ? Object.fromEntries(Object.entries(every).filter(([key]) => only(key))) : every), [every, only])
  const [name, setName] = useState(() => Object.keys(specs).find(key => layer.curves?.[key]) ?? Object.keys(specs)[0])
  const [chosen, setChosen] = useState(-1)
  const [note, setNote] = useState('')
  const box = useRef<HTMLDivElement>(null)
  const adding = useRef<HTMLButtonElement>(null)
  /** The point that the click made takes the keyboard as soon as it is on the page, so that Delete and the arrows are about it. */
  const born = useRef(false)
  useEffect(() => {
    if (!born.current) return
    born.current = false
    box.current?.querySelectorAll<HTMLElement>('.drag-handle')[chosen]?.focus({ preventScroll: true })
  }, [chosen, layer])
  const spec = specs[name]
  const points = useMemo(() => layer.curves?.[name] ?? [], [layer, name])
  const words = curveChoices[name] ?? { name, x: 'Antes', y: 'Depois' }
  const line = useMemo(() => {
    const drawn = points.length ? points : restingCurve(spec)
    const at = drawn.length ? colorCurve(drawn, spec) : () => spec.neutral ?? 0
    return Array.from({ length: 129 }, (_, step) => {
      const x = spec.minX + (spec.maxX - spec.minX) * step / 128
      return `${step ? 'L' : 'M'}${step / 128 * 100} ${down(spec, Math.min(spec.maxY, Math.max(spec.minY, at(x)))) * 100}`
    }).join('')
  }, [points, spec])
  const put = (next: ColorPoint[] | null) => { setNote(''); change(setCurve(layer, name, next)) }
  function add(at: ColorPoint) {
    const added = addPoint(points, at, spec, most)
    if (!added) {
      born.current = false
      setNote(points.length >= most ? `Uma curva tem no máximo ${most} pontos.` : 'Não cabe outro ponto aqui: os vizinhos estão perto demais.')
      return
    }
    put(added.points)
    setChosen(added.index)
  }
  /** Without a mouse: in the middle of the widest space, at the height the curve already has. */
  function addInTheMiddle() {
    const drawn = points.length ? points : restingCurve(spec)
    if (!drawn.length) { add({ x: (spec.minX + spec.maxX) / 2, y: spec.neutral ?? 0 }); return }
    const last = drawn[drawn.length - 1]
    const next = spec.ends === 'around' ? { ...drawn[0], x: drawn[0].x + spec.maxX - spec.minX } : last.x < spec.maxX ? { ...last, x: 2 * spec.maxX - last.x } : null
    const all = next ? [...drawn, next] : drawn
    const widest = all.slice(1).reduce((best, point, index) => (point.x - all[index].x > all[best + 1].x - all[best].x ? index : best), 0)
    const middle = (all[widest].x + all[widest + 1].x) / 2
    const x = spec.ends === 'around' ? spec.minX + (middle - spec.minX) % (spec.maxX - spec.minX) : Math.min(middle, spec.maxX)
    add({ x, y: Math.min(spec.maxY, Math.max(spec.minY, colorCurve(drawn, spec)(x))) })
  }
  function remove(index: number) {
    put(dropPoint(points, index, spec))
    setChosen(-1)
    // The point that had the keyboard is gone, and the page would have it instead: Ctrl+Z and the arrows would stop answering.
    adding.current?.focus({ preventScroll: true })
  }
  const step = (range: number) => (range > 10 ? 1 : .01)
  const say = (point: ColorPoint) => `${words.x} ${written(point.x)}${spec.unitX === 'deg' ? '°' : ''}, ${words.y.toLowerCase()} ${written(point.y)}${spec.unitY === 'deg' ? '°' : ''}`
  return <div className="color-curves">
    <label>O que mudar<select value={name} onChange={event => { setName(event.target.value); setChosen(-1); setNote('') }}>
      {Object.keys(specs).map(key => <option key={key} value={key}>{curveChoices[key] ? `${curveChoices[key].name} · ${curveChoices[key].technical}` : key}{layer.curves?.[key] ? ' •' : ''}</option>)}
    </select></label>
    <div className="color-plot" data-around={spec.ends === 'around' || undefined}>
      <div className="color-plot-box" ref={box} onPointerDown={event => {
        if (event.button !== 0) return
        event.preventDefault()
        born.current = true
        const { left, top, width, height } = event.currentTarget.getBoundingClientRect()
        add({ x: spec.minX + (event.clientX - left) / width * (spec.maxX - spec.minX), y: spec.maxY - (event.clientY - top) / height * (spec.maxY - spec.minY) })
      }}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          {[25, 50, 75].map(at => <path key={at} className="is-grid" d={`M${at} 0V100M0 ${at}H100`} />)}
          <path className="is-rest" d={`M0 ${down(spec, neutralAt(spec, spec.minX)) * 100}L100 ${down(spec, neutralAt(spec, spec.maxX)) * 100}`} />
          <path className="is-line" d={line} />
        </svg>
        {points.map((point, index) => <DragHandle key={index} box={box} shape="node" selected={index === chosen} at={{ x: across(spec, point.x), y: down(spec, point.y) }}
          label={`Ponto ${index + 1} de ${points.length}, curva ${words.name}`} now={point.y} min={spec.minY} max={spec.maxY} text={say(point)} onStart={() => setChosen(index)}
          onDrag={at => put(movePoint(points, index, { x: spec.minX + at.x * (spec.maxX - spec.minX), y: spec.maxY - at.y * (spec.maxY - spec.minY) }, spec))}
          onNudge={(right, up) => put(movePoint(points, index, { x: point.x + right * step(spec.maxX - spec.minX), y: point.y + up * step(spec.maxY - spec.minY) }, spec))}
          onRemove={() => remove(index)} />)}
      </div>
    </div>
    {note && <p role="status" className="color-note">{note}</p>}
    {old?.includes(name) && <p className="color-note">Esta curva foi feita com a conta de cor antiga, em que uma cor viva pode estourar, e continua igual. Para usar a nova, zere a curva e faça o ajuste de novo.</p>}
    <div className="color-row">
      <button type="button" ref={adding} className="mini-button" aria-disabled={points.length >= most || undefined} onClick={addInTheMiddle}>Adicionar ponto</button>
      <button type="button" className="mini-button" disabled={!points.length} onClick={() => { put(null); setChosen(-1) }}>Zerar esta curva</button>
    </div>
    {points.length > 0 ? <ol className="color-points">
      {points.map((point, index) => <li key={index} data-chosen={index === chosen || undefined}>
        <label>{words.x}<ColorNumber label={`Ponto ${index + 1}, ${words.x.toLowerCase()}`} value={point.x} min={spec.minX} max={spec.maxX} step={step(spec.maxX - spec.minX)}
          onChange={x => put(movePoint(points, index, { x, y: point.y }, spec))} /></label>
        <label>{words.y}<ColorNumber label={`Ponto ${index + 1}, ${words.y.toLowerCase()}`} value={point.y} min={spec.minY} max={spec.maxY} step={step(spec.maxY - spec.minY)}
          onChange={y => put(movePoint(points, index, { x: point.x, y }, spec))} /></label>
        <button type="button" className="mini-button" aria-label={`Remover o ponto ${index + 1}`} onClick={() => remove(index)}>Remover</button>
      </li>)}
    </ol> : <p className="color-note">Clique no desenho para criar um ponto e arraste. A tecla Delete apaga o ponto escolhido.</p>}
  </div>
}
