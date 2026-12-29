import { useEffect, useId, useState } from 'react'
import { createPortal } from 'react-dom'
import { API, request } from '../shared/projectMedia'
import { trackName } from './base/sequenceAssembly'
import type { SequenceDocument, TrackItem } from './base/sequenceAssembly'
import { AssetCredits } from './base/SequenceAssetImport'
import { describeMusic, musicSeconds, musicTrackId, secondsOf } from '../audio/sequence/sequenceMusic'
import type { MusicAsset } from '../audio/sequence/sequenceMusic'
import { formatLabel } from '../animation/documentFormat'
import { frameFormat } from '../shared/frameFormats'

const seconds = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 })

/** Places of the editing desk, outside this panel, for the timeline of the version on screen and its selected piece. */
export type SequenceDocks = { timeline: HTMLElement | null; inspector: HTMLElement | null; sourceSeconds: number }

export default function SequenceTimeline({ path, projectId, docks, document, title, onInspectSource }: {
  path: string; projectId: string; docks?: SequenceDocks; document: SequenceDocument; title: string; onInspectSource: (start: number, end: number) => void
}) {
  const titleId = useId()
  const [trackId, setTrackId] = useState(document.tracks[0].id)
  const [itemId, setItemId] = useState('')
  const fps = document.frameRate.numerator / document.frameRate.denominator
  const duration = document.durationFrames / fps
  const selectedTrack = document.tracks.find(track => track.id === trackId) ?? document.tracks[0]
  const selectedItem = selectedTrack.items.find(item => item.id === itemId) ?? selectedTrack.items[0]
  const selectedBroll = selectedItem?.assetId ? document.broll?.items.find(item => item.id === selectedItem.segmentId) : undefined
  const relatedSegment = selectedBroll ? undefined : document.segments.find(segment => segment.id === selectedItem?.segmentId)
  const entry = document.assembly?.segments.find(segment => segment.input.id === relatedSegment?.id)
  const fade = selectedTrack.kind === 'video' || selectedTrack.kind === 'audio' ? entry?.[selectedTrack.kind]?.fade : null
  const mix = document.assembly?.tracks.find(track => track.id === selectedTrack.id)?.mix
  const transition = entry?.videoFinish?.settings.transition
  const selectedStream = document.source.streams.find(stream => stream.index === selectedItem?.source?.streamIndex)
  const labels = new Map(document.segments.map(segment => [segment.id, segment.label]))
  const brollLabels = new Map(document.broll?.items.map(item => [item.id, item.asset.credit.title]))
  const graphicsLabels = new Map(document.graphics?.items.map(item => [item.id, `Animação ${item.fromFrame}–${item.toFrame}`]))
  const music = document.assembly?.music
  const musicAsset = useMusicAsset(path, music?.assetId)
  const label = (item: TrackItem) => music && item.id === musicTrackId
    ? `${musicAsset?.credit.title ?? 'Música'} · ${describeMusic(music)}` : item.text ?? (item.assetId ? brollLabels : labels).get(item.segmentId) ??
    graphicsLabels.get(item.segmentId) ?? ''

  const inspector = <div className="sequence-inspector">
      <label>Inspecionar faixa
        <select value={selectedTrack.id} onChange={event => { setTrackId(event.target.value); setItemId('') }}>
          {document.tracks.map(track => <option value={track.id} key={track.id}>{trackName(document, track.id, track.kind)}</option>)}
        </select>
      </label>
      {selectedItem ? <label>Item da faixa
        <select value={selectedItem.id} onChange={event => setItemId(event.target.value)}>
          {selectedTrack.items.map((item, index) => <option value={item.id} key={item.id}>{index + 1} · {label(item)}</option>)}
        </select>
      </label> : <p>Faixa sem itens nesta versão.</p>}
      {selectedItem && <dl className="sequence-times">
        <div><dt>Saída (fim exclusivo)</dt><dd>{selectedItem.start} a {selectedItem.end} {selectedTrack.unit === 'sample' ? 'amostras' : 'quadros'}</dd></div>
        {selectedItem.source && selectedStream && <div><dt>PTS na fonte</dt><dd>
          {selectedItem.source.startPts} a {selectedItem.source.endPts} · {selectedStream.timeBase.numerator}/{selectedStream.timeBase.denominator} s por tick
          {selectedStream.sampleRate && ` · ${selectedStream.sampleRate} Hz na fonte`}
        </dd></div>}
        {relatedSegment && <div><dt>Intervalo no original</dt><dd>{seconds.format(relatedSegment.sourceStartSeconds)} a {seconds.format(relatedSegment.sourceEndSeconds)} s</dd></div>}
        {fade && <div><dt>Fades (entrada e saída)</dt><dd>{fade.inFrames} e {fade.outFrames} quadros</dd></div>}
        {selectedItem.text && <div><dt>{selectedTrack.kind === 'titles' ? 'Título' : 'Legenda'}</dt><dd>{selectedItem.text}</dd></div>}
        {selectedTrack.kind === 'video' && transition && <div><dt>Transição de entrada</dt><dd>{transition.frames} quadros · {transition.kind}</dd></div>}
        {mix && <div><dt>Mixagem da faixa</dt><dd>{mix.muted ? 'Silenciada' : `${mix.gain} dB · balanço ${mix.pan}`}</dd></div>}
        {music && selectedTrack.id === musicTrackId && <>
          <div><dt>Música</dt><dd>{describeMusic(music)}</dd></div>
          <div><dt>Ponto de entrada na música</dt><dd>{musicSeconds(music.fromSeconds)}</dd></div>
          <div><dt>Entrada e saída suaves</dt><dd>{musicSeconds(secondsOf(music.fadeInFrames))} e {musicSeconds(secondsOf(music.fadeOutFrames))}</dd></div>
        </>}
      </dl>}
      {musicAsset && selectedTrack.id === musicTrackId && <AssetCredits credit={musicAsset.credit} />}
      {selectedBroll && <AssetCredits credit={selectedBroll.asset.credit} />}
      {relatedSegment && <button type="button" className="secondary sequence-source-button"
        onClick={() => onInspectSource(relatedSegment.sourceStartSeconds, relatedSegment.sourceEndSeconds)}>Ver trecho no original</button>}
    </div>

  const timeline = <section className="sequence-timeline" aria-labelledby={titleId}>
    <header className="sequence-heading">
      <h3 id={titleId}>{title}</h3>
      <p>{document.format && formatLabel(frameFormat(document.format)) + ' · '}{document.durationFrames} quadros · {fps} fps · saída de áudio {document.audioSampleRate / 1000} kHz</p>
    </header>
    {!document.segments.length && <p>Nenhum trecho nesta versão.</p>}
    <div className="sequence-chart" aria-hidden="true">
      <div className="sequence-ruler"><span>0 s</span><span>{seconds.format(duration / 2)} s</span><span>{seconds.format(duration)} s</span></div>
      {document.tracks.map(track => {
        const units = track.unit === 'sample' ? duration * document.audioSampleRate : document.durationFrames
        return <div key={track.id} className="sequence-lane" data-kind={track.kind}>
          <span>{trackName(document, track.id, track.kind)}</span>
          <div className="sequence-lane-body">
            {track.items.map(item => <div key={item.id} className="sequence-bar" title={label(item)} data-selected={item.id === selectedItem?.id}
              onClick={() => { setTrackId(track.id); setItemId(item.id) }}
              style={{ left: `${100 * item.start / units}%`, width: `${100 * (item.end - item.start) / units}%` }}>
              {docks && track.kind === 'audio' && <Waveform projectId={projectId} sourceSeconds={docks.sourceSeconds} document={document} item={item} />}
              <span>{label(item)}</span>
            </div>)}
          </div>
        </div>
      })}
    </div>
    {docks ? docks.inspector && createPortal(inspector, docks.inspector) : inspector}
    <details className="sequence-source">
      <summary>Identidade do original</summary>
      <p>{document.source.fileName}</p><code>{document.source.sha256}</code>
    </details>
  </section>
  return docks ? docks.timeline && createPortal(timeline, docks.timeline) : timeline
}

