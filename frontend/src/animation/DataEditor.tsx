import { useState } from 'react'
import { asArr, asObj } from './documentModel'
import type { Obj } from './documentModel'
import type { FieldContext } from './PropsForm'
import { sourceOrigins } from '../shared/SourceTitle'

/**
 * Minimal editor of the document's `data[]` series (DataSound needs them).
 * Points are typed as "x, y" lines; the text only reaches the document when
 * every line is a pair of finite numbers. Anything else stays in the textarea
 * with an error: the Studio never guesses a value. The validator still checks
 * the rest (x strictly increasing, 2–2000 points, mandatory source: a web page,
 * or a document or calculation of one's own, where one point is enough).
 */

type Props = {
  data: unknown
  onChange: (next: unknown[] | undefined) => void
  context: FieldContext
  referenced: Set<string>
  /** A document of version 1 only takes a web page as a source. */
  pagesOnly: boolean
}

// accessedAt is a date the person confirms; today's date is only a starting value.
function todayIso() {
  return new Date().toISOString().slice(0, 10)
}

function pointsText(points: unknown) {
  return asArr(points).map(point => asArr(point).map(value => String(value)).join(', ')).join('\n')
}

function parsePoints(text: string): { ok: true; points: number[][] } | { ok: false; error: string } {
  const points: number[][] = []
  const lines = text.split(/\r?\n/)
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index].trim()
    if (!line) continue
    const parts = line.split(/[;,\t]|\s+/).filter(Boolean)
    const values = parts.map(Number)
    if (parts.length !== 2 || values.some(value => !Number.isFinite(value))) {
      return { ok: false, error: 'Linha ' + (index + 1) + ': use "x, y" com dois números (ponto como separador decimal).' }
    }
    points.push(values)
  }
  return { ok: true, points }
}

function PointsField({ series, pointer, onChange, context }: { series: Obj; pointer: string; onChange: (points: number[][]) => void; context: FieldContext }) {
  const source = pointsText(series.points)
  const [draft, setDraft] = useState<{ base: string; text: string } | null>(null)
  // A draft only survives while the document still holds the points it started from.
  const text = draft && draft.base === source ? draft.text : source
  const parsed = parsePoints(text)
  const issues = context.issuesAt(pointer)
  return <label className="animation-field">
    <span className="animation-field-label">Pontos (x, y por linha)</span>
    <textarea rows={6} value={text} data-pointer={pointer} aria-invalid={!parsed.ok || issues.length > 0} spellCheck={false}
      onChange={event => {
        const next = parsePoints(event.target.value)
        // Keep what the person typed ("9." stays "9.") while the document
        // holds the parsed numbers: the draft's base is the text those
        // numbers will produce.
        setDraft({ base: next.ok ? pointsText(next.points) : source, text: event.target.value })
        if (next.ok) onChange(next.points)
      }} />
    <span className="animation-muted">{parsed.ok ? parsed.points.length + ' pontos' : <strong role="alert">{parsed.error}</strong>}</span>
  </label>
}

