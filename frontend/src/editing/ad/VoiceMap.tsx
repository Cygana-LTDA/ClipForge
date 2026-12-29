import { useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { framesOf } from '../../sequence/base/sequenceTime'
import { TimelineLane, TimelineRuler } from '../../sequence/timeline/TimelineParts'
import { timelinePlace } from '../../sequence/timeline/timelineMap'
import { decibels, seconds } from './adApi'
import type { SpeakerMap, VerticalAdDetail } from './adApi'
import { speakerNames, voiceMapView } from './adSpeakers'

const gazeNames = { camera: 'olha para a câmera', away: 'olha para o lado', unknown: 'não deu para saber' }

/** Who speaks at each moment of the recording, in the place of the timeline: its time is the one of the recording, and not of the ad. */
export default function VoiceMap({ ad, map, onBack }: { ad: VerticalAdDetail; map: SpeakerMap; onBack: () => void }) {
  const view = useMemo(() => voiceMapView(map, ad), [map, ad])
  const length = view.end - view.start
  // It opens with about 8 seconds in sight, where the words can be read, and goes to 2.
  const [scale, setScale] = useState(Math.max(1, length / 8))
  const total = framesOf(length)
  const place = (from: number, to: number): CSSProperties => timelinePlace(framesOf(from - view.start), Math.max(framesOf(to - view.start), framesOf(from - view.start) + 1), total)
  const line = (db: number) => ({ top: `${(1 - view.level(db)) * 100}%` })
  const presenter = map.words.filter(word => word.speaker === 'presenter').length
  return <section className="sequence-timeline ad-voices" aria-labelledby="ad-voices-title">
    <header className="timeline-bar">
      <button type="button" className="mini-button" onClick={onBack}>Voltar à linha do tempo</button>
      <h3 id="ad-voices-title"><span>Vozes da gravação</span><small>{seconds(length)}</small></h3>
      <label className="timeline-scale">Ampliar<input type="range" min={1} max={Math.max(2, length / 2)} step={.25} value={scale} onChange={event => setScale(Number(event.target.value))} /></label>
    </header>
    {!map.words.length ? <p className="timeline-empty">O mapa não tem palavras.</p>
      // The phrases on the shelf say the same in text, so for who does not see it the map is one picture.
      : <div className="timeline-scroll" role="img" tabIndex={0} aria-label={`Mapa de vozes: ${presenter} palavras de quem apresenta e ${map.words.length - presenter} de fora do quadro. As frases estão na lista.`}>
        <div className="timeline-lanes" style={{ '--scale': scale } as CSSProperties}>
          <TimelineRuler total={total} scale={scale} from={framesOf(view.start)} />
          <TimelineLane kind="words" name="Palavras" icon="speech">{map.words.map((word, index) => <span key={index} className="ad-word" data-speaker={word.speaker} style={place(word.start, word.end)}
            title={`${word.text} · ${seconds(word.start)} a ${seconds(word.end)} · ${decibels(word.db)} · ${speakerNames[word.speaker]}`}>{word.text}</span>)}</TimelineLane>
          <TimelineLane kind="levels" name="Volume" icon="sound">
            {map.words.map((word, index) => <span key={index} className="ad-level" data-speaker={word.speaker} style={{ ...place(word.start, word.end), height: `${view.level(word.db) * 100}%` }} />)}
            {map.threshold != null && <i data-line="threshold" style={line(map.threshold)} />}
            {map.floorDb != null && <i data-line="floor" style={line(map.floorDb)} />}
          </TimelineLane>
          {map.words.some(word => word.gaze) && <TimelineLane kind="gaze" name="Olhar" icon="eye">{map.words.map((word, index) => word.gaze
            && <span key={index} data-gaze={word.gaze} style={place(word.start, word.end)} title={gazeNames[word.gaze]} />)}</TimelineLane>}
          {map.regions.length > 0 && <TimelineLane kind="regions" name="Partes com voz" icon="mixer">{map.regions.map((region, index) => <span key={index} className="ad-word" style={place(region.start, region.end)}
            title={`${seconds(region.start)} a ${seconds(region.end)} · ${decibels(region.p85)}`}>{decibels(region.p85)}</span>)}</TimelineLane>}
          {view.takes.length > 0 && <TimelineLane kind="video" name="Usados no anúncio" icon="clips">{view.takes.map(take => <span key={take.id} className="ad-word" style={place(Math.max(take.start, view.start), Math.min(take.end, view.end))}>{take.id}</span>)}</TimelineLane>}
        </div>
      </div>}
  </section>
}
