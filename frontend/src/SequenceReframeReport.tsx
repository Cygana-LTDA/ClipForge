import { useEffect, useState } from 'react'
import { API, request } from './projectMedia'
import type { Operation } from './sequenceAssembly'
import SourceStage from './SourceStage'
import { regionBetween } from './sequenceFraming'
import type { RegionPercent } from './sequenceFraming'
import { whyRefused } from './sequenceFormat'
import { describeCamera, describeEnlargement } from './sequencePerson'
import type { PersonFraming } from './sequencePerson'
import { useSequenceScreen } from './useSequenceScreen'

type ReframeOperation = Extract<Operation, { op: 'finish-video' }>
export type StageReframe = (operation: ReframeOperation) => boolean
type Region = { x: number; y: number; width: number; height: number }
type Sample = { frame: number; region?: Region | null; confidence?: number | null; gap?: string | null }
type Evidence = { frame: number; source?: object | null; current: object; proposed?: object | null }
type Finding = {
  label?: string; itemId?: string; startFrame: number; endFrame: number
  status: 'safe' | 'gap' | 'proposal'; reason?: string; cuts: number[]
  samples: Sample[]; evidenceFrames: number[]; operation?: ReframeOperation
  /** Stretches of a followed path where the person was not seen or moved too fast. The end is exclusive. */
  review?: { startFrame: number; endFrame: number; reason: string }[]
  /** Only in the horizontal: why there is no window, in words that say what to do, and how much the window is enlarged. */
  message?: string; enlargement?: number
}
type Report = {
  method: string; minConfidence: number; omittedItems: number; omittedGaps: number; externalTextGeometryPreserved: boolean
  findings: Finding[]; evidence: Evidence[]
  /** Only in the horizontal: the choices, as they were used. */
  personFraming?: PersonFraming
}

const reasons: Record<string, string> = {
  'confidence-loss': 'O sinal facial falhou em parte da tomada. Confira os quadros e mantenha o enquadramento manual.',
  'incomplete-item': 'A janela cobre apenas parte do trecho. Analise o item inteiro ou divida-o na Montagem.',
  'overlapping-video': 'Há faixas de vídeo sobrepostas neste trecho. Revise a composição manualmente.',
  'transition-or-fade': 'O trecho tem transição ou fade de vídeo. Confira a emenda no enquadramento manual.',
  'internal-cut': 'Há uma possível troca de plano dentro do trecho. Confira as bordas e divida o trecho na Montagem antes de reanalisar.',
  'detector-unavailable': 'O detector local está indisponível. Confira a configuração do Python e NumPy ou marque uma região para um detalhe parado.',
  'unsupported-aspect': 'A proporção da origem ficou fora da faixa de análise.',
  'manual-geometry': 'O enquadramento contém rotação, âncora personalizada, transparência ou movimento manual. Revise o trecho na Montagem.',
  'more-than-one': 'Há mais de uma pessoa possível. Marque uma região em volta de quem seguir.',
  'person-too-large': 'A pessoa não cabe na janela deste tamanho.',
  'subject-movement': 'A região variou demais para um enquadramento estático confiável.',
  'no-static-fit': 'As regiões observadas ficaram fora do mesmo enquadramento estático seguro.',
  'historical-projection': 'A conversão desta revisão histórica afetaria a projeção da faixa ou do texto. Confira a montagem manualmente.',
  'video-gap': 'O intervalo está sem cobertura de vídeo.',
  'no-video-item': 'A faixa ou o item selecionado está fora da janela analisada.',
}
const gaps: Record<string, string> = {
  'short-shot': 'Trecho curto para detectar um rosto',
  'no-face': 'Sem sinal facial confiável',
  'multiple-candidates': 'Mais de uma região candidata',
  'source-edge': 'Região próxima à borda do original',
  'subject-lost': 'A pessoa indicada não foi encontrada',
  'discontinuous-subject': 'A região mudou abruptamente entre amostras',
}
const reviewReasons: Record<string, string> = {
  'person-lost': 'a pessoa não foi vista',
  'more-than-one': 'há mais de uma pessoa possível',
  'fast-move': 'movimento rápido demais para a câmera',
  'person-outside': 'a pessoa sai do recorte',
  'seam-jump': 'a emenda pula',
}
const labels = { safe: 'Região visível nas amostras', gap: 'Revisão manual', proposal: 'Proposta estática' }
const percent = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 0 })
const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })

