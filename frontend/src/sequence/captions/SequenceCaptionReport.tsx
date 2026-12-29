import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { request } from '../../shared/projectMedia'
import { readCaptionLayout } from './sequenceCaptionForms'
import type { CaptionLayout, CaptionPosition } from '../base/sequenceAssembly'
import type { FrameFormat } from '../../shared/frameFormats'
import { restingCaption } from '../base/sequenceFormat'
import type { TextProfile } from '../base/sequenceFormat'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { TimeField } from '../base/SequenceTimeFields'
import { clockText, spanText } from '../base/sequenceTime'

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
  title_overlap: 'Choque com título', controls: 'Embaixo dos botões do aplicativo', edge: 'Texto na borda da imagem',
  not_visible: 'A legenda não aparece', simultaneous_captions: 'Legendas simultâneas',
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
]

export function TextProfileFields({ path }: { path: string }) {
  const { format, limits } = useSequenceScreen()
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
  // The general profile is that of the vertical networks.
  const start = limits?.textLegibility ?? profile
  return <div className="assembly-fields">
    <p>O lugar dos botões do aplicativo é uma estimativa, numa tela de {format.width} × {format.height} pontos.</p>
    <label className="assembly-check"><input type="checkbox" name="customTextProfile" checked={custom}
      onChange={event => { setCustom(event.target.checked); setError('') }} /> Usar outros limites</label>
    {custom && (error ? <p role="alert">{error}</p> : !start ? <p role="status">Carregando os limites…</p> :
      <fieldset className="assembly-pair" aria-label="Limites para ler a legenda">
        {profileFields(format).map(field => <label key={field.key}>{field.label}<input type="number" name={field.key}
          defaultValue={start[field.key]} min={field.min} max={field.max} step={field.step ?? 1} required /></label>)}
        <TimeField label="Tempo mínimo na tela" name="minFrames" initial={start.minFrames} min={1} max={900} />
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
  if (!report) return <p role="status">Carregando as medidas…</p>
  const { profile } = report
  const flagged = report.captions.filter(cue => cue.findings.length)
  const checked = report.captions.filter(cue => !cue.findings.length)
  const titles = new Map(report.titles.map(title => [title.itemId, title.text]))
  return <div className="sequence-caption-report">
    <p>De {spanText(report.startFrame, report.endFrame)} · {report.captions.length} legenda(s) medida(s) · {flagged.length} com aviso.</p>
    <details className="technical"><summary>Detalhes técnicos</summary><p>Área segura estimada de ({profile.left}, {profile.top}) a ({profile.right}, {profile.bottom}) px ·
      até {profile.maxWidth} × {profile.maxHeight} px e {profile.maxCharactersPerSecond} caracteres/s.</p></details>
    {(report.omittedCaptions > 0 || report.omittedTitleSamples > 0) && <p role="status">
      Ficaram de fora {report.omittedCaptions} legenda(s) e {report.omittedTitleSamples} medida(s) de título.
      Escolha um pedaço menor do vídeo para conferir o resto.
    </p>}
    {flagged.map(cue => <CaptionFinding key={cue.itemId} cue={cue} titles={titles} stage={stage} />)}
    {checked.length > 0 && <details><summary>Legendas sem aviso ({checked.length})</summary>
      <ul>{checked.map(cue => <li key={cue.itemId}>{spanText(cue.startFrame, cue.endFrame)} · {cue.maxWidth} × {cue.maxHeight} px · {cue.text}</li>)}</ul>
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
      if (!stage(operation, proposal.previewFrame)) throw new Error('Aplique ou tire as mudanças que esperam antes de usar a sugestão.')
      setNotice('Sugestão na lista de mudanças. Falta aplicar.')
    } catch (reason) { setError((reason as Error).message) }
  }
  return <details className="sequence-caption-finding">
    <summary>{spanText(cue.startFrame, cue.endFrame)} · {cue.findings.map(finding => labels[finding.code] ?? finding.code).join(', ')}</summary>
    <p className="sequence-caption-literal">{cue.text}</p>
    <p>{describeBounds(cue.bounds)} · {number.format(cue.charactersPerSecond)} caracteres/s</p>
    <ul>{cue.findings.map(finding => <li key={finding.code}>{labels[finding.code] ?? finding.code} · em {clockText(finding.frame)}
      {finding.relatedItemId && titles.has(finding.relatedItemId) && ' · ' + titles.get(finding.relatedItemId)}
    </li>)}</ul>
    {proposal && <>
      <p>Como fica com a sugestão · {describeBounds(proposal.bounds)}
        {!!proposal.remainingGeometryFindings.length && ' · Avisos restantes: ' +
          proposal.remainingGeometryFindings.map(code => labels[code] ?? code).join(', ')}.</p>
      {stage ? <form className="assembly-fields" onSubmit={submit}>
        <CaptionLayoutFields text={proposal.operation.text ?? cue.text} position={proposal.operation.position} />
        <button type="submit" className="secondary">Usar esta sugestão</button>
      </form> : <p>Volte a esta versão para usar a sugestão.</p>}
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
    <label>Texto, com as linhas onde você quiser<textarea name="layoutText" defaultValue={text} required maxLength={500} /></label>
    <label>Onde fica<select name="layoutPlacement" value={placement} onChange={event => setPlacement(event.target.value)}>
      <option value="keep">Onde está agora</option>
      <option value="set">Em outro lugar</option>
      {allowClear && <option value="clear">No lugar normal da legenda</option>}
    </select></label>
    {placement === 'set' && <div className="assembly-pair">
      <label>Da esquerda (0 a {format.width})<input name="layoutX" type="number" min="0" max={format.width} step="any" defaultValue={position?.x ?? resting.x} required /></label>
      <label>Do alto (0 a {format.height})<input name="layoutY" type="number" min="0" max={format.height} step="any" defaultValue={position?.y ?? resting.y} required /></label>
    </div>}
  </>
}
