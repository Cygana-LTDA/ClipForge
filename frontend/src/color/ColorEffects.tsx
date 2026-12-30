import { ColorControl } from './ColorControl'
import { effectFrom, effectLayer, effectNames, effectSpecs, isOnEffect, putEffect } from './sequenceColor'
import type { ColorCapabilities, EffectName, Grade } from './sequenceColor'

type Props = {
  grade: Grade; known: ColorCapabilities
  /** The colour of the whole sequence, for the area of a segment: what the two do together has to be said. Null in the area of the sequence itself. */
  sequence: Grade | null; whole: boolean
  onChange: (grade: Grade) => void
}

/**
 * Halation and grain (docs/index.html#cor-halo-grao). They are not layers: there is one of each, always in the same place, so they have a group of their
 * own.
 */
export default function ColorEffects({ grade, known, sequence, whole, onChange }: Props) {
  const names = (['halation', 'grain'] as const).filter(name => known[name])
  if (!names.length) return null
  return <div className="color-finish">
    {names.map(name => <Effect key={name} name={name} grade={grade} known={known} sequence={sequence} whole={whole} onChange={onChange} />)}
  </div>
}

function Effect({ name, grade, known, sequence, whole, onChange }: Props & { name: EffectName }) {
  const { title, technical, about, controls } = effectNames[name]
  const own = grade[name]
  const on = isOnEffect(grade, name)
  const theirs = sequence !== null && isOnEffect(sequence, name)
  const start = () => onChange(putEffect(grade, name, { enabled: true, ...(own?.values && { values: own.values }) }))
  // The grain of a segment takes the place of the one of the sequence, also when it is off. So there are three answers and not two.
  const chooses = name === 'grain' && !whole && (theirs || own?.enabled === false)
  return <section className="color-effect" aria-label={title}>
    {chooses ? <fieldset><legend>{title}</legend>
      {([['same', theirs ? 'O mesmo do vídeo inteiro' : 'Nenhum, ou o que o vídeo inteiro tiver', !own, () => onChange(putEffect(grade, name, undefined))],
        ['own', 'Um grão só deste trecho', on, start],
        ['none', 'Este trecho sempre sem grão', own?.enabled === false, () => onChange(putEffect(grade, name, { enabled: false, ...(own?.values && { values: own.values }) }))]] as const).map(([key, label, checked, choose]) =>
        <label key={key} className="assembly-check"><input type="radio" name="grain-of" checked={checked} onChange={choose} /><span>{label}</span></label>)}
    </fieldset> : <label className="assembly-check"><input type="checkbox" checked={on} onChange={event => { if (event.target.checked) start(); else onChange(putEffect(grade, name, undefined)) }} /><span><strong>{title}</strong> <small className="color-technical">{technical}</small></span></label>}
    <p className="color-note">{about}</p>
    {name === 'halation' && theirs && on && <p className="color-note">O vídeo inteiro também tem halo, e os dois se somam neste trecho.</p>}
    {name === 'halation' && theirs && !on && <p className="color-note">Este trecho já recebe o halo do vídeo inteiro. Um halo aqui se soma a ele.</p>}
    {name === 'grain' && whole && <p className="color-note">Um trecho com grão próprio, ou marcado como sem grão, fica fora deste.</p>}
    {on && Object.entries(effectSpecs(known, name)).map(([control, spec]) => <ColorControl key={control} name={control} spec={spec} label={controls[control]} clock={0} canMove={null}
      layer={effectLayer(name, own!)} change={layer => onChange(putEffect(grade, name, effectFrom(layer)))} />)}
  </section>
}
