import { ColorControl } from './ColorControl'
import { effectFrom, effectLayer, effectNames, effectSpecs, isOnEffect, putEffect } from './sequenceColor'
import type { ColorCapabilities, EffectName, Grade } from './sequenceColor'

type Props = {
  grade: Grade; known: ColorCapabilities
  /** The colour of the whole sequence, for the panel of a segment: what the two do together has to be said. Null in the panel of the sequence itself. */
  sequence: Grade | null; whole: boolean
  /** How much the grain adds to the file. */
  growth?: string
  onChange: (grade: Grade) => void
}

/**
 * Halation and grain (docs/index.html#cor-halo-grao). They are not layers: there is one of each, always in the same place, so they have a group of their
 * own after the list.
 */
export default function ColorEffects({ grade, known, sequence, whole, growth, onChange }: Props) {
  const names = (['halation', 'grain'] as const).filter(name => known[name])
  if (!names.length) return null
  const on = names.filter(name => isOnEffect(grade, name))
  return <div className="color-finish"><details className="color-effects">
    <summary>Acabamento de filme <small>{on.length ? on.map(name => effectNames[name].short).join(' e ') : 'halo e grão'}</small></summary>
    {names.map(name => <Effect key={name} name={name} grade={grade} known={known} sequence={sequence} whole={whole} onChange={onChange} />)}
  </details>
    {/* Outside, so that it is read before saving also with the group closed. */}
    {growth && <p className="color-warning" role="status">{growth}</p>}
  </div>
}

function Effect({ name, grade, known, sequence, whole, onChange }: Omit<Props, 'growth'> & { name: EffectName }) {
  const { title, about, controls } = effectNames[name]
  const own = grade[name]
  const on = isOnEffect(grade, name)
  const theirs = sequence !== null && isOnEffect(sequence, name)
  const start = () => onChange(putEffect(grade, name, { enabled: true, ...(own?.values && { values: own.values }) }))
  // The grain of a segment takes the place of the one of the sequence, also when it is off. So there are three answers and not two.
  const chooses = name === 'grain' && !whole && (theirs || own?.enabled === false)
  return <section className="color-effect" aria-label={title}>
    {chooses ? <fieldset><legend>{title}</legend>
      {([['same', theirs ? 'O mesmo da sequência inteira' : 'Nenhum, ou o que a sequência inteira tiver', !own, () => onChange(putEffect(grade, name, undefined))],
        ['own', 'Um grão só deste trecho', on, start],
        ['none', 'Este trecho sempre sem grão', own?.enabled === false, () => onChange(putEffect(grade, name, { enabled: false, ...(own?.values && { values: own.values }) }))]] as const).map(([key, label, checked, choose]) =>
        <label key={key} className="assembly-check"><input type="radio" name="grain-of" checked={checked} onChange={choose} /><span>{label}</span></label>)}
    </fieldset> : <label className="assembly-check"><input type="checkbox" checked={on} onChange={event => { if (event.target.checked) start(); else onChange(putEffect(grade, name, undefined)) }} /><span><strong>{title}</strong></span></label>}
    <p className="color-note">{about}</p>
    {name === 'halation' && theirs && on && <p className="color-note">A sequência inteira também tem halo, e os dois se somam neste trecho.</p>}
    {name === 'halation' && theirs && !on && <p className="color-note">Este trecho já recebe o halo da sequência inteira. Um halo aqui se soma a ele.</p>}
    {name === 'grain' && whole && <p className="color-note">Um trecho com grão próprio, ou marcado como sem grão, fica fora deste.</p>}
    {on && Object.entries(effectSpecs(known, name)).map(([control, spec]) => <ColorControl key={control} name={control} spec={spec} label={controls[control]} clock={0} canMove={null}
      layer={effectLayer(name, own!)} change={layer => onChange(putEffect(grade, name, effectFrom(layer)))} />)}
  </section>
}
