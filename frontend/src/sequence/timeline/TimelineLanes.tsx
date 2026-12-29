import { useLayoutEffect, useRef, useSyncExternalStore } from 'react'
import type { CSSProperties } from 'react'
import { API } from '../../shared/projectMedia'
import { trackName } from '../base/sequenceAssembly'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { brollTrackId } from '../base/sequenceAssembly'
import { clockText, spanText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useOneStop } from '../../shared/useOneStop'
import { useDesk } from '../desk/sequenceDesk'
import type { SourceClock } from '../desk/sequenceDesk'
import ToolIcon from '../tools/ToolIcon'
import type { ToolIconName } from '../tools/toolIcons'
import { chooseItem, chosenItem, framesOfItem, itemLabel, itemName, segmentOf } from './timelineItems'
import { frameOfSource, lanesInOrder, rulerMarks, sourceOfFrame } from './timelineMap'

const laneIcons: Record<string, ToolIconName> = { video: 'clips', audio: 'sound', captions: 'caption', titles: 'text', graphics: 'chart', music: 'music' }

type Track = SequenceDocument['tracks'][number]

/** The version in lanes: what is seen on top, what is heard below. Each item is a button that opens its options. */
export default function TimelineLanes({ document, scale, music }: { document: SequenceDocument; scale: number; music: MusicAsset | null }) {
  const desk = useDesk()
  const total = document.durationFrames
  const chosen = chosenItem(document, desk.selection)
  const selected = desk.selection ? chosen.item : undefined
  const segment = segmentOf(document, chosen.item)

  function choose(track: Track, item: TrackItem) {
    chooseItem(desk, document, track, item)
    const { start, end } = framesOfItem(document, track, item)
    const { source } = desk
    // A piece is read by itself: the same moment may also be in another one, and two layers may be at the same place.
    const own = document.segments.filter(piece => piece.id === item.segmentId)
    const pieces = own.length ? own : document.segments
    const now = frameOfSource(pieces, source.read(), own.length ? null : source.place())
    // The video goes to the item, and stays where it was when it already shows a moment of it.
    const inside = now !== null && now >= start && now < end
    const place = sourceOfFrame(pieces, inside ? now : start)
    if (place) source.goTo(inside ? { ...place, seconds: source.read() } : place, inside)
  }

  // The layers of the video and of its sound come first in the document. With many more of them the timeline opens at the sound, and not at the titles.
  const main = (['video', 'audio'] as const).map(kind => document.tracks.find(track => track.kind === kind && track.id !== brollTrackId)?.id)
  const scroller = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const sound = scroller.current?.querySelector('[data-main][data-kind="audio"]')
    if (sound) scroller.current!.scrollTop += Math.max(0, sound.getBoundingClientRect().bottom - scroller.current!.getBoundingClientRect().bottom)
  }, [])

  return <div className="timeline-scroll" ref={scroller}>
    <div className="timeline-lanes" style={{ '--scale': scale } as CSSProperties}>
      <span className="timeline-name timeline-corner" />
      <div className="timeline-ruler">
        {rulerMarks(total / 30, scale).map(second => <span key={second} style={{ left: `${100 * second * 30 / total}%` }}>{clockText(second * 30).replace(/,0$/, '')}</span>)}
        <Playhead document={document} preferred={segment?.id} />
      </div>
      {lanesInOrder(document.tracks, brollTrackId).map(track => <Lane key={track.id} main={main.includes(track.id)} document={document} track={track} music={music} selected={selected?.id} onChoose={item => choose(track, item)} />)}
    </div>
  </div>
}

function Lane({ document, track, main, music, selected, onChoose }: { document: SequenceDocument; track: Track; main: boolean; music: MusicAsset | null; selected?: string; onChoose: (item: TrackItem) => void }) {
  const { sourceSeconds } = useDesk()
  const { stop, list } = useOneStop(track.items.length, track.items.findIndex(item => item.id === selected), 'ArrowLeft', 'ArrowRight')
  const total = document.durationFrames
  const name = trackName(document, track.id, track.kind)
  return <div className="timeline-lane" role="group" data-kind={track.id === brollTrackId ? 'broll' : track.kind} aria-label={name} data-main={main || undefined} data-empty={!track.items.length || undefined}>
    <span className="timeline-name"><ToolIcon name={track.id === brollTrackId ? 'broll' : laneIcons[track.kind]} /><span>{name}</span></span>
    <div className="timeline-items" {...list}>
      {track.items.map((item, index) => {
        const { start, end } = framesOfItem(document, track, item)
        return <button type="button" key={item.id} className="timeline-item" data-stop tabIndex={index === stop ? 0 : -1} aria-pressed={item.id === selected} aria-label={`${itemName(document, track, item, music)}, ${spanText(start, end)}`}
          title={itemLabel(document, item, music)} onClick={() => onChoose(item)} style={{ left: `${100 * start / total}%`, width: `${100 * (end - start) / total}%` }}>
          {track.kind === 'audio' && <Waveform projectId={document.source.projectId} sourceSeconds={sourceSeconds} document={document} item={item} />}
          <span>{itemLabel(document, item, music)}</span>
        </button>
      })}
    </div>
  </div>
}

function goTo(document: SequenceDocument, source: SourceClock, frame: number) {
  const place = sourceOfFrame(document.segments, frame)
  if (place) source.goTo(place)
}

/** Where the video of the stage is in this version. A native slider, so the ruler takes a click, a drag and the arrows. */
function Playhead({ document, preferred }: { document: SequenceDocument; preferred?: string }) {
  const { source } = useDesk()
  const seconds = useSyncExternalStore(source.subscribe, source.read)
  const place = useSyncExternalStore(source.subscribe, source.place)
  const frame = frameOfSource(document.segments, seconds, place, preferred)
  return <>
    {frame !== null && <i className="timeline-head" style={{ left: `${100 * frame / document.durationFrames}%` }} />}
    <input type="range" min={0} max={Math.max(0, document.durationFrames - 1)} step={1} value={frame ?? 0} aria-label="Ponto do vídeo na linha do tempo"
      aria-valuetext={frame === null ? 'Esta parte da gravação não está na montagem' : clockText(frame)} onChange={event => goTo(document, source, Number(event.target.value))} />
  </>
}

/** The sound of a piece, cut from the waveform of the whole original. Only a drawing: without it the bar still says what it is. */
function Waveform({ projectId, sourceSeconds, document, item }: { projectId: string; sourceSeconds: number; document: SequenceDocument; item: TrackItem }) {
  const segment = segmentOf(document, item)
  const length = segment ? segment.sourceEndSeconds - segment.sourceStartSeconds : 0
  if (!segment || !(sourceSeconds > 0) || !(length > 0)) return null
  return <img alt="" src={`${API}/projects/${projectId}/waveform`} onError={event => { event.currentTarget.hidden = true }}
    style={{ width: `${100 * sourceSeconds / length}%`, left: `${-100 * segment.sourceStartSeconds / length}%` }} />
}
