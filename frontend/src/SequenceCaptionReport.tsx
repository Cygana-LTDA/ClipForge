import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { request } from './projectMedia'
import { readCaptionLayout } from './sequenceAssembly'
import type { CaptionLayout, CaptionPosition } from './sequenceAssembly'
import type { FrameFormat } from './frameFormats'
import { restingCaption } from './sequenceFormat'
import { useSequenceScreen } from './useSequenceScreen'

type TextProfile = {
  left: number; top: number; right: number; bottom: number
  maxWidth: number; maxHeight: number; maxCharactersPerSecond: number; minFrames: number
}
type Bounds = { x: number; y: number; width: number; height: number }
type CueReport = {
  itemId: string; text: string; startFrame: number; endFrame: number; charactersPerSecond: number
  maxWidth: number; maxHeight: number; bounds: Bounds | null; previewFrame: number
  findings: { code: string; frame: number; relatedItemId?: string }[]
  proposal: { operation: CaptionLayout; previewFrame: number; bounds: Bounds | null; remainingGeometryFindings: string[] } | null
}
type TextReport = {
  startFrame: number; endFrame: number; profile: TextProfile; omittedCaptions: number; omittedTitleSamples: number
  captions: CueReport[]; titles: { itemId: string; text: string; bounds: Bounds | null }[]
}
export type StageCaptionLayout = (operation: CaptionLayout, frame: number) => boolean

const labels: Record<string, string> = {
  width: 'Largura excessiva', height: 'Altura excessiva', fast: 'Leitura rápida', short: 'Exibição curta',
  title_overlap: 'Choque com título', controls: 'Área estimada dos controles', edge: 'Texto no limite do quadro',
  not_visible: 'Nenhum pixel de legenda visível', simultaneous_captions: 'Legendas simultâneas',
  sample_limit: 'Medição parcial',
}
// The area keeps at least 120 px on each side, as the API asks.
const profileFields = ({ width, height }: FrameFormat): { key: keyof TextProfile; label: string; min: number; max: number; step?: number }[] => [
  { key: 'left', label: 'Limite esquerdo', min: 0, max: width - 120 },
  { key: 'right', label: 'Limite direito', min: 120, max: width },
  { key: 'top', label: 'Limite superior', min: 0, max: height - 120 },
  { key: 'bottom', label: 'Limite inferior', min: 120, max: height },
  { key: 'maxWidth', label: 'Largura máxima da legenda', min: 24, max: width },
  { key: 'maxHeight', label: 'Altura máxima da legenda', min: 24, max: height },
  { key: 'maxCharactersPerSecond', label: 'Caracteres por segundo', min: 1, max: 100, step: 0.1 },
  { key: 'minFrames', label: 'Duração mínima em quadros', min: 1, max: 900 },
]

export function TextProfileFields({ path }: { path: string }) {
  const { format } = useSequenceScreen()
  const [custom, setCustom] = useState(false)
  const [profile, setProfile] = useState<TextProfile | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!custom || profile) return
    const controller = new AbortController()
    void request<{ textLegibility: { profile: TextProfile } }>(path, { signal: controller.signal })
      .then(result => setProfile(result.textLegibility.profile))
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [custom, profile, path])
  // The API only has the profile of the vertical networks: on another screen the areas are the ones of the format.
  const { textArea, captionArea } = format
  const start = profile && textArea && captionArea ? { ...profile, ...textArea,
    maxWidth: captionArea.right - captionArea.left, maxHeight: captionArea.bottom - captionArea.top } : profile
  return <div className="assembly-fields">
    <p>A zona dos controles é uma estimativa local no quadro de {format.width} × {format.height}.</p>
    <label className="assembly-check"><input type="checkbox" name="customTextProfile" checked={custom}
      onChange={event => { setCustom(event.target.checked); setError('') }} /> Ajustar perfil desta revisão</label>
    {custom && (error ? <p role="alert">{error}</p> : !start ? <p role="status">Carregando perfil…</p> :
      <fieldset className="assembly-pair" aria-label="Perfil local de legibilidade">
        {profileFields(format).map(field => <label key={field.key}>{field.label}<input type="number" name={field.key}
          defaultValue={start[field.key]} min={field.min} max={field.max} step={field.step ?? 1} required /></label>)}
      </fieldset>)}
  </div>
}

