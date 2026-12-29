import { useSyncExternalStore } from 'react'
import type { CSSProperties } from 'react'
import { API } from '../../shared/projectMedia'
import { trackName } from '../base/sequenceAssembly'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { brollTrackId } from '../base/sequenceAssembly'
import { clockText, spanText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import ToolIcon from '../tools/ToolIcon'
import type { ToolIconName } from '../tools/toolIcons'
import { chooseItem, chosenItem, framesOfItem, itemLabel, itemName, segmentOf } from './timelineItems'
import { frameOfSource, lanesInOrder, rulerMarks, sourceOfFrame } from './timelineMap'

const laneIcons: Record<string, ToolIconName> = { video: 'clips', audio: 'sound', captions: 'caption', titles: 'text', graphics: 'chart', music: 'music' }

/** The version in lanes: what is seen on top, what is heard below. Each item is a button that opens its options. */
export default function TimelineLanes({ document, scale, music }: { document: SequenceDocument; scale: number; music: MusicAsset | null }) {
  const desk = useDesk()
  const total = document.durationFrames
  const chosen = chosenItem(document, desk.selection)
  const selected = desk.selection ? chosen.item : undefined
  const segment = segmentOf(document, chosen.item)

  function choose(track: SequenceDocument['tracks'][number], item: TrackItem) {
    chooseItem(desk, document, track, item)
    const { start, end } = framesOfItem(document, track, item)
    const now = frameOfSource(document.segments, desk.source.read(), item.segmentId)
    // The video goes to the item, and stays where it was when it is already inside it.
    if (now === null || now < start || now >= end) seek(document, desk.source.seek, start)
  }

  return <div className="timeline-scroll">
    <div className="timeline-lanes" style={{ '--scale': scale } as CSSProperties}>
      <span className="timeline-name timeline-corner" />
      <div className="timeline-ruler">
        {rulerMarks(total / 30, scale).map(second => <span key={second} style={{ left: `${100 * second * 30 / total}%` }}>{clockText(second * 30).replace(/,0$/, '')}</span>)}
        <Playhead document={document} preferred={segment?.id} />
      </div>
      {lanesInOrder(document.tracks, brollTrackId).map(track => <div key={track.id} className="timeline-lane" role="group" data-kind={track.id === brollTrackId ? 'broll' : track.kind} aria-label={trackName(document, track.id, track.kind)}>
        <span className="timeline-name"><ToolIcon name={track.id === brollTrackId ? 'broll' : laneIcons[track.kind]} /><span>{trackName(document, track.id, track.kind)}</span></span>
        <div className="timeline-items">
          {track.items.map(item => {
            const { start, end } = framesOfItem(document, track, item)
            return <button type="button" key={item.id} className="timeline-item" aria-pressed={item.id === selected?.id} aria-label={`${itemName(document, track, item, music)}, ${spanText(start, end)}`}
              title={itemLabel(document, item, music)} onClick={() => choose(track, item)} style={{ left: `${100 * start / total}%`, width: `${100 * (end - start) / total}%` }}>
              {track.kind === 'audio' && <Waveform projectId={document.source.projectId} sourceSeconds={desk.sourceSeconds} document={document} item={item} />}
              <span>{itemLabel(document, item, music)}</span>
            </button>
          })}
        </div>
      </div>)}
    </div>
  </div>
}

function seek(document: SequenceDocument, go: (seconds: number) => void, frame: number) {
  const at = sourceOfFrame(document.segments, frame)
  if (at) go(at.seconds)
}

/** Where the video of the stage is in this version. A native slider, so the ruler takes a click, a drag and the arrows. */
function Playhead({ document, preferred }: { document: SequenceDocument; preferred?: string }) {
  const { source } = useDesk()
  const seconds = useSyncExternalStore(source.subscribe, source.read)
  const frame = frameOfSource(document.segments, seconds, preferred)
  return <>
    {frame !== null && <i className="timeline-head" style={{ left: `${100 * frame / document.durationFrames}%` }} />}
    <input type="range" min={0} max={Math.max(0, document.durationFrames - 1)} step={1} value={frame ?? 0} aria-label="Ponto do vídeo na linha do tempo"
      aria-valuetext={frame === null ? 'Esta parte da gravação não está na montagem' : clockText(frame)} onChange={event => seek(document, source.seek, Number(event.target.value))} />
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
