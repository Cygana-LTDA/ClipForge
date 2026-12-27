import { useState } from 'react'
import type { FormEvent } from 'react'
import PlanningOpportunityPicker from './PlanningOpportunityPicker'
import { planStatusLabels } from './videoPlanningApi'
import type { DraftStatus, MaterialKind, PlanDocument, PlanMaterial, PlanPriority } from './videoPlanningApi'

const planPriorityLabels: Record<PlanPriority, string> = { low: 'Baixa', normal: 'Normal', high: 'Alta' }

const materialLabels: Record<MaterialKind, string> = {
  link: 'Link', research: 'Pesquisa', text: 'Texto', visual_reference: 'Referência visual',
  local_file: 'Arquivo local', b_roll: 'Ideia de B-roll',
}

type TextField = {
  key: 'title' | 'theme' | 'objective' | 'audience' | 'series' | 'owner' | 'language' | 'synopsis' | 'script' | 'notes'
  label: string
  max: number
  rows?: number
  required?: boolean
}

const identityFields: TextField[] = [
  { key: 'title', label: 'Título', max: 160, required: true },
  { key: 'theme', label: 'Tema', max: 400, required: true },
  { key: 'objective', label: 'Objetivo', max: 1000, rows: 3 },
  { key: 'audience', label: 'Público', max: 400 },
  { key: 'series', label: 'Série', max: 120 },
  { key: 'owner', label: 'Responsável', max: 120 },
  { key: 'language', label: 'Idioma previsto (ex.: en, pt-BR)', max: 35 },
]

const scriptFields: TextField[] = [
  { key: 'synopsis', label: 'Sinopse', max: 4000, rows: 3 },
  { key: 'script', label: 'Roteiro de trabalho', max: 65_536, rows: 15 },
  { key: 'notes', label: 'Notas', max: 16_384, rows: 5 },
]

const materialFields = [
  { key: 'reference', label: 'Referência', max: 2048 },
  { key: 'source', label: 'Origem', max: 500 },
  { key: 'license', label: 'Licença', max: 500 },
  { key: 'authorization', label: 'Autorização', max: 500 },
] as const

function nullable(value: string) { return value === '' ? null : value }

function MaterialRow({ item, index, onChange, onRemove }: {
  item: PlanMaterial
  index: number
  onChange: (item: PlanMaterial) => void
  onRemove: () => void
}) {
  const [open, setOpen] = useState(!item.title)
  const needsReview = !item.source?.trim() || !(item.license?.trim() || item.authorization?.trim())

  return <li className="planning-item">
    <details open={open} onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>
        <strong>{item.title || `Material ${index + 1}`}</strong>
        <span>{materialLabels[item.kind]}</span>
        {needsReview && <span className="production-status" data-status="pending_review">Conferir proveniência</span>}
      </summary>
      <fieldset className="planning-form-grid" aria-label={`Material ${index + 1}`}>
        <label>Título do material<input value={item.title} maxLength={160} onChange={event => onChange({ ...item, title: event.target.value })} /></label>
        <label>Tipo<select value={item.kind} onChange={event => onChange({ ...item, kind: event.target.value as MaterialKind })}>
          {Object.entries(materialLabels).map(([kind, label]) => <option key={kind} value={kind}>{label}</option>)}
        </select></label>
        {materialFields.map(field => <label key={field.key}>
          {field.key === 'reference' && item.kind === 'local_file' ? 'Caminho do arquivo local' : field.label}
          <input value={item[field.key] ?? ''} maxLength={field.max} type={field.key === 'reference' && item.kind === 'link' ? 'url' : 'text'}
            onChange={event => onChange({ ...item, [field.key]: nullable(event.target.value) })} />
        </label>)}
        {item.kind === 'local_file' && <p className="planning-span planning-field-note">Somente a referência ao caminho é guardada na pauta.</p>}
        <label className="planning-span">Descrição<textarea value={item.description ?? ''} maxLength={2000} rows={2}
          onChange={event => onChange({ ...item, description: nullable(event.target.value) })} /></label>
        <button type="button" className="production-button is-danger planning-align-start" onClick={onRemove}>Remover material</button>
      </fieldset>
    </details>
  </li>
}

function PlanFields({ fields, draft, update }: {
  fields: TextField[]
  draft: PlanDocument
  update: (value: Partial<PlanDocument>) => void
}) {
  return fields.map(field => {
    const value = draft[field.key] ?? ''
    const inputProps = { maxLength: field.max, value, required: field.required }
    return <label key={field.key}>{field.label}
      {field.rows ? <textarea {...inputProps} rows={field.rows} onChange={event => update({ [field.key]: nullable(event.target.value) })} />
        : <input {...inputProps} onChange={event => update({ [field.key]: field.required ? event.target.value : nullable(event.target.value) })} />}
    </label>
  })
}

