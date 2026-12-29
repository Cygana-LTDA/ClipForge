import { useState } from 'react'
import type { FinishCapabilities, FinishType } from '../base/sequenceAssembly'
import NumberField from '../base/NumberField'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { namedOptions } from './finishNames'

/** The letters of a title or of the captions. Sizes are in points of the screen, which has 1080 of them on its short side. */
export default function Typography({ prefix, label, capabilities, initial }: { prefix: string; label: string; capabilities: FinishCapabilities; initial: FinishType }) {
  const { fonts, heavyFonts } = capabilities
  const { format } = useSequenceScreen()
  const [font, setFont] = useState(initial.font)
  return <fieldset className="finish-keys">
    <legend>{label}</legend>
    <div className="assembly-pair">
      <label>Letra<select name={prefix + 'Font'} value={font} onChange={event => setFont(event.target.value)}>{namedOptions(fonts.includes(initial.font) ? fonts : [...fonts, initial.font])}</select></label>
      <label>Alinhamento<select name={prefix + 'Align'} defaultValue={initial.align}>
        <option value="left">Esquerda</option><option value="center">Centro</option><option value="right">Direita</option>
      </select></label>
      <NumberField label="Tamanho" name={prefix + 'Size'} initial={initial.size} min={24} max={140} step={1} />
      <label>Cor<input name={prefix + 'Color'} type="color" defaultValue={initial.color} /></label>
      <NumberField label="Contorno" name={prefix + 'Outline'} initial={initial.outline} min={0} max={12} />
      <NumberField label="Sombra" name={prefix + 'Shadow'} initial={initial.shadow} min={0} max={12} />
      <NumberField label="Espaço entre letras" name={prefix + 'Tracking'} initial={initial.tracking} min={-4} max={16} />
      <NumberField label={`Da esquerda (0 a ${format.width})`} name={prefix + 'X'} initial={initial.x} min={0} max={format.width} />
      <NumberField label={`Do alto (0 a ${format.height})`} name={prefix + 'Y'} initial={initial.y} min={0} max={format.height} />
      <label className="assembly-check"><input name={prefix + 'Bold'} type="checkbox" defaultChecked={initial.bold} /> Negrito</label>
      {(heavyFonts.includes(font) || initial.weight) && <label className="assembly-check"><input name={prefix + 'Heavy'} type="checkbox"
        defaultChecked={initial.weight === 'heavy'} /> Bem grossa</label>}
      <label className="assembly-check"><input name={prefix + 'Box'} type="checkbox" defaultChecked={initial.box} /> Fundo atrás do texto</label>
    </div>
  </fieldset>
}
