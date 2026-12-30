import { useRef } from 'react'
import DragHandle from '../shared/DragHandle'
import { ColorNumber, MoveButton, ResetButton } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import type { FinishParameter } from '../sequence/base/sequenceAssembly'
import { controlName, technicalName, isMoving, resetValue, setValue, stepOf, toggleMoving, valueAt, wheelChannels, wheelNumbers, wheelPlace, wheelReach, wheels, written } from './sequenceColor'
import type { ColorLayer } from './sequenceColor'

/** The four wheels. The place in the circle is the colour that enters, the slider is the light, and the numbers say the same without a mouse. */
export default function ColorWheels(props: LayerEditing & { specs: Record<string, FinishParameter> }) {
  return <div className="color-wheels">
    {wheels.filter(wheel => props.specs[wheel] && wheelChannels.every(channel => props.specs[wheel + channel])).map(wheel => <Wheel key={wheel} {...props} wheel={wheel} />)}
  </div>
}

const lights = { Red: 'Vermelho', Green: 'Verde', Blue: 'Azul' }

function Wheel({ layer, clock, change, canMove, specs, wheel }: LayerEditing & { specs: Record<string, FinishParameter>; wheel: string }) {
  const box = useRef<HTMLDivElement>(null)
  const names = wheelChannels.map(channel => wheel + channel)
  const all = [wheel, ...names]
  const spec = specs[names[0]]
  const reach = wheelReach(spec)
  const read = (from: ColorLayer) => names.map(name => valueAt(from, name, specs[name], clock))
  const numbers = read(layer)
  const place = wheelPlace(numbers.map(value => value - spec.default), reach)
  const label = controlName(wheel)
  const moving = all.some(name => isMoving(layer, name))
  const light = valueAt(layer, wheel, specs[wheel], clock)
  const go = (x: number, y: number) => {
    // A drag past the rim walks along it.
    const far = Math.max(1, Math.hypot(x, y))
    const next = wheelNumbers({ x: x / far, y: y / far }, numbers, spec, reach)
    change(names.reduce((changed, name, index) => setValue(changed, name, next[index], specs[name], clock), layer))
  }
  const reset = () => change(all.reduce((changed, name) => resetValue(changed, name, specs[name]), layer))
  const text = place.x || place.y ? names.map((_, index) => `${lights[wheelChannels[index]].toLowerCase()} ${written(numbers[index])}`).join(', ') : 'sem cor'
  return <fieldset className="color-wheel" data-moving={moving || undefined}>
    <legend>{label} <small className="color-technical">{technicalName(wheel)}</small></legend>
    <div className="color-wheel-tools">
      <MoveButton name={label} moving={moving} disabled={!canMove}
        onClick={() => change(all.filter(name => isMoving(layer, name) === moving).reduce((changed, name) => toggleMoving(changed, name, specs[name], clock), layer))} />
      <ResetButton name={label} disabled={!moving && all.every(name => valueAt(layer, name, specs[name], clock) === specs[name].default)} onClick={reset} />
    </div>
    <div className="color-disc" ref={box} onDoubleClick={reset}>
      <DragHandle box={box} at={{ x: .5 + place.x / 2, y: .5 - place.y / 2 }} label={`Cor da roda ${label}`} now={Math.round(Math.hypot(place.x, place.y) * 100)} min={0} max={100} text={text}
        onDrag={at => go(2 * at.x - 1, 1 - 2 * at.y)} onNudge={(right, up) => go(place.x + right / 50, place.y + up / 50)} onRemove={reset} />
    </div>
    <input type="range" data-gesture="" aria-label={`Luz da roda ${label}`} aria-valuetext={written(light)} min={specs[wheel].min} max={specs[wheel].max} step={stepOf(specs[wheel])} value={light}
      onChange={event => change(setValue(layer, wheel, event.target.valueAsNumber, specs[wheel], clock))} onDoubleClick={() => change(resetValue(layer, wheel, specs[wheel]))} />
    <div className="color-wheel-numbers">
      {all.map((name, index) => <label key={name}><span aria-hidden="true">{index ? lights[wheelChannels[index - 1]] : 'Luz'}</span>
        <ColorNumber label={index ? controlName(name) : `${label}, luz`} value={valueAt(layer, name, specs[name], clock)} min={specs[name].min} max={specs[name].max} step={stepOf(specs[name])}
          onChange={value => change(setValue(layer, name, value, specs[name], clock))} /></label>)}
    </div>
  </fieldset>
}
