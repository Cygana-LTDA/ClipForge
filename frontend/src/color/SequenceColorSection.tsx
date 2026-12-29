import { useCallback, useEffect, useState } from 'react'
import ColorPanel from './ColorPanel'
import type { Recording } from './ColorRecording'
import type { FinishCapabilities, Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { currentFinish } from '../sequence/base/sequenceFinishForm'
import { readRecording } from './sequenceColorApi'
import { batchBlocksColor, isConversion, isOn, isOnEffect, pictureAt, sequenceGrade, usesOldColors } from './sequenceColor'
import type { Grade } from './sequenceColor'
import './SequenceColor.css'

const count = (grade: Grade) => {
  const layers = grade.layers.filter(isOn).length
  const effects = (['halation', 'grain'] as const).filter(name => isOnEffect(grade, name)).map(name => ({ halation: 'halo', grain: 'grão' })[name])
  return [...(layers || !effects.length ? [`${layers} camada${layers === 1 ? '' : 's'}`] : []), ...effects].join(' · ')
}

/** The colour of the whole sequence and the one of each segment, and the way into the panel (docs/index.html#cor-tela). */
export default function SequenceColorSection({ path, revisionId, document, capabilities, batch, most, disabled, stalled, onSave, onStage }: {
  path: string; revisionId: string
  /** The saved version: the picture of the panel comes from it. */
  document: SequenceDocument; capabilities?: FinishCapabilities; batch: Operation[]
  /** Operations the batch still takes. */
  most: number; disabled: boolean
  /** What was done before could not be saved, and the picture of the panel would be from before it. */
  stalled?: boolean
  onSave: (operations: Operation[]) => Promise<Error | null>; onStage: (operations: Operation[]) => void
}) {
  /** A segment, or null for the whole sequence. */
  /** `saved`: what the panel had to do is done, over this version. */
  const [open, setOpen] = useState<{ segmentId: string | null; name?: string; saved?: string } | null>(null)
  const [gone, setGone] = useState('')
  // The panel stays through the versions that arrive meanwhile, until its own. Only without its segment there is nothing left to show.
  if (open?.saved !== undefined && open.saved !== revisionId) setOpen(null)
  else if (open?.segmentId && !document.segments.some(item => item.id === open.segmentId)) {
    setOpen(null)
    setGone(`O painel de cor fechou: o trecho «${open.name}» não existe mais na montagem.`)
  }
  const show = (segmentId: string | null, name?: string) => { setGone(''); setOpen({ segmentId, name }) }
  const [recording, setRecording] = useState<Recording | null>(null)
  const { grade } = capabilities ?? {}
  const ready = Boolean(grade && document.segments.length)
  const read = useCallback(() => {
    setRecording({})
    readRecording(path).then(value => setRecording({ value }), (error: unknown) => setRecording({ error }))
  }, [path])
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { if (ready) read() }, [ready, read])
  if (!capabilities || !grade || !document.segments.length)
    return <p role="status">{capabilities ? 'Não há nenhum trecho para colorir nesta montagem.' : 'Carregando a cor…'}</p>
  const blocked = batchBlocksColor(batch)
  const whole = sequenceGrade(document, batch)
  const segments = document.segments.map((segment, index) => {
    const entry = document.assembly?.segments.find(item => item.input.id === segment.id)
    const settings = currentFinish('finish-video', document, segment.id, batch)?.settings
    return { segment, index, settings, blind: Boolean(entry && !entry.video) }
  })
  const raw = recording?.value?.hint?.type === 'hdr' ? segments.filter(({ blind, settings }) => !blind && !settings?.grade?.layers.some(layer => isOn(layer) && isConversion(layer, grade))).length : 0
  const cannot = disabled || stalled || blocked || most < 1
  return <section className="color-section" aria-label="Cor">
    <p>Luz, branco, rodas, curvas e estilos, com o resultado na hora.</p>
    {gone && <p role="alert">{gone}</p>}
    {stalled && <p>O que você fez ainda não foi gravado. Toque em «Tentar de novo» antes de abrir a cor.</p>}
    {blocked && <p>Há uma mudança esperando que mexe nos trechos ou no recorte. Aplique ou tire essa mudança antes de mexer na cor.</p>}
    {raw > 0 && <p className="color-warning">A gravação é HDR, e {raw === 1 ? '1 trecho está' : `${raw} trechos estão`} sem conversão: as cores saem lavadas. Abra a cor de um trecho para converter {raw === 1 ? 'a gravação' : 'todos de uma vez'}.</p>}
    <h4>O vídeo inteiro</h4>
    <ul><li><span>Por cima da cor de cada trecho<small>{whole ? count(whole) : 'sem ajuste'} · não alcança legendas, títulos, gráficos e B-roll</small></span>
      <button type="button" className="secondary" disabled={cannot || !pictureAt(document, 0)} onClick={() => show(null)}>Abrir a cor do vídeo</button></li></ul>
    <h4>Cada trecho</h4>
    <ul>
      {segments.map(({ segment, index, settings, blind }) => <li key={segment.id}><span>{index + 1} · {segment.label}
        <small>{blind ? 'sem imagem' : settings?.grade ? count(settings.grade) : usesOldColors(settings) ? 'controles antigos' : 'sem ajuste'}</small></span>
        <button type="button" className="secondary" disabled={cannot || blind} aria-label={`Abrir a cor do trecho ${index + 1}, ${segment.label}`} onClick={() => show(segment.id, segment.label)}>Abrir a cor</button></li>)}
    </ul>
    {open && <ColorPanel path={path} revisionId={revisionId} document={document} segmentId={open.segmentId} capabilities={{ ...capabilities, grade }} batch={batch} most={most}
      recording={recording ?? {}} onReadRecording={read}
      onSave={async operations => { const problem = await onSave(operations); if (!problem) setOpen({ ...open, saved: revisionId }); return problem }} onStage={operations => { onStage(operations); setOpen(null) }} onClose={() => setOpen(null)} />}
  </section>
}
