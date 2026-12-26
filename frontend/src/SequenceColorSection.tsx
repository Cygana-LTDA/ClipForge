import { useState } from 'react'
import ColorPanel from './ColorPanel'
import type { FinishCapabilities, Operation, SequenceDocument } from './sequenceAssembly'
import { currentFinish } from './sequenceFinishForm'
import { batchBlocksColor, isOn, usesOldColors } from './sequenceColor'
import './SequenceColor.css'

/** The segments with the colour each one has, and the way into the panel (docs/index.html#cor-tela). */
export default function SequenceColorSection({ path, revisionId, document, capabilities, batch, most, disabled, onSave, onStage }: {
  path: string; revisionId: string
  /** The saved version: the picture of the panel comes from it. */
  document: SequenceDocument; capabilities?: FinishCapabilities; batch: Operation[]
  /** Operations the batch still takes. */
  most: number; disabled: boolean
  onSave: (operations: Operation[]) => Promise<string>; onStage: (operations: Operation[]) => void
}) {
  const [open, setOpen] = useState<string | null>(null)
  const { grade } = capabilities ?? {}
  if (!capabilities || !grade || !document.segments.length) return null
  const blocked = batchBlocksColor(batch)
  return <details className="finish-details color-section">
    <summary>Cor</summary>
    <p>Luz, branco, rodas, curvas e estilos, com o resultado na hora.</p>
    {blocked && <p>O lote tem uma operação que muda os trechos ou o enquadramento. Aplique ou remova essa operação antes de mexer na cor.</p>}
    <ul>
      {document.segments.map((segment, index) => {
        const entry = document.assembly?.segments.find(item => item.input.id === segment.id)
        const settings = currentFinish('finish-video', document, segment.id, batch)?.settings
        const layers = settings?.grade?.layers.filter(isOn).length ?? 0
        const state = entry && !entry.video ? 'sem imagem' : settings?.grade ? `${layers} camada${layers === 1 ? '' : 's'}` : usesOldColors(settings) ? 'controles antigos' : 'sem ajuste'
        return <li key={segment.id}><span>{index + 1} · {segment.label}<small>{state}</small></span>
          <button type="button" className="secondary" disabled={disabled || blocked || most < 1 || Boolean(entry && !entry.video)} aria-label={`Abrir a cor do trecho ${index + 1}, ${segment.label}`}
            onClick={() => setOpen(segment.id)}>Abrir a cor</button></li>
      })}
    </ul>
    {open && <ColorPanel path={path} revisionId={revisionId} document={document} segmentId={open} capabilities={{ ...capabilities, grade }} batch={batch} most={most}
      onSave={onSave} onStage={operations => { onStage(operations); setOpen(null) }} onClose={() => setOpen(null)} />}
  </details>
}