export default function DataEditor({ data, onChange, context, referenced, pagesOnly }: Props) {
  const series = asArr(data)
  const update = (index: number, patch: (item: Obj) => Obj) => onChange(series.map((item, i) => (i === index ? patch({ ...asObj(item) }) : item)))
  const setField = (index: number, field: string, value: unknown) => update(index, item => {
    if (value === undefined) delete item[field]
    else item[field] = value
    return item
  })
  const setSource = (index: number, field: string, value: string) => update(index, item => {
    const source = { ...asObj(item.source) }
    if (value === '' && field === 'title') delete source.title
    else source[field] = value
    item.source = source
    return item
  })
  /** A web page has a URL; a document or a calculation has a note in its place. */
  const setOrigin = (index: number, origin: string) => update(index, item => {
    const { url, origin: _, note, ...source } = asObj(item.source)
    item.source = origin === '' ? { ...source, url: url ?? '' } : { ...source, origin, note: note ?? '' }
    return item
  })
  const add = () => {
    const ids = new Set(series.map(item => asObj(item).id))
    let n = series.length + 1
    while (ids.has('serie-' + n)) n++
    onChange([...series, {
      id: 'serie-' + n,
      label: 'Série ' + n,
      curve: 'linear',
      points: [],
      source: { publisher: '', url: '', accessedAt: todayIso() },
    }])
  }

  const text = (index: number, field: string, label: string, value: unknown, options: { optional?: boolean; source?: boolean } = {}) => {
    const pointer = '/data/' + index + (options.source ? '/source/' : '/') + field
    const issues = context.issuesAt(pointer)
    return <label className="animation-field">
      <span className="animation-field-label">{label}{!options.optional && <abbr title="obrigatório"> *</abbr>}</span>
      <input type="text" value={typeof value === 'string' ? value : ''} data-pointer={pointer} aria-invalid={issues.length > 0}
        onChange={event => options.source ? setSource(index, field, event.target.value)
          : setField(index, field, event.target.value === '' && options.optional ? undefined : event.target.value)} />
      {issues.map((issue, i) => <span key={i} className="animation-field-issue"><code>{issue.code}</code> {issue.message}</span>)}
    </label>
  }

  return <div className="animation-data" data-pointer="/data" tabIndex={-1}>
    <p className="animation-muted">Séries usadas pelos templates de dados (dataRef). Cada série precisa de fonte com publicador, data de acesso e o endereço da página; se a fonte é um documento ou uma conta própria, uma nota no lugar do endereço. Dado sem fonte é rejeitado.</p>
    {series.map((raw, index) => {
      const item = asObj(raw)
      const source = asObj(item.source)
      const id = typeof item.id === 'string' ? item.id : ''
      return <fieldset key={index} className="animation-series">
        <legend>{id || 'Série ' + (index + 1)}{referenced.has(id) ? '' : ' · sem uso'}</legend>
        <div className="animation-grid-2">
          {text(index, 'id', 'ID (slug)', item.id)}
          {text(index, 'label', 'Rótulo', item.label)}
          {text(index, 'unit', 'Unidade', item.unit, { optional: true })}
          <label className="animation-field">
            <span className="animation-field-label">Curva</span>
            <select value={typeof item.curve === 'string' ? item.curve : ''} data-pointer={'/data/' + index + '/curve'}
              onChange={event => setField(index, 'curve', event.target.value === '' ? undefined : event.target.value)}>
              <option value="">(padrão: linear)</option>
              <option value="linear">linear</option>
              <option value="step">step</option>
            </select>
          </label>
        </div>
        <PointsField series={item} pointer={'/data/' + index + '/points'} context={context} onChange={points => setField(index, 'points', points)} />
        <div className="animation-grid-2" data-pointer={'/data/' + index + '/source'} tabIndex={-1}>
          {text(index, 'publisher', 'Fonte: publicador', source.publisher, { source: true })}
          {text(index, 'title', 'Fonte: título', source.title, { source: true, optional: true })}
          {(!pagesOnly || 'origin' in source) && <label className="animation-field">
            <span className="animation-field-label">Fonte: tipo</span>
            <select value={typeof source.origin === 'string' ? source.origin : ''} data-pointer={'/data/' + index + '/source/origin'}
              onChange={event => setOrigin(index, event.target.value)}>
              <option value="">Página da internet</option>
              {Object.entries(sourceOrigins).map(([origin, name]) => <option key={origin} value={origin}>{name[0].toUpperCase() + name.slice(1)}</option>)}
            </select>
          </label>}
          {'origin' in source
            ? text(index, 'note', source.origin === 'calculation' ? 'Fonte: a conta feita' : 'Fonte: qual documento e onde está', source.note, { source: true })
            : text(index, 'url', 'Fonte: URL', source.url, { source: true })}
          {text(index, 'accessedAt', 'Fonte: acessado em (AAAA-MM-DD)', source.accessedAt, { source: true })}
        </div>
        <button type="button" onClick={() => {
          if (referenced.has(id) && !window.confirm('A série "' + id + '" é usada por cenas. Remover mesmo assim?')) return
          const next = series.filter((_, i) => i !== index)
          onChange(next.length ? next : undefined)
        }}>Remover série</button>
      </fieldset>
    })}
    <button type="button" onClick={add} disabled={series.length >= 32}>Adicionar série</button>
  </div>
}
