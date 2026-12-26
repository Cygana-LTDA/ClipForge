import { useId, useState } from 'react'
import type { KeyboardEvent } from 'react'
import SequenceCurveField from '../SequenceCurveField'
import type { FinishCapabilities, FinishKey, FinishParameter } from '../sequenceAssembly'
import { controlName, isMoving, resetValue, setKeys, setValue, stepOf, STRENGTH, tidy, toggleMoving, unitName, valueAt, written } from './sequenceColor'
import type { ColorLayer } from './sequenceColor'

/** What every control of a layer needs: the layer, where to put the changed one, and the frame on the clock of the keys. */
export type LayerEditing = { layer: ColorLayer; clock: number; change: (layer: ColorLayer) => void
  /** Null for what can never move: then there is no button for it. */
  canMove: boolean | null }

/** A browser in English drops the comma from a field of numbers, and 1,5 becomes 15. The point is read by all of them. */
const pointForComma = (event: KeyboardEvent<HTMLInputElement>) => {
  if (event.key !== ',' || event.ctrlKey || event.metaKey) return
  event.preventDefault()
  document.execCommand('insertText', false, '.')
}

/** A number typed by hand. What cannot be read yet stays in the field and changes nothing. */
export function ColorNumber({ label, value, min, max, step, disabled, onChange }: {
  label: string; value: number; min: number; max: number; step: number; disabled?: boolean; onChange: (value: number) => void
}) {
  const [typed, setTyped] = useState<string | null>(null)
  return <input type="number" className="color-number" aria-label={label} min={min} max={max} step={step} disabled={disabled} value={typed ?? String(value)}
    onChange={event => {
      setTyped(event.target.value)
      const number = event.target.valueAsNumber
      if (Number.isFinite(number)) onChange(number)
    }}
    onKeyDown={pointForComma} onBlur={() => setTyped(null)} />
}

/**
 * The frame of a key. It is taken when the person leaves the field or presses Enter, and not at each digit: the keys are kept in the order of the time, so the
 * 1 of a 15 would already put this one in another line, and the 5 would go to the key that took its place.
 */
function KeyFrame({ value, min, max, taken, onChange }: { value: number; min: number; max: number; taken: readonly number[]; onChange: (frame: number) => void }) {
  const [typed, setTyped] = useState<string | null>(null)
  const done = (field: HTMLInputElement) => {
    setTyped(null)
    const frame = Math.min(max, Math.max(min, field.valueAsNumber))
    // Two keys never share a frame: the number is taken when it is free.
    if (typed !== null && Number.isInteger(frame) && !taken.includes(frame)) onChange(frame)
  }
  return <input type="number" min={min} max={max} value={typed ?? String(value)} onChange={event => setTyped(event.target.value)}
    onBlur={event => done(event.currentTarget)} onKeyDown={event => { if (event.key === 'Enter') done(event.currentTarget) }} />
}

export function MoveButton({ name, moving, disabled, onClick }: { name: string; moving: boolean; disabled: boolean; onClick: () => void }) {
  return <button type="button" className="color-icon" aria-pressed={moving} disabled={disabled && !moving} onClick={onClick}
    aria-label={moving ? `Parar a animação: ${name}` : `Animar: ${name}`} title={moving ? 'Parar a animação e ficar com o valor deste quadro' : 'Animar: cria um quadro-chave aqui'}>
    <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M6 1 11 6 6 11 1 6Z" /></svg>
  </button>
}

export function ResetButton({ name, disabled, onClick }: { name: string; disabled: boolean; onClick: () => void }) {
  return <button type="button" className="color-icon" disabled={disabled} onClick={onClick} aria-label={`Zerar: ${name}`} title="Zerar">
    <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6a3.7 3.7 0 1 0 1.2-2.7M2.6 1v2.6h2.6" fill="none" /></svg>
  </button>
}

