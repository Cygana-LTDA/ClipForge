import { useState } from 'react'
import { closeness, describeCamera, personFields } from './sequencePerson'
import type { PersonFraming, PersonFramingLimits } from './sequencePerson'

const number = new Intl.NumberFormat('pt-BR')

/** What the reframing of a horizontal sequence asks. The vertical has its own measures and refuses these fields. */
export default function SequencePersonFields({ limits }: { limits: PersonFramingLimits }) {
  const cameraFields = personFields(limits)
  const [size, setSize] = useState('')
  const [follow, setFollow] = useState(false)
  const [facing, setFacing] = useState('')
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(cameraFields.map(field => [field.name, String(field.initial)])))
  const named = closeness.find(item => size !== '' && item.size === Number(size))
  const used = { ...Object.fromEntries(cameraFields.map(field => [field.name, Number(values[field.name]) / field.scale])),
    ...(!follow && { amount: 0 }), ...(facing && { facing }) } as PersonFraming
  return <fieldset className="sequence-reframe-region">
    <legend>Como a tela mostra a pessoa</legend>
    <div className="sequence-reframe-fields">
      <label>Quanto aproximar<select value={named ? String(named.size) : ''} onChange={event => setSize(event.target.value)}>
        <option value="">{size ? 'Outro tamanho' : 'Escolha'}</option>
        {closeness.map(item => <option key={item.size} value={item.size}>{item.name}</option>)}
      </select></label>
      <label>Tamanho da janela ({number.format(limits.size.min)} a {number.format(limits.size.max)})<input type="number" name="personSize" min={limits.size.min} max={limits.size.max} step="any" required value={size}
        onChange={event => setSize(event.target.value)} /></label>
    </div>
    <p>Em 1, a janela é a maior que cabe na gravação. Em 0,5, é metade dela, e a pessoa aparece com o dobro do tamanho.</p>
    <label className="sequence-audio-check"><input type="checkbox" name="followPerson" checked={follow}
      onChange={event => setFollow(event.target.checked)} /> A câmera segue a pessoa</label>
    <p>O programa vai usar: {describeCamera(used)}.</p>
    <details className="finish-details">
      <summary>Ajustar a câmera</summary>
      <div className="sequence-reframe-fields">
        {cameraFields.filter(field => !field.moving || follow).map(field => <label key={field.name}>{field.label}
          <input type="number" name={field.name} min={field.min} max={field.max} step="any" required value={values[field.name]}
            onChange={event => setValues({ ...values, [field.name]: event.target.value })} /></label>)}
        <label>Para onde a pessoa olha<select name="facing" value={facing} onChange={event => setFacing(event.target.value)}>
          <option value="">Não informar</option>
          <option value="left">Esquerda da tela</option><option value="right">Direita da tela</option>
        </select></label>
      </div>
    </details>
  </fieldset>
}
