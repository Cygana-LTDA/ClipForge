import { useState } from 'react'
import { placedLayers, usesPerson } from './sequenceColorMask'
import type { Grade } from './sequenceColor'
import type { ColorDesk } from './useColorDesk'

/** Takes the colour of this segment to others, in one step to undo. */
export default function ColorCopy({ desk: { copies, copy, changed, busy } }: { desk: ColorDesk }) {
  const [checked, setChecked] = useState<string[]>([])
  const [done, setDone] = useState('')
  const able = copies.filter(({ refusal }) => !refusal).map(({ id }) => id)
  const chosen = able.filter(id => checked.includes(id))
  return <section className="color-shelf color-copy" aria-label="Copiar esta cor para outros trechos">
    <h4>Copiar esta cor para outros trechos</h4>
    <p className="color-note">A cor inteira dos trechos marcados é trocada por esta.</p>
    <CopiedMasks grade={changed} />
    {able.length > 1 && <label className="assembly-check"><input type="checkbox" checked={chosen.length === able.length} onChange={event => { setDone(''); setChecked(event.target.checked ? able : []) }} /><span>Todos</span></label>}
    {copies.map(({ id, title, refusal }) => <label key={id} className="assembly-check"><input type="checkbox" checked={chosen.includes(id)} disabled={Boolean(refusal)}
      onChange={event => { setDone(''); setChecked(event.target.checked ? [...chosen, id] : chosen.filter(other => other !== id)) }} />
      <span>{title}{refusal && <small> (não recebe: {refusal})</small>}</span></label>)}
    <button type="button" className="secondary" disabled={!chosen.length || busy} onClick={() => { const many = chosen.length; void copy(chosen).then(ok => { if (ok) { setChecked([]); setDone(`Cor copiada para ${many} ${many === 1 ? 'trecho' : 'trechos'}.`) } }) }}>
      {chosen.length ? `Copiar para ${chosen.length} ${chosen.length === 1 ? 'trecho' : 'trechos'}` : 'Marque os trechos'}</button>
    {done && <p className="color-note" role="status">{done}</p>}
  </section>
}

/** A mask is a place of the picture, and in another segment something else may be there. */
function CopiedMasks({ grade }: { grade: Grade | null }) {
  const layers = placedLayers(grade)
  if (!layers.length) return null
  const windows = layers.some(({ mask }) => mask!.parts.some(({ type }) => type !== 'range' && type !== 'person'))
  return <div className="color-card is-warning"><p>{windows ? <><strong>A janela vai junto, no mesmo lugar da imagem.</strong> No outro trecho ela pode não cair no rosto ou no objeto certo. Depois, clique em cada um e confira.</>
    : <><strong>A parte escolhida da imagem vai junto.</strong> Confira cada trecho depois.</>}{layers.some(({ mask }) => usesPerson(mask)) && ' A pessoa é recortada de novo em cada trecho, na hora de exportar ou quando você pedir.'}</p></div>
}
