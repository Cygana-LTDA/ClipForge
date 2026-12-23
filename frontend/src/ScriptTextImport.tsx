import { useEffect, useRef, useState } from 'react'
import { previewScript, readResearchRevision } from './productionEditorialApi'
import type { ResearchClaim, ScriptDetail, ScriptDocument, ScriptParagraph, ScriptPreview, ScriptSection } from './productionEditorialApi'

const sections = [
  { kind: 'hook', title: 'Gancho' },
  { kind: 'development', title: 'Desenvolvimento' },
  { kind: 'payoff', title: 'Desfecho' },
  { kind: 'conclusion', title: 'Conclusão' },
] as const
const classifications = { editorial: 'Editorial', factual: 'Factual', hypothesis: 'Hipótese', dramatization: 'Dramatização' }
const claimType = { editorial: null, factual: 'verified', hypothesis: 'hypothesis', dramatization: 'creative' }

async function readText(file: File) {
  if (file.size > 2 * 1024 * 1024) throw new Error('Escolha um arquivo de texto de até 2 MiB.')
  const bytes = new Uint8Array(await file.arrayBuffer())
  const encoding = bytes[0] === 0xff && bytes[1] === 0xfe ? 'utf-16le'
    : bytes[0] === 0xfe && bytes[1] === 0xff ? 'utf-16be' : 'utf-8'
  let value: string
  try { value = new TextDecoder(encoding, { fatal: true }).decode(bytes) }
  catch { throw new Error('Salve o arquivo como texto UTF-8 ou UTF-16 com marca de codificação.') }
  const hasBinaryControls = Array.from(value).some(char => char.charCodeAt(0) < 32 && !['\t', '\n', '\r'].includes(char))
  if (hasBinaryControls || !value.trim())
    throw new Error('O arquivo precisa conter texto legível.')
  return value.replace(/\r\n?/g, '\n')
}

type Structure = 'free' | 'blocks'

/** Free structure: a line starting with "# " opens a new block, and everything before the first one is a block too. */
function freeSections(text: string) {
  const found: { title: string; text: string }[] = []
  for (const line of text.split('\n')) {
    const heading = /^#\s+(.+)$/.exec(line)
    if (heading) found.push({ title: heading[1].trim().slice(0, 160), text: '' })
    else if (found.length) found[found.length - 1].text += `${line}\n`
    else if (line.trim()) found.push({ title: 'Roteiro', text: `${line}\n` })
  }
  return found.map(section => ({ ...section, kind: 'section' as const }))
}

type DraftParagraph = Omit<ScriptParagraph, 'kind'> & { kind: ScriptParagraph['kind'] | '' }
type DraftSection = Omit<ScriptSection, 'paragraphs'> & { paragraphs: DraftParagraph[] }

