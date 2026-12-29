import { useState } from 'react'
import { NumberSlider } from '../base/NumberField'
import SequenceCurveField from '../base/SequenceCurveField'
import { SecondsInput } from '../base/SequenceTimeFields'
import { lengthText } from '../base/sequenceTime'
import type { FinishCapabilities, FinishKeys, FinishParameter } from '../base/sequenceAssembly'
import { nameOf, namedOptions, units } from './finishNames'

const written = (value: number) => String(value).replace('.', ',')

/** What changes along the time: each point says a value at a moment, and the program goes from one to the next. */
export default function Keyframes({ parameters, initial, capabilities, length, offset = 0, shapes, single = false, open = false }: {
  parameters: Record<string, FinishParameter>; initial: FinishKeys; capabilities: FinishCapabilities; length: number; single?: boolean; open?: boolean
  /** Where the segment begins on the clock of the points: a trimmed one keeps the points that were left out, before zero. */
  offset?: number
  /** Curves with numbers, where the parameters take them. */
  shapes?: string[]
}) {
  const [keys, setKeys] = useState<FinishKeys>(initial)
  const [parameter, setParameter] = useState(Object.keys(parameters)[0])
  const max = single ? 1 : Math.min(capabilities.maxKeys, length)
  function add() {
    const points = keys[parameter] ?? []
    const last = points.at(-1)
    // One second after the last one, or the nearest free moment before the end.
    let frame = last ? Math.min(length - 1, last.frame + 30) : offset
    while (points.some(point => point.frame === frame)) frame = frame > 0 ? frame - 1 : length - 1
    setKeys({ ...keys, [parameter]: [...points, { frame, value: last?.value ?? parameters[parameter].default, curve: 'linear' }] })
  }
  function remove(name: string, index: number) {
    const next = { ...keys, [name]: keys[name].filter((_, position) => position !== index) }
    if (!next[name].length) delete next[name]
    setKeys(next)
  }
  function edit(name: string, index: number, property: 'frame' | 'value' | 'curve', value: number | string) {
    setKeys({ ...keys, [name]: keys[name].map((point, position) => position === index ? { ...point, [property]: value } : point) })
  }
  const sorted = Object.fromEntries(Object.entries(keys).map(([name, points]) => [name, [...points].sort((a, b) => a.frame - b.frame)]))
  /** From this point to the next one in time. */
  function stretchOf(name: string, index: number) {
    const from = keys[name][index]
    const to = sorted[name].find(point => point.frame > from.frame)
    return to ? { from: written(from.value), to: written(to.value), frames: to.frame - from.frame, now: null } : null
  }
  return <details className="finish-details" open={open || Object.keys(initial).length > 0}>
    <summary>Mudar ao longo do tempo</summary>
    <input type="hidden" name="finishKeys" value={JSON.stringify(sorted)} />
    <p>{single ? `Em trechos com mais de ${lengthText(capabilities.maxAnimatedTitle)}, o título aceita um valor fixo para cada coisa.`
      : 'Marque um valor em cada momento. Com um ponto só, o valor fica fixo.'}</p>
    <div className="assembly-pair">
      <label>O que muda<select value={parameter} onChange={event => setParameter(event.target.value)}>{namedOptions(Object.keys(parameters))}</select></label>
      <button type="button" className="secondary" disabled={(keys[parameter]?.length ?? 0) >= max} onClick={add}>Marcar um ponto</button>
    </div>
    {Object.entries(keys).map(([name, points]) => <fieldset key={name} className="finish-keys">
      <legend>{nameOf(name)}</legend>
      {points.map((point, index) => <div className="finish-key" key={index}>
        <label>Em (segundos)<SecondsInput min={-offset} max={length - 1 - offset} frames={Number.isNaN(point.frame) ? undefined : point.frame - offset}
          onFrames={frames => edit(name, index, 'frame', frames === undefined ? NaN : frames + offset)} /></label>
        <label>Valor ({units[parameters[name].unit] ?? parameters[name].unit})<input type="number" step="any" required
          min={parameters[name].min} max={parameters[name].max} value={Number.isNaN(point.value) ? '' : point.value} onChange={event => edit(name, index, 'value', event.target.valueAsNumber)} /></label>
        <NumberSlider label={`${nameOf(name)}, ponto ${index + 1}`} min={parameters[name].min} max={parameters[name].max} value={point.value} onChange={value => edit(name, index, 'value', value)} />
        <SequenceCurveField label="Como vai até o próximo" value={point.curve} simple={capabilities.curves} shapes={shapes} stretch={stretchOf(name, index)}
          onChange={curve => edit(name, index, 'curve', curve)} />
        <button type="button" className="mini-button" aria-label={`Tirar o ponto ${index + 1} de ${nameOf(name)}`} onClick={() => remove(name, index)}>Tirar</button>
      </div>)}
    </fieldset>)}
  </details>
}
