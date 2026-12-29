import { useEffect, useState } from 'react'
import { API, request } from '../../shared/projectMedia'
import type { Operation } from '../base/sequenceAssembly'
import SourceStage from './SourceStage'
import { regionBetween } from './sequenceFraming'
import type { RegionPercent } from './sequenceFraming'
import { describeCamera, describeEnlargement } from './sequencePerson'
import type { PersonFraming } from './sequencePerson'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { clockText, spanText } from '../base/sequenceTime'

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
  'confidence-loss': 'O rosto não foi visto em parte do trecho. Confira as imagens e faça o recorte à mão.',
  'incomplete-item': 'A busca pegou só uma parte do trecho. Procure no trecho inteiro ou divida-o antes.',
  'overlapping-video': 'Há uma imagem por cima da outra neste trecho. Faça o recorte à mão.',
  'transition-or-fade': 'O trecho tem transição ou entra e sai suave. Faça o recorte à mão.',
  'internal-cut': 'Há uma possível troca de plano dentro do trecho. Confira as bordas e divida o trecho antes de procurar de novo.',
  'detector-unavailable': 'O detector local está indisponível. Marque uma região para um detalhe parado.',
  'unsupported-aspect': 'A forma desta gravação não serve para a busca.',
  'manual-geometry': 'O trecho já tem giro, transparência ou movimento feito à mão. Ajuste-o em «Mover, girar e sumir».',
  'more-than-one': 'Há mais de uma pessoa possível. Marque uma região em volta de quem seguir.',
  'person-too-large': 'A pessoa não cabe na janela deste tamanho.',
  'subject-movement': 'A pessoa se mexe demais para um recorte parado.',
  'no-static-fit': 'Um recorte parado não mostra a pessoa o tempo todo.',
  'historical-projection': 'Esta versão é antiga, e a mudança afetaria a faixa ou o texto. Faça o recorte à mão.',
  'video-gap': 'Não há imagem neste pedaço.',
  'no-video-item': 'A faixa ou o trecho escolhido está fora do pedaço procurado.',
}
const gaps: Record<string, string> = {
  'short-shot': 'Trecho curto para detectar um rosto',
  'no-face': 'Nenhum rosto visto com certeza',
  'multiple-candidates': 'Mais de um rosto possível',
  'source-edge': 'Rosto na borda da gravação',
  'subject-lost': 'A pessoa indicada não foi encontrada',
  'discontinuous-subject': 'O rosto pulou de lugar',
}
const reviewReasons: Record<string, string> = {
  'person-lost': 'a pessoa não foi vista',
  'more-than-one': 'há mais de uma pessoa possível',
  'fast-move': 'movimento rápido demais para a câmera',
  'person-outside': 'a pessoa sai do recorte',
  'seam-jump': 'a emenda pula',
}
const labels = { safe: 'A pessoa já aparece bem', gap: 'Precisa ser feito à mão', proposal: 'Proposta com o recorte parado' }
const percent = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 0 })
const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })

export function ReframeRegionFields({ projectId, seconds }: { projectId: string; seconds?: number }) {
  const [shown, setShown] = useState(false)
  const [region, setRegion] = useState<RegionPercent>({ x: 25, y: 25, width: 50, height: 50 })
  return <fieldset className="sequence-reframe-region">
    <legend>Marcar na gravação</legend>
    <label className="sequence-audio-check"><input type="checkbox" name="useReframeRegion" checked={shown}
      onChange={event => setShown(event.target.checked)} /> Indicar uma região</label>
    <p>Sozinha, a região protege um detalhe parado. Com «seguir a pessoa», ela marca quem seguir na primeira imagem do trecho.</p>
    {shown && seconds !== undefined && <div className="sequence-reframe-pick">
      <SourceStage projectId={projectId} seconds={seconds} label="Primeira imagem do trecho na gravação. Arraste de um canto ao outro para marcar a região"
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
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<Report>(path + '/artifact', { signal: controller.signal }).then(setReport)
      .catch((failure: Error) => { if (!controller.signal.aborted) setError(failure.message) })
    return () => controller.abort()
  }, [path])
  if (error) return <p role="alert">{error}</p>
  if (!report) return <p role="status">Carregando o recorte…</p>
  const evidence = new Map(report.evidence.map(frame => [frame.frame, frame]))
  return <section className="sequence-reframe-report" aria-label="Recorte que segue a pessoa">
    <p>{report.method === 'explicit-source-region-v1' ? 'Usou a região que você marcou.' :
      `Procurou uma pessoa por trecho, com certeza de pelo menos ${percent.format(report.minConfidence)}.`}</p>
    {report.personFraming && <p>Escolhas usadas: janela {number.format(report.personFraming.size)} · {describeCamera(report.personFraming)}.</p>}
    {report.omittedItems > 0 && <p role="status">{report.omittedItems} trecho(s) ficaram de fora. Procure em pedaços menores.</p>}
    {report.omittedGaps > 0 && <p role="status">{report.omittedGaps} vazio(s) ficaram de fora. Procure em pedaços menores.</p>}
    {report.findings.map((finding, index) =>
      <ReframeFinding key={`${finding.itemId ?? 'gap'}-${index}`} finding={finding} evidence={evidence}
        path={path} stage={stage} minConfidence={report.minConfidence} />)}
    <p>{report.externalTextGeometryPreserved && report.findings.some(finding => finding.operation) &&
      'A proposta não mexe nas legendas nem nos títulos. '}
      Confira contraste, sobreposição com o rosto e letreiros gravados no vídeo.</p>
    <div className="sequence-heading">
      <button type="button" className="secondary" onClick={prepareLegibility}>Conferir se dá para ler</button>
      <a href={link}>Link deste resultado</a>
    </div>
  </section>
}