export default function ScriptTextImport({ state, disabled, onApply }: {
  state: ScriptDetail; disabled: boolean; onApply: (payload: string) => Promise<boolean>;
}) {
  const [source, setSource] = useState('')
  const [title, setTitle] = useState('')
  // Must be the approved brief's language; the API refuses a mismatch (script_language_mismatch).
  const [language, setLanguage] = useState<ScriptDocument['language']>('en')
  const [structure, setStructure] = useState<Structure>('free')
  const [freeText, setFreeText] = useState('')
  const [blocks, setBlocks] = useState<string[]>(['', '', '', ''])
  const [draft, setDraft] = useState<DraftSection[]>()
  const [claims, setClaims] = useState<ResearchClaim[]>([])
  const [preview, setPreview] = useState<{ response: ScriptPreview; payload: string }>()
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function load(file: File) {
    setDraft(undefined); setPreview(undefined); setFeedback(''); setBusy(true)
    try {
      const value = await readText(file)
      setSource(value)
      setFreeText(value.trim())
      setTitle(file.name.replace(/\.[^.]+$/, '').slice(0, 160))
      const paragraphs = value.trim().split(/\n[ \t]*\n+/)
      setBlocks(paragraphs.length >= 4 ? [paragraphs[0], paragraphs.slice(1, -2).join('\n\n'), ...paragraphs.slice(-2)] : ['', '', '', ''])
    } catch (error) { setSource(''); setFeedback((error as Error).message) }
    finally { setBusy(false) }
  }

  async function prepare() {
    if (!state.researchRevisionId) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true); setFeedback(''); setPreview(undefined)
    try {
      const parts = structure === 'free' ? freeSections(freeText) : sections.map((section, index) => ({ ...section, text: blocks[index] }))
      const nextDraft = parts.map(({ text, ...section }) => ({
        ...section, id: crypto.randomUUID(),
        paragraphs: text.trim().split(/\n[ \t]*\n+/).filter(Boolean).map(text => ({
          id: crypto.randomUUID(), text, kind: '' as const, claimIds: [], pauseAfterMilliseconds: 0,
        })),
      }))
      const count = nextDraft.reduce((sum, section) => sum + section.paragraphs.length, 0)
      if (!title.trim() || count > 200 || nextDraft.length < 1 || nextDraft.length > 40 || nextDraft.some(section => !section.paragraphs.length))
        throw new Error(structure === 'free' ? 'Preencha o título e o texto: de 1 a 40 blocos, nenhum vazio, com até 200 parágrafos no total.'
          : 'Preencha o título e os quatro blocos, com até 200 parágrafos no total.')
      const research = await readResearchRevision(state.productionProjectId, state.researchRevisionId, controller.signal)
      if (controller.signal.aborted) return
      setClaims(research.document.claims); setDraft(nextDraft)
    } catch (error) { if (!controller.signal.aborted) setFeedback((error as Error).message) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }

  function update(sectionId: string, paragraph: DraftParagraph) {
    setPreview(undefined)
    setDraft(current => current?.map(section => section.id === sectionId
      ? { ...section, paragraphs: section.paragraphs.map(item => item.id === paragraph.id ? paragraph : item) }
      : section))
  }

  async function validate() {
    if (!draft || draft.some(section => section.paragraphs.some(paragraph => !paragraph.kind))) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true); setFeedback(''); setPreview(undefined)
    try {
      const payload = JSON.stringify({
        contract: 'clipforge.script-import', version: 2, productionProjectId: state.productionProjectId,
        briefRevisionId: state.briefRevisionId, researchRevisionId: state.researchRevisionId,
        expectedRevisionId: state.currentRevisionId,
        document: { title: title.trim(), language, sections: draft, glossary: [], ...(structure === 'free' && { structure }) },
      })
      const response = await previewScript(state.productionProjectId, payload, controller.signal)
      if (!controller.signal.aborted) setPreview({ response, payload })
    } catch (error) { if (!controller.signal.aborted) setFeedback((error as Error).message) }
    finally { if (!controller.signal.aborted) setBusy(false) }
  }

  const locked = disabled || busy || !state.capabilities.canImport
  return <details className="editorial-collapsible">
    <summary>Importar roteiro de texto</summary>
    <fieldset className="production-form" disabled={locked}>
      <label>Arquivo de texto<input type="file" onChange={event => {
        const file = event.target.files?.[0]
        event.target.value = ''
        if (file) void load(file)
      }} /></label>
      {source && <>
        <label>Título do roteiro<input value={title} maxLength={160} onChange={event => {
          setTitle(event.target.value); setPreview(undefined)
        }} /></label>
        <label>Idioma do roteiro<select value={language} onChange={event => {
          setLanguage(event.target.value === 'pt-BR' ? 'pt-BR' : 'en'); setPreview(undefined)
        }}><option value="en">Inglês</option><option value="pt-BR">Português (Brasil)</option></select></label>
        <details><summary>Consultar texto original</summary><textarea value={source} readOnly rows={6} aria-label="Texto original" /></details>
        {!draft && <>
          <label>Estrutura do roteiro<select value={structure} onChange={event => setStructure(event.target.value === 'blocks' ? 'blocks' : 'free')}>
            <option value="free">Livre</option><option value="blocks">Gancho, desenvolvimento, desfecho e conclusão</option></select></label>
          <p>{structure === 'free' ? 'Comece cada bloco com uma linha “# Título”. Sem título, o texto vira um bloco só.' : 'Organize o texto nos quatro blocos.'} Separe
            os parágrafos com uma linha em branco.</p>
          {structure === 'free' && <label>Texto do roteiro<textarea value={freeText} rows={14} onChange={event => setFreeText(event.target.value)} /></label>}
          {structure === 'blocks' && sections.map((section, index) => <label key={section.kind}>{section.title}
            <textarea value={blocks[index]} rows={4} onChange={event =>
              setBlocks(current => current.map((value, position) => position === index ? event.target.value : value))} />
          </label>)}
          <button type="button" className="production-button" onClick={() => void prepare()}>Classificar parágrafos</button>
        </>}
        {draft && <>
          <p>Classifique cada parágrafo. Para conteúdo factual, vincule as afirmações verificadas que sustentam o texto.</p>
          {draft.map(section => <section key={section.id}>
            <h3>{section.title}</h3>
            <ol className="editorial-entries">
              {section.paragraphs.map((paragraph, index) => <li key={paragraph.id}>
                <p lang={language}>{paragraph.text}</p>
                <label>Classificação de {section.title}, parágrafo {index + 1}
                  <select value={paragraph.kind} onChange={event =>
                    update(section.id, { ...paragraph, kind: event.target.value as DraftParagraph['kind'], claimIds: [] })}>
                    <option value="">Escolher</option>
                    {Object.entries(classifications).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                  </select>
                </label>
                {paragraph.kind && claimType[paragraph.kind] && <fieldset>
                  <legend>Afirmações do dossiê</legend>
                  {claims.filter(claim => claim.classification === claimType[paragraph.kind as ScriptParagraph['kind']]).map(claim =>
                    <label key={claim.id}><input type="checkbox" checked={paragraph.claimIds.includes(claim.id)}
                      onChange={event => update(section.id, { ...paragraph, claimIds: event.target.checked
                        ? [...paragraph.claimIds, claim.id] : paragraph.claimIds.filter(id => id !== claim.id) })} /> {claim.text}</label>)}
                  {paragraph.kind === 'factual' && !claims.some(claim => claim.classification === 'verified') &&
                    <p>O dossiê aprovado ainda não contém afirmações verificadas.</p>}
                </fieldset>}
              </li>)}
            </ol>
          </section>)}
          <div className="production-actions">
            <button type="button" className="production-button" onClick={() => { setDraft(undefined); setPreview(undefined) }}>Voltar aos blocos</button>
            <button type="button" className="production-button" disabled={draft.some(section => section.paragraphs.some(paragraph => !paragraph.kind))}
              onClick={() => void validate()}>Validar roteiro de texto</button>
          </div>
        </>}
        {preview && <div role="region" aria-label="Prévia do roteiro de texto">
          <p>Revisão {preview.response.nextRevisionNumber} · {preview.response.duration.wordCount} palavras. A aprovação editorial ocorre após a importação.</p>
          <button type="button" className="production-button is-primary" onClick={() => void onApply(preview.payload)}>Importar revisão para análise</button>
        </div>}
      </>}
    </fieldset>
    {busy && <p role="status">Preparando roteiro…</p>}
    {feedback && <p role="alert">{feedback}</p>}
  </details>
}
