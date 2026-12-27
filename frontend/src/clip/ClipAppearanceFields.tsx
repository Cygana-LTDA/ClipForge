import type { ClipAppearance } from '../shared/projectMedia'

const decorations = [['showNumber', 'Número do corte'], ['showTitle', 'Caixa de título'], ['showProgress', 'Barra de progresso']] as const

export default function ClipAppearanceFields({ value, onChange }: { value: ClipAppearance; onChange: (value: ClipAppearance) => void }) {
  return <>
    <label>Fundo do corte<select value={value.background}
      onChange={event => onChange({ ...value, background: event.target.value === 'full-screen' ? 'full-screen' : 'blur' })}>
      <option value="blur">Imagem inteira com fundo desfocado</option>
      <option value="full-screen">Tela inteira, cortando as laterais</option>
    </select></label>
    {decorations.map(([key, label]) => <label className="check" key={key}><input type="checkbox" checked={value[key]}
      onChange={event => onChange({ ...value, [key]: event.target.checked })} /> {label}</label>)}
  </>
}