/** A control with its slider, its number, its animation and the way back to the default. Two clicks on the slider also go back. */
export function ColorControl({ layer, clock, change, canMove, name, spec, label = controlName(name), scale = 1 }: LayerEditing & { name: string; spec: FinishParameter; label?: string
  /** 100 shows a part of a whole as a percentage. The document keeps its own number. */
  scale?: number }) {
  const id = useId()
  const [value, min, max] = [valueAt(layer, name, spec, clock), spec.min, spec.max].map(number => (scale === 1 ? number : tidy(number * scale)))
  const moving = isMoving(layer, name)
  const step = stepOf({ min, max })
  const unit = scale === 100 ? '%' : unitName(spec.unit)
  const reset = () => change(resetValue(layer, name, spec))
  const set = (next: number) => change(setValue(layer, name, next / scale, spec, clock))
  return <div className="color-control" data-moving={moving || undefined}>
    <label htmlFor={id}>{label}{unit && <small> {unit}</small>}</label>
    <input id={id} type="range" data-gesture="" data-hue={(spec.unit === 'deg' && spec.max - spec.min > 300) || undefined} min={min} max={max} step={step} value={value}
      aria-valuetext={`${written(value)} ${unit}`} onChange={event => set(event.target.valueAsNumber)} onDoubleClick={reset} />
    <ColorNumber label={`${label}, valor`} value={value} min={min} max={max} step={step} onChange={set} />
    {canMove === null ? <span /> : <MoveButton name={label} moving={moving} disabled={!canMove} onClick={() => change(toggleMoving(layer, name, spec, clock))} />}
    <ResetButton name={label} disabled={!moving && value === tidy(spec.default * scale)} onClick={reset} />
  </div>
}

/** The keys of the controls that move in this layer, as in the other finishings of Edição. Frames are shown from the start of the segment, or of the sequence. */
export function ColorKeys({ layer, clock, change, offset, length, where, specs, capabilities, onGo }: LayerEditing & {
  offset: number; length: number
  /** Of what the frames are counted: «no trecho» or «na sequência». */
  where: string; specs: Record<string, FinishParameter>; capabilities: FinishCapabilities; onGo: (frame: number) => void
}) {
  const moving = Object.entries(layer.keys ?? {})
  if (!moving.length) return null
  return <details className="color-keys" open>
    <summary>Quadros-chave</summary>
    <p>Mudar um controle que se move grava um quadro-chave no quadro que está na tela.</p>
    {moving.map(([name, points]) => {
      const spec = name === STRENGTH ? { ...specs[name], unit: '' } : specs[name]
      if (!spec) return null
      const put = (next: FinishKey[]) => change(setKeys(layer, name, next, spec))
      const edit = (index: number, part: Partial<FinishKey>) => put(points.map((point, position) => (position === index ? { ...point, ...part } : point)))
      return <fieldset key={name} className="finish-keys">
        <legend>{controlName(name)}</legend>
        {points.map((point, index) => {
          const next = points[index + 1]
          const place = `quadro-chave ${index + 1} de ${controlName(name)}`
          return <div className="finish-key color-key" key={index} data-now={point.frame === clock || undefined}>
            <label>Quadro {where}<KeyFrame value={point.frame - offset} min={-offset} max={length - 1} taken={points.map(({ frame }) => frame - offset)} onChange={frame => edit(index, { frame: frame + offset })} /></label>
            <label>Valor<ColorNumber label={`Valor do ${place}`} value={point.value} min={spec.min} max={spec.max} step={stepOf(spec)}
              onChange={value => { if (value >= spec.min && value <= spec.max) edit(index, { value }) }} /></label>
            <SequenceCurveField label="Curva até a próxima chave" value={point.curve} simple={capabilities.curves} shapes={capabilities.motion.curves}
              stretch={next ? { from: written(point.value), to: written(next.value), frames: next.frame - point.frame, now: null } : null} onChange={curve => edit(index, { curve })} />
            <div className="color-row">
              <button type="button" className="mini-button" disabled={point.frame < offset || point.frame >= offset + length} aria-label={`Ir para o ${place}`}
                onClick={() => onGo(point.frame - offset)}>Ir para</button>
              <button type="button" className="mini-button" aria-label={`Remover o ${place}`} onClick={() => put(points.filter((_, position) => position !== index))}>Remover</button>
            </div>
          </div>
        })}
      </fieldset>
    })}
  </details>
}