export function SequenceCaptionReport({ path, stage }: { path: string; stage?: StageCaptionLayout }) {
  const [report, setReport] = useState<TextReport | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<TextReport>(path, { signal: controller.signal }).then(setReport)
      .catch((reason: Error) => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [path])
  if (error) return <p role="alert">{error}</p>
  if (!report) return <p role="status">Carregando caixas renderizadas…</p>
  const { profile } = report
  const flagged = report.captions.filter(cue => cue.findings.length)
  const checked = report.captions.filter(cue => !cue.findings.length)
  const titles = new Map(report.titles.map(title => [title.itemId, title.text]))
  return <div className="sequence-caption-report">
    <p>Quadros {report.startFrame}–{report.endFrame} (fim exclusivo) · {report.captions.length} legenda(s) medida(s) · {flagged.length} com aviso.</p>
    <p>Área segura estimada de ({profile.left}, {profile.top}) a ({profile.right}, {profile.bottom}) px ·
      até {profile.maxWidth} × {profile.maxHeight} px e {profile.maxCharactersPerSecond} caracteres/s.</p>
    {(report.omittedCaptions > 0 || report.omittedTitleSamples > 0) && <p role="status">
      Janela parcial. {report.omittedCaptions} legenda(s) e {report.omittedTitleSamples} amostra(s) de título omitidas.
      Reduza a janela para inspecionar os demais quadros.
    </p>}
    {flagged.map(cue => <CaptionFinding key={cue.itemId} cue={cue} titles={titles} stage={stage} />)}
    {checked.length > 0 && <details><summary>Legendas sem aviso ({checked.length})</summary>
      <ul>{checked.map(cue => <li key={cue.itemId}>{cue.startFrame}–{cue.endFrame} · {cue.maxWidth} × {cue.maxHeight} px · {cue.text}</li>)}</ul>
    </details>}
    {report.titles.length > 0 && <details><summary>Títulos medidos ({report.titles.length})</summary>
      <ul>{report.titles.map(title => <li key={title.itemId}>{title.text} · {describeBounds(title.bounds)}</li>)}</ul>
    </details>}
  </div>
}

const describeBounds = (bounds: Bounds | null) => bounds
  ? '(' + bounds.x + ', ' + bounds.y + ') · ' + bounds.width + ' × ' + bounds.height + ' px'
  : 'sem caixa visível'

function CaptionFinding({ cue, titles, stage }: { cue: CueReport; titles: Map<string, string>; stage?: StageCaptionLayout }) {
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const proposal = cue.proposal
  const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!proposal || !stage) return
    setNotice('')
    setError('')
    try {
      const operation = readCaptionLayout(new FormData(event.currentTarget), proposal.operation.segmentId, proposal.operation.cueId)
      if (!stage(operation, proposal.previewFrame)) throw new Error('Conclua o lote atual ou libere espaço para adicionar a sugestão.')
      setNotice('Sugestão adicionada à montagem.')
    } catch (reason) { setError((reason as Error).message) }
  }
  return <details className="sequence-caption-finding">
    <summary>{cue.startFrame}–{cue.endFrame} · {cue.findings.map(finding => labels[finding.code] ?? finding.code).join(', ')}</summary>
    <p className="sequence-caption-literal">{cue.text}</p>
    <p>{describeBounds(cue.bounds)} · {number.format(cue.charactersPerSecond)} caracteres/s</p>
    <ul>{cue.findings.map(finding => <li key={finding.code}>{labels[finding.code] ?? finding.code} · quadro {finding.frame}
      {finding.relatedItemId && titles.has(finding.relatedItemId) && ' · ' + titles.get(finding.relatedItemId)}
    </li>)}</ul>
    {proposal && <>
      <p>Caixa prevista após a sugestão · {describeBounds(proposal.bounds)}
        {!!proposal.remainingGeometryFindings.length && ' · Avisos restantes: ' +
          proposal.remainingGeometryFindings.map(code => labels[code] ?? code).join(', ')}.</p>
      {stage ? <form className="assembly-fields" onSubmit={submit}>
        <CaptionLayoutFields text={proposal.operation.text ?? cue.text} position={proposal.operation.position} />
        <button type="submit" className="secondary">Adicionar sugestão ao lote</button>
      </form> : <p>Defina esta versão como atual para editar a sugestão.</p>}
    </>}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert">{error}</p>}
  </details>
}

export function CaptionLayoutFields({ text, position, allowClear }: { text: string; position?: CaptionPosition; allowClear?: boolean }) {
  const { format } = useSequenceScreen()
  const resting = restingCaption(format)
  const [placement, setPlacement] = useState(position ? 'set' : 'keep')
  return <>
    <label>Quebras da legenda<textarea name="layoutText" defaultValue={text} required maxLength={500} /></label>
    <label>Posição da legenda<select name="layoutPlacement" value={placement} onChange={event => setPlacement(event.target.value)}>
      <option value="keep">Manter posição atual</option>
      <option value="set">Usar coordenadas</option>
      {allowClear && <option value="clear">Voltar à posição do estilo</option>}
    </select></label>
    {placement === 'set' && <div className="assembly-pair">
      <label>Âncora X (px)<input name="layoutX" type="number" min="0" max={format.width} step="any" defaultValue={position?.x ?? resting.x} required /></label>
      <label>Âncora Y (px)<input name="layoutY" type="number" min="0" max={format.height} step="any" defaultValue={position?.y ?? resting.y} required /></label>
    </div>}
  </>
}
