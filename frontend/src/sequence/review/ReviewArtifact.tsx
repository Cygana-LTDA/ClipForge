import { useEffect, useRef, useState } from 'react'
import { API, request } from '../../shared/projectMedia'
import { trackName } from '../base/sequenceAssembly'
import type { RevisionInfo, SequenceDocument } from '../base/sequenceAssembly'
import { reviewModes } from '../base/sequenceReviewApi'
import type { ReviewJob } from '../base/sequenceReviewApi'
import { clockText, spanText } from '../base/sequenceTime'
import { useSequenceScreen } from '../base/useSequenceScreen'

type Finding = { code: string; severity: string; unit: string; start: number; end: number; evidence: string; trackId?: string; itemId?: string }
type QualityReport = {
  status: 'pass' | 'review' | 'fail'; silentMix: boolean; mixSamplePeakDbfs?: number
  limits: { blackPixelFraction: number; blackLumaFraction: number; clipDbfs: number; syncSeconds: number; captionMaxCharactersPerSecond: number; captionMaxEstimatedLines: number; captionMinFrames: number }
  streams: { kind: string; codec: string; frames?: number; sampleRate?: number; startSeconds: number; durationSeconds: number }[]
  findings: Finding[]
}
export function ReviewArtifact({ path, job, document, history }: { path: string; job: ReviewJob; document: SequenceDocument; history: RevisionInfo[] }) {
  const artifact = job.result!.artifact
  const url = API + path
  const { format } = useSequenceScreen()
  const ref = history.find(r => r.id === job.spec.referenceRevisionId)
  return <>
    {job.spec.mode === 'comparison' && <div className="sequence-review-comparison" data-format={format.name}>
      <strong>Esta versão</strong><strong>{ref ? `v${ref.number} · ${ref.name}` : 'Gravação original'}</strong>
    </div>}
    {artifact.contentType === 'image/png' && <img className="sequence-review-image" src={url}
      alt={`${reviewModes[job.spec.mode]}: o vídeo em ${job.spec.frames.map(clockText).join('; ')}`} />}
    {job.spec.mode === 'board' && <p>Da esquerda para a direita, de cima para baixo: {job.spec.frames.map(clockText).join('; ')}</p>}
    {['segment', 'export'].includes(job.spec.mode) && <video aria-label={job.spec.mode === 'export' ? 'O vídeo exportado' : 'O pedaço, já editado'} src={url} controls preload="metadata" playsInline />}
    {job.spec.mode === 'audio' && <audio aria-label="O som, já misturado" src={url} controls preload="metadata" />}
    {job.spec.mode === 'qc' && <QualityDetails path={path} document={document} />}
    <a href={url + '?download=true'} download={artifact.name} className={job.spec.mode === 'export' ? 'primary button-link' : undefined}>{job.spec.mode === 'export' ? 'Baixar o vídeo'
      : job.spec.mode === 'audio-recovery' || job.spec.mode === 'voice-comparison' ? 'Baixar os dados desta comparação'
        : ['audio-level', 'pause-cut'].includes(job.spec.mode) ? 'Baixar os dados deste resultado' : 'Baixar'}</a>
    <details className="technical">
      <summary>Detalhes técnicos</summary>
      <dl><dt>Assinatura de entrada</dt><dd><code>{job.result!.signature}</code></dd>
        <dt>SHA-256 do arquivo</dt><dd><code>{artifact.sha256}</code></dd></dl>
    </details>
  </>
}

export function AudioRecovery({ path, link, retry }: { path: string; link: string; retry: () => void }) {
  const before = useRef<HTMLAudioElement>(null)
  const after = useRef<HTMLAudioElement>(null)
  const [failure, setFailure] = useState('')
  return <div className="sequence-review-recovery">
    <p>Compare o barulho de fundo e a clareza da fala. Isto é só um teste para escutar: para valer no vídeo, use «Voz do trecho».</p>
    <div className="sequence-review-recovery-players">
      <div>
        <strong>Como está</strong>
        <audio ref={before} aria-label="Como está" controls preload="metadata" src={API + path + '/before'}
          onPlay={() => after.current?.pause()} onError={() => setFailure('O som como está não abriu.')} />
        <a href={API + path + '/before?download=true'} download>Baixar como está</a>
      </div>
      <div>
        <strong>Com menos ruído</strong>
        <audio ref={after} aria-label="Com menos ruído" controls preload="metadata" src={API + path + '/after'}
          onPlay={() => before.current?.pause()} onError={() => setFailure('O som com menos ruído não abriu.')} />
        <a href={API + path + '/after?download=true'} download>Baixar com menos ruído</a>
      </div>
    </div>
    {failure && <p role="alert">{failure}</p>}
    <div className="sequence-heading">
      <a href={link}>Link deste resultado</a>
      {failure && <button type="button" className="secondary" onClick={retry}>Preparar de novo</button>}
    </div>
  </div>
}

function QualityDetails({ path, document }: { path: string; document: SequenceDocument }) {
  const [report, setReport] = useState<QualityReport | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void request<QualityReport>(path, { signal: controller.signal })
      .then(setReport)
      .catch((error: Error) => { if (!controller.signal.aborted) setFailure(error.message) })
    return () => controller.abort()
  }, [path])
  if (failure) return <p role="alert">{failure}</p>
  if (!report) return <p role="status">Carregando o resultado…</p>
  const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
  const laneOf = ({ trackId }: Finding) => {
    const lane = document.tracks.find(track => track.id === trackId)
    return lane ? ` · ${trackName(document, lane.id, lane.kind)}` : ''
  }
  return <div className="sequence-review-quality">
    <strong>{{ pass: 'Tudo certo', review: 'Vale olhar de perto', fail: 'Tem defeito' }[report.status]}</strong>
    <p>{report.silentMix ? 'O vídeo está sem som.' : `Som mais alto · ${number.format(report.mixSamplePeakDbfs ?? 0)} dBFS`}</p>
    {report.findings.length ? <ul className="sequence-review-findings">{report.findings.map((finding, index) =>
      <li key={index} data-severity={finding.severity}><strong>
        {finding.severity === 'error' ? 'Falha' : finding.severity === 'warning' ? 'Aviso' : 'Informação'}
      </strong> · {finding.unit === 'sample' ? spanText(finding.start / 1600, finding.end / 1600) : spanText(finding.start, finding.end)}{laneOf(finding)}<p>{finding.evidence}</p></li>)}</ul> : <p>Nada achado neste pedaço.</p>}
    <details className="technical"><summary>Detalhes técnicos</summary><ul>{report.streams.map(stream => <li key={stream.kind}>
      {stream.codec} · {stream.kind === 'video' ? `${stream.frames} quadros` : `${stream.sampleRate} Hz`} · {number.format(stream.durationSeconds)} s
    </li>)}</ul><p>
      Preto em {number.format(report.limits.blackPixelFraction * 100)}% da área com luma até {number.format(report.limits.blackLumaFraction * 100)}%.
      Pico de {report.limits.clipDbfs} dBFS. Sincronismo de {number.format(report.limits.syncSeconds * 1000)} ms.
      Legendas com até {report.limits.captionMaxCharactersPerSecond} caracteres/s, pelo menos {report.limits.captionMinFrames} quadros e até {report.limits.captionMaxEstimatedLines} linhas estimadas.
    </p></details>
  </div>
}