/** The sound of a piece, cut from the waveform of the whole original. Only a drawing: without it the bar still says what it is. */
function Waveform({ projectId, sourceSeconds, document, item }: { projectId: string; sourceSeconds: number; document: SequenceDocument; item: TrackItem }) {
  const segment = item.assetId ? undefined : document.segments.find(candidate => candidate.id === item.segmentId)
  const length = segment ? segment.sourceEndSeconds - segment.sourceStartSeconds : 0
  if (!segment || !(sourceSeconds > 0) || !(length > 0)) return null
  return <img alt="" src={`${API}/projects/${projectId}/waveform`} onError={event => { event.currentTarget.hidden = true }}
    style={{ width: `${100 * sourceSeconds / length}%`, left: `${-100 * segment.sourceStartSeconds / length}%` }} />
}

/** The document keeps only the ID of the music; its name and credit come from the catalog of the project. */
function useMusicAsset(path: string, id?: string) {
  const [asset, setAsset] = useState<MusicAsset | null>(null)
  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    void request<MusicAsset[]>(`${path}/music-assets`, { signal: controller.signal })
      .then(assets => setAsset(assets.find(candidate => candidate.id === id) ?? null))
      .catch(() => { /* The timeline still shows the volume, and the listening says what is wrong with the file. */ })
    return () => controller.abort()
  }, [path, id])
  return asset?.id === id ? asset : null
}