export default function VideoPlanEditor({ draft, productionLinked, disabled, dirty, onChange, onSave, onDiscard }: {
  draft: PlanDocument
  productionLinked: boolean
  disabled: boolean
  dirty: boolean
  onChange: (draft: PlanDocument) => void
  onSave: () => void
  onDiscard: () => void
}) {
  const materials = draft.materials ?? []
  const checklist = draft.checklist ?? []

  function update(patch: Partial<PlanDocument>) { onChange({ ...draft, ...patch }) }

  function move(index: number, direction: -1 | 1) {
    const nextIndex = index + direction
    if (nextIndex < 0 || nextIndex >= checklist.length) return
    const reordered = [...checklist]
    reordered[index] = checklist[nextIndex]
    reordered[nextIndex] = checklist[index]
    update({ checklist: reordered })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (dirty) onSave()
  }

  return <form className="production-form planning-editor" onSubmit={submit}>
    <section id="pauta-ficha" className="production-panel planning-section" aria-labelledby="planning-sheet-heading">
      <h2 id="planning-sheet-heading">Ficha da pauta</h2>
      <fieldset className="planning-form-grid" disabled={disabled}>
        <PlanFields fields={identityFields} draft={draft} update={update} />
        <label>Formato<select value={draft.format ?? ''} onChange={event => update({ format: nullable(event.target.value) })}>
          <option value="">A definir</option><option>16:9</option><option>9:16</option><option>1:1</option><option>4:5</option>
        </select></label>
        <label>Duração estimada em segundos<input type="number" min={1} max={86_400} step={1} value={draft.targetDurationSeconds ?? ''}
          onChange={event => update({ targetDurationSeconds: event.target.value ? event.target.valueAsNumber : null })} /></label>
        <label>Data-alvo<input type="date" value={draft.targetDate ?? ''} onChange={event => update({ targetDate: nullable(event.target.value) })} /></label>
        <label>Prioridade<select value={draft.priority ?? 'normal'} onChange={event => update({ priority: event.target.value as PlanPriority })}>
          {Object.entries(planPriorityLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Estado<select value={productionLinked && draft.status !== 'archived' ? 'in_production' : draft.status ?? 'idea'}
          onChange={event => update({ status: event.target.value === 'in_production' ? 'planning' : event.target.value as DraftStatus })}>
          {!productionLinked && <>
            <option value="idea">{planStatusLabels.idea}</option>
            <option value="planning">{planStatusLabels.planning}</option>
            <option value="ready_for_review">{planStatusLabels.ready_for_review}</option>
          </>}
          {productionLinked && <option value="in_production">{planStatusLabels.in_production}</option>}
          <option value="archived">{planStatusLabels.archived}</option>
        </select></label>
        <PlanningOpportunityPicker value={draft.opportunityId ?? null} onChange={opportunityId => update({ opportunityId })} />
      </fieldset>
    </section>

    <section id="pauta-roteiro" className="production-panel planning-section" aria-labelledby="planning-script-heading">
      <h2 id="planning-script-heading">Roteiro e notas</h2>
      <fieldset disabled={disabled}><PlanFields fields={scriptFields} draft={draft} update={update} /></fieldset>
    </section>

    <section id="pauta-materiais" className="production-panel planning-section" aria-labelledby="planning-materials-heading">
      <h2 id="planning-materials-heading">Materiais</h2>
      <fieldset disabled={disabled}>
        {materials.length > 0 && <ul className="planning-items">
          {materials.map((item, index) => <MaterialRow key={item.id} item={item} index={index}
            onChange={value => update({ materials: materials.map(material => material.id === item.id ? value : material) })}
            onRemove={() => update({ materials: materials.filter(material => material.id !== item.id) })} />)}
        </ul>}
        <button className="production-button planning-align-start" type="button" disabled={materials.length >= 100}
          onClick={() => update({ materials: [...materials, { id: crypto.randomUUID(), title: '', kind: 'link' }] })}>Adicionar material</button>
      </fieldset>
    </section>

    <section id="pauta-checklist" className="production-panel planning-section" aria-labelledby="planning-checklist-heading">
      <h2 id="planning-checklist-heading">Checklist</h2>
      <fieldset disabled={disabled}>
        {checklist.length > 0 && <ol className="planning-items">
          {checklist.map((item, index) => <li className="planning-item planning-checklist-item" key={item.id}>
            <label className="planning-checklist-text">Pendência {index + 1}<input value={item.label} maxLength={500}
              onChange={event => update({ checklist: checklist.map(entry => entry.id === item.id ? { ...item, label: event.target.value } : entry) })} /></label>
            <div className="planning-checklist-controls">
              <label><input type="checkbox" checked={item.done} aria-label={`Concluir pendência ${index + 1}`}
                onChange={event => update({ checklist: checklist.map(entry => entry.id === item.id ? { ...item, done: event.target.checked } : entry) })} /> Concluída</label>
              <button className="production-button" type="button" disabled={index === 0} aria-label={`Subir pendência ${index + 1}`} onClick={() => move(index, -1)}>Subir</button>
              <button className="production-button" type="button" disabled={index === checklist.length - 1} aria-label={`Descer pendência ${index + 1}`} onClick={() => move(index, 1)}>Descer</button>
              <button className="production-button is-danger" type="button" aria-label={`Remover pendência ${index + 1}`}
                onClick={() => update({ checklist: checklist.filter(entry => entry.id !== item.id) })}>Remover</button>
            </div>
          </li>)}
        </ol>}
        <button className="production-button planning-align-start" type="button" disabled={checklist.length >= 100}
          onClick={() => update({ checklist: [...checklist, { id: crypto.randomUUID(), label: '', done: false }] })}>Adicionar pendência</button>
      </fieldset>
    </section>

    <div className="planning-editor-actions">
      <span aria-live="polite">{dirty ? 'Alterações pendentes' : 'Revisão atual salva'}</span>
      <div className="production-actions">
        {dirty && <button className="production-button" type="button" disabled={disabled} onClick={onDiscard}>Descartar rascunho</button>}
        <button className="production-button is-primary" type="submit" disabled={disabled || !dirty}>Salvar nova revisão</button>
      </div>
    </div>
  </form>
}