function ReframeFinding({ finding, evidence, path, stage, minConfidence }: {
  finding: Finding; evidence: Map<number, Evidence>; path: string; stage?: StageReframe; minConfidence: number
}) {
  const initial = finding.evidenceFrames.find(frame => finding.samples.some(sample => sample.frame === frame &&
    (finding.status === 'gap' ? sample.gap || (sample.confidence ?? 1) < minConfidence : sample.region))) ?? finding.evidenceFrames[0]
  const { format } = useSequenceScreen()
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
    <summary>{still ? 'Proposta com a câmera parada' : framing ? 'Proposta que segue a pessoa' : labels[finding.status]} · {spanText(finding.startFrame, finding.endFrame)}{finding.label && ` · ${finding.label}`}</summary>
    {finding.reason && <p>{finding.message ?? reasons[finding.reason]}</p>}
    {finding.cuts.length > 0 && <p>A cena parece mudar em {finding.cuts.map(clockText).join('; ')}.</p>}
    {framing && <p>Tela cheia, com {framing.points.length} ponto(s) no caminho.</p>}
    {finding.enlargement !== undefined && <p>{describeEnlargement(finding.enlargement)}</p>}
    {!!finding.review?.length && <>
      <p>Confira estes trechos antes de aceitar. Neles o recorte continua, mas pode não mostrar a pessoa:</p>
      <ul>{finding.review.map(mark => <li key={mark.startFrame}>{spanText(mark.startFrame, mark.endFrame)}: {reviewReasons[mark.reason] ?? mark.reason}</li>)}</ul>
    </>}
    {settings && <details className="technical"><summary>Detalhes técnicos</summary><p>Posição {number.format(settings.x[0].value)} px × {number.format(settings.y[0].value)} px ·
      escala {number.format(settings.scaleX[0].value)}×</p></details>}
    {entry && <label>Ver em
      <select value={frame} onChange={event => { setFrame(Number(event.target.value)); setImageError(false) }}>
        {finding.evidenceFrames.map(position => <option value={position} key={position}>{clockText(position)}</option>)}
      </select>
    </label>}
    {observation?.confidence != null && <p>Certeza do rosto em {clockText(frame)} · {percent.format(observation.confidence)}</p>}
    {observation?.gap && <p>{gaps[observation.gap]}</p>}
    {entry && <div className="sequence-reframe-frames" key={frame}>
      {([['source', 'Gravação'], ['current', 'Agora'], ['proposed', 'Proposta']] as const)
        .filter(([side]) => entry[side]).map(([side, label]) => <figure key={side} data-side={side}>
          <figcaption>{label}</figcaption>
          <div>
            <img loading="lazy" src={`${API}${path}/reframing/frames/${frame}/${side}`}
              onError={() => setImageError(true)} alt={`${label}, em ${clockText(frame)}`} />
            {side === 'source' && region && <span aria-hidden="true" className="sequence-reframe-outline"
              style={{ left: region.x * 100 + '%', top: region.y * 100 + '%',
                width: region.width * 100 + '%', height: region.height * 100 + '%' }} />}
          </div>
        </figure>)}
    </div>}
    {imageError && <p role="alert">Uma imagem não abriu. Procure de novo.</p>}
    {finding.operation && stage && <button type="button" className="secondary" disabled={imageError}
      onClick={() => setMessage(stage(finding.operation!) ? 'O recorte está na lista de mudanças. Falta aplicar.' :
        'Já existe uma mudança esperando para este trecho. Aplique ou tire antes.')}>Usar este recorte</button>}
    {finding.operation && !stage && <p>Volte a esta versão para usar a proposta.</p>}
    {message && <p role="status">{message}</p>}
  </details>
}