export function ReframeRegionFields({ projectId, seconds }: { projectId: string; seconds?: number }) {
  const [shown, setShown] = useState(false)
  const [region, setRegion] = useState<RegionPercent>({ x: 25, y: 25, width: 50, height: 50 })
  return <fieldset className="sequence-reframe-region">
    <legend>Região de interesse no original</legend>
    <label className="sequence-audio-check"><input type="checkbox" name="useReframeRegion" checked={shown}
      onChange={event => setShown(event.target.checked)} /> Indicar uma região</label>
    <p>Sozinha, a região protege um detalhe parado. Com «seguir a pessoa», ela marca quem seguir no primeiro quadro do item.</p>
    {shown && seconds !== undefined && <div className="sequence-reframe-pick">
      <SourceStage projectId={projectId} seconds={seconds} label="Primeiro quadro do item no original. Arraste de um canto ao outro para marcar a região"
        onDrag={(_, at, first) => { const box = regionBetween(first, at); if (box) setRegion(box) }}>
        <span aria-hidden="true" className="sequence-reframe-outline" style={{ left: region.x + '%', top: region.y + '%',
          width: region.width + '%', height: region.height + '%' }} />
      </SourceStage>
      <p>Arraste de um canto ao outro em volta da pessoa ou do detalhe. Os campos abaixo mostram e aceitam os mesmos números.</p>
    </div>}
    {shown && <div className="sequence-reframe-fields">
      {([['x', 'Esquerda (%)'], ['y', 'Topo (%)'], ['width', 'Largura (%)'], ['height', 'Altura (%)']] as const)
        .map(([name, label]) => <label key={name}>{label}
          <input type="number" name={name} min={name === 'x' || name === 'y' ? 0 : 0.1}
            max="100" step="0.1" required value={region[name]} onChange={event => setRegion({ ...region, [name]: event.target.value === '' ? '' : Number(event.target.value) })} />
        </label>)}
    </div>}
  </fieldset>
}

export function SequenceReframeReport({ path, link, stage, prepareLegibility }: {
  path: string; link: string; stage?: StageReframe; prepareLegibility: () => void
}) {
  const { refused } = useSequenceScreen()
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<Report>(path + '/artifact', { signal: controller.signal }).then(setReport)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [path])
  if (error) return <p role="alert">{error}</p>
  if (!report) return <p role="status">Carregando reenquadramento…</p>
  const evidence = new Map(report.evidence.map(frame => [frame.frame, frame]))
  return <section className="sequence-reframe-report" aria-label="Resultado de reenquadramento">
    <p>{report.method === 'explicit-source-region-v1' ? 'Região fixa informada para o item.' :
      `Observações locais de uma pessoa por tomada. Limiar ${percent.format(report.minConfidence)}.`}</p>
    {report.personFraming && <p>Escolhas usadas: janela {number.format(report.personFraming.size)} · {describeCamera(report.personFraming)}.</p>}
    {report.omittedItems > 0 && <p role="status">{report.omittedItems} item(ns) fora do limite. Execute janelas menores.</p>}
    {report.omittedGaps > 0 && <p role="status">{report.omittedGaps} lacuna(s) fora do limite. Execute janelas menores.</p>}
    {report.findings.map((finding, index) =>
      <ReframeFinding key={`${finding.itemId ?? 'gap'}-${index}`} finding={finding} evidence={evidence}
        path={path} stage={stage} minConfidence={report.minConfidence} />)}
    <p>{report.externalTextGeometryPreserved && report.findings.some(finding => finding.operation) &&
      'A proposta conserva a geometria e os tempos das legendas e títulos da sequência. '}
      Confira contraste, sobreposição com o rosto e letreiros gravados no vídeo.</p>
    <div className="sequence-heading">
      {refused.reviews.has('text-legibility') ? <p>{whyRefused(refused, ['text-legibility'])}</p> :
        <button type="button" className="secondary" onClick={prepareLegibility}>Preparar revisão de legibilidade</button>}
      <a href={link}>Link do reenquadramento</a>
    </div>
  </section>
}

