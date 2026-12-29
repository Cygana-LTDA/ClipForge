import { trackName } from '../base/sequenceAssembly'
import type { SequenceDocument } from '../base/sequenceAssembly'
import { frameFormat } from '../../shared/frameFormats'
import { formatLabel } from '../../animation/documentFormat'
import type { ChosenItem } from '../timeline/timelineItems'

const seconds = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })

/** The numbers and identities of the version and of what is chosen, closed until somebody wants them. */
export default function SequenceDetails({ document, chosen: { track, item } }: { document: SequenceDocument; chosen: ChosenItem }) {
  const fps = document.frameRate.numerator / document.frameRate.denominator
  const stream = document.source.streams.find(candidate => candidate.index === item?.source?.streamIndex)
  const segment = item?.assetId ? undefined : document.segments.find(candidate => candidate.id === item?.segmentId)
  const entry = document.assembly?.segments.find(candidate => candidate.input.id === segment?.id)
  const fade = track.kind === 'video' || track.kind === 'audio' ? entry?.[track.kind]?.fade : null
  const transition = track.kind === 'video' ? entry?.videoFinish?.settings.transition : null
  return <details className="technical">
    <summary>Detalhes técnicos</summary>
    <dl>
      <div><dt>Faixa</dt><dd>{trackName(document, track.id, track.kind)}</dd></div>
      {item && <div><dt>Na montagem, com o fim fora</dt><dd>{item.start} a {item.end} {track.unit === 'sample' ? 'amostras' : 'quadros'}</dd></div>}
      {item?.source && stream && <div><dt>PTS na gravação</dt><dd>
        {item.source.startPts} a {item.source.endPts} · {stream.timeBase.numerator}/{stream.timeBase.denominator} s por tick
        {stream.sampleRate && ` · ${stream.sampleRate} Hz`}</dd></div>}
      {segment && <div><dt>Intervalo na gravação</dt><dd>{seconds.format(segment.sourceStartSeconds)} a {seconds.format(segment.sourceEndSeconds)} s</dd></div>}
      {fade && <div><dt>Entrada e saída suaves</dt><dd>{fade.inFrames} e {fade.outFrames} quadros</dd></div>}
      {transition && <div><dt>Transição de entrada</dt><dd>{transition.frames} quadros · {transition.kind}</dd></div>}
      <div><dt>Versão</dt><dd>{document.format && formatLabel(frameFormat(document.format)) + ' · '}{document.durationFrames} quadros · {fps} fps · som em {document.audioSampleRate / 1000} kHz</dd></div>
      <div><dt>Arquivo da gravação</dt><dd>{document.source.fileName}<code>{document.source.sha256}</code></dd></div>
    </dl>
  </details>
}