function ReframeFinding({ finding, evidence, path, stage, minConfidence }: {
  finding: Finding; evidence: Map<number, Evidence>; path: string; stage?: StageReframe; minConfidence: number
}) {
  const initial = finding.evidenceFrames.find(frame => finding.samples.some(sample => sample.frame === frame &&
    (finding.status === 'gap' ? sample.gap || (sample.confidence ?? 1) < minConfidence : sample.region))) ?? finding.evidenceFrames[0]
  const { refused, format } = useSequenceScreen()
  const closed = finding.operation && refused.operations.has(finding.operation.op)
  const [frame, setFrame] = useState(initial)
  const [message, setMessage] = useState('')
  const [imageError, setImageError] = useState(false)
  const entry = evidence.get(frame)
  const observation = finding.samples.find(sample => sample.frame === frame)
  const region = observation?.region
  const framing = finding.operation?.settings?.framing
  const settings = framing ? undefined : finding.operation?.settings?.keys
  // The horizontal always proposes a window, and one point is a camera that stays still.
  const still = format.name === 'horizontal' && framing?.points.length === 1
  return <details className="sequence-reframe-finding">
    <summary>{still ? 'Proposta com a câmera parada' : framing ? 'Proposta que segue a pessoa' : labels[finding.status]} · {finding.startFrame}–{finding.endFrame}{finding.label && ` · ${finding.label}`}</summary>
    {finding.reason && <p>{finding.message ?? reasons[finding.reason]}</p>}
    {finding.cuts.length > 0 && <p>Possíveis cortes nos quadros {finding.cuts.join(', ')}.</p>}
    {framing && <p>Tela cheia, {framing.points.length} ponto(s) de enquadramento.</p>}
    {finding.enlargement !== undefined && <p>{describeEnlargement(finding.enlargement)}</p>}
    {!!finding.review?.length && <>
      <p>Confira estes trechos antes de aceitar. Neles o recorte continua, mas pode não mostrar a pessoa:</p>
      <ul>{finding.review.map(mark => <li key={mark.startFrame}>Quadros {mark.startFrame}–{mark.endFrame}: {reviewReasons[mark.reason] ?? mark.reason}</li>)}</ul>
    </>}
    {settings && <p>Posição {number.format(settings.x[0].value)} px × {number.format(settings.y[0].value)} px ·
      escala {number.format(settings.scaleX[0].value)}×</p>}
    {entry && <label>Quadro de evidência
      <select value={frame} onChange={event => { setFrame(Number(event.target.value)); setImageError(false) }}>
        {finding.evidenceFrames.map(position => <option value={position} key={position}>{position}</option>)}
      </select>
    </label>}
    {observation?.confidence != null && <p>Sinal facial no quadro {frame} · {percent.format(observation.confidence)}</p>}
    {observation?.gap && <p>{gaps[observation.gap]}</p>}
    {entry && <div className="sequence-reframe-frames" key={frame}>
      {([['source', 'Origem'], ['current', 'Enquadramento atual'], ['proposed', 'Proposta']] as const)
        .filter(([side]) => entry[side]).map(([side, label]) => <figure key={side} data-side={side}>
          <figcaption>{label}</figcaption>
          <div>
            <img loading="lazy" src={`${API}${path}/reframing/frames/${frame}/${side}`}
              onError={() => setImageError(true)} alt={`${label}, quadro ${frame}`} />
            {side === 'source' && region && <span aria-hidden="true" className="sequence-reframe-outline"
              style={{ left: region.x * 100 + '%', top: region.y * 100 + '%',
                width: region.width * 100 + '%', height: region.height * 100 + '%' }} />}
          </div>
        </figure>)}
    </div>}
    {imageError && <p role="alert">Um quadro ficou indisponível. Execute a revisão novamente.</p>}
    {closed && <p>{whyRefused(refused, [finding.operation!.op])}</p>}
    {finding.operation && stage && !closed && <button type="button" className="secondary" disabled={imageError}
      onClick={() => setMessage(stage(finding.operation!) ? 'Proposta adicionada. Simule o lote para revisar a mudança.' :
        'O lote está ocupado ou já contém uma operação para este trecho.')}>Adicionar enquadramento ao lote</button>}
    {finding.operation && !stage && <p>Defina esta revisão como atual para usar a proposta na Montagem.</p>}
    {message && <p role="status">{message}</p>}
  </details>
}
