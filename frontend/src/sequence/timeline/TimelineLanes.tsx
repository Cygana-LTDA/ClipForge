import { useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { CSSProperties, MouseEvent, PointerEvent } from 'react'
import { API } from '../../shared/projectMedia'
import { cueOfItem } from '../base/captionItems'
import { trackName } from '../base/sequenceAssembly'
import type { SequenceDocument, TrackItem } from '../base/sequenceAssembly'
import { brollTrackId } from '../base/sequenceAssembly'
import { spanText } from '../base/sequenceTime'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useOneStop } from '../../shared/useOneStop'
import { useDesk } from '../desk/sequenceDesk'
import type { ToolIconName } from '../tools/toolIcons'
import type { Subject } from './gestures'
import { chooseItem, chosenItem, followItem, framesOfItem, itemLabel, itemName, segmentOf } from './timelineItems'
import { frameOfSource, goToFrame, lanesInOrder, lineOf, sourceOfFrame, timelinePlace } from './timelineMap'
import TimelineMenu from './TimelineMenu'
import { TimelineLane, TimelineLine, TimelineRuler } from './TimelineParts'
import { useDrag } from './useDrag'
import type { Drag } from './useDrag'
import type { Gestures } from './useGestures'
import type { Resizing } from './useResizing'
import { useMagnetOn, useSpokenWords } from './useMagnet'

const laneIcons: Record<string, ToolIconName> = { video: 'clips', audio: 'sound', captions: 'caption', titles: 'text', graphics: 'chart', music: 'music', broll: 'broll' }

type Track = SequenceDocument['tracks'][number]

/** The version in lanes: what is seen on top, what is heard below. Each item is a button that opens its options, and that the mouse carries. */
export default function TimelineLanes({ document, scale, music, gestures, transcripts }: {
  document: SequenceDocument; scale: number; music: MusicAsset | null; gestures: Gestures | null; transcripts?: string
}) {
  const desk = useDesk()
  const total = document.durationFrames
  const chosen = chosenItem(document, desk.selection)
  const selected = desk.selection ? chosen.item : undefined
  const segment = segmentOf(document, chosen.item)
  const { words, load } = useSpokenWords(transcripts)
  const magnet = useMagnetOn()
  const { drag, take, wasDrag } = useDrag({ document, words: () => words.current, magnet, gestures, onTake: (track, item) => followItem(desk, document, track, item) })
  const [menu, setMenu] = useState<{ at: { x: number; y: number }; subject: Subject } | null>(null)
  // The words are wanted when somebody comes to work here, and not each time that a version is only opened.
  const comes = () => { if (gestures) void load(document) }

  function choose(track: Track, item: TrackItem) {
    chooseItem(desk, document, track, item)
    const { start, end } = framesOfItem(document, track, item)
    const { source } = desk
    const line = source.frame()
    if (line !== null) { if (line < start || line >= end) source.show(start); return }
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

  // An item that changes places in the page loses the keyboard, and it is the one that the person is carrying with the arrows.
  const held = useRef('')
  useLayoutEffect(() => {
    if (held.current && window.document.activeElement === window.document.body)
      scroller.current?.querySelector<HTMLElement>(`[data-item="${CSS.escape(held.current)}"]`)?.focus({ preventScroll: true })
  }, [document, drag])

  function openMenu(event: MouseEvent<HTMLElement>, track: Track, item: TrackItem) {
    if (!gestures) return
    event.preventDefault()
    followItem(desk, document, track, item)
    // The key of the menu has no place of the mouse.
    const box = event.currentTarget.getBoundingClientRect()
    setMenu({ at: event.clientX || event.clientY ? { x: event.clientX, y: event.clientY } : { x: box.left + 8, y: box.bottom }, subject: gestures.subject(track, item) })
  }

  const drawn = drag?.document ?? document
  return <div className="timeline-scroll" ref={scroller} data-dragging={drag ? drag.edge ? 'edge' : 'item' : undefined} onPointerEnter={comes} onFocus={event => { held.current = (event.target as HTMLElement).dataset.item ?? ''; comes() }}
    onBlur={event => { if (event.relatedTarget) held.current = '' }}>
    <div className="timeline-lanes" style={{ '--scale': scale } as CSSProperties}>
      <TimelineRuler total={total} scale={scale}><Playhead document={document} preferred={segment?.id} /></TimelineRuler>
      {lanesInOrder(drawn.tracks, brollTrackId).map(track => <Lane key={track.id} main={main.includes(track.id)} document={drawn} total={total} drag={drag} track={track} music={music} selected={selected?.id} coming={track.kind === 'graphics' ? gestures?.resizing.all : undefined}
        onChoose={item => { if (!wasDrag()) choose(track, item) }} onTake={gestures ? (event, item) => take(event, track, item) : undefined} onMenu={(event, item) => openMenu(event, track, item)} />)}
      {drag && <div className="timeline-carried" data-bad={drag.bad || undefined}>
        {drag.mark !== null && <i style={{ left: `${100 * drag.mark / total}%` }} />}
        <output style={{ marginLeft: `max(0rem, min(${100 * (drag.edge === 'end' ? drag.end : drag.start) / total}%, 100% - 26rem))` }}>{drag.label}</output>
      </div>}
    </div>
    {menu && gestures && <TimelineMenu at={menu.at} subject={menu.subject} onAct={gestures.act} onClose={() => { setMenu(null); scroller.current?.querySelector<HTMLElement>('[aria-pressed=true]')?.focus({ preventScroll: true }) }} />}
  </div>
}

/** Whether an item is the one in the hand. The captions of a piece all say its name, and only one of them is carried. */
function isOf(subject: Subject, item: TrackItem) {
  if (subject.kind === 'fixed') return false
  if (subject.kind === 'caption') return item.segmentId === subject.id && cueOfItem(item.id) === subject.cue
  return (subject.kind === 'music' ? item.id : item.segmentId) === subject.id
}

/** Where an item is drawn: in its place, or with the mouse that carries it. Everything of a piece goes with it, and an edge is of the picture and the sound. */
function placeOf(document: SequenceDocument, track: Track, item: TrackItem, drag: Drag | null) {
  const { start, end } = framesOfItem(document, track, item)
  if (!drag || !isOf(drag.subject, item)) return { start, end, carried: false }
  if (drag.subject.kind !== 'segment') return { start: drag.start, end: drag.end, carried: true }
  if (drag.edge) return ['video', 'audio'].includes(track.kind) ? { start: Math.max(start, drag.start), end: Math.min(end, drag.end), carried: true } : { start, end, carried: false }
  const by = drag.start - document.segments.find(segment => segment.id === item.segmentId)!.startFrame
  return { start: start + by, end: end + by, carried: true }
}

function Lane({ document, track, main, total, drag, music, selected, coming, onChoose, onTake, onMenu }: {
  document: SequenceDocument; track: Track; main: boolean; music: MusicAsset | null; selected?: string; onChoose: (item: TrackItem) => void
  /** Frames in the width of the lane. It stays the same while something is carried, or the ground would move under the hand. */
  total: number; drag: Drag | null
  /** Animations that are being drawn in another size, which are still in the old one. */
  coming?: Resizing[]
  onTake?: (event: PointerEvent<HTMLElement>, item: TrackItem) => void; onMenu: (event: MouseEvent<HTMLElement>, item: TrackItem) => void
}) {
  const { sourceSeconds } = useDesk()
  const { stop, list } = useOneStop(track.items.length, track.items.findIndex(item => item.id === selected), 'ArrowLeft', 'ArrowRight')
  const edges = onTake && track.id !== 'finish:titles'
  const name = trackName(document, track.id, track.kind)
  const kind = track.id === brollTrackId ? 'broll' : track.kind
  return <TimelineLane kind={kind} name={name} icon={laneIcons[kind]} main={main} empty={!track.items.length} list={list}>
    {track.items.map((item, index) => {
      const { start, end, carried } = placeOf(document, track, item, drag)
      return <button type="button" key={item.id} className="timeline-item" data-item={item.id} data-carried={carried ? drag!.bad ? 'bad' : 'yes' : undefined} data-stop tabIndex={index === stop ? 0 : -1} aria-pressed={item.id === selected} aria-label={`${itemName(document, track, item, music)}, ${spanText(start, end)}`}
        title={itemLabel(document, item, music)} onClick={() => onChoose(item)} onPointerDown={event => onTake?.(event, item)} onContextMenu={event => onMenu(event, item)} style={timelinePlace(start, end, total)}>
        {track.kind === 'audio' && <Waveform projectId={document.source.projectId} sourceSeconds={sourceSeconds} document={document} item={item} />}
        <span>{itemLabel(document, item, music)}</span>
        {edges && <><i data-edge="start" /><i data-edge="end" /></>}
      </button>
    })}
    {coming?.map(({ id, step }) => <i key={id} className="timeline-coming" style={timelinePlace(step.startFrame, step.startFrame + step.toFrame - step.fromFrame, total)} />)}
  </TimelineLane>
}

/** Where the video of the stage is in this version. */
function Playhead({ document, preferred }: { document: SequenceDocument; preferred?: string }) {
  const { source } = useDesk()
  const frame = useSyncExternalStore(source.subscribe, () => lineOf(source, document.segments, preferred))
  return <TimelineLine total={document.durationFrames} frame={frame} nowhere="Esta parte da gravação não está na montagem" onGo={to => goToFrame(source, document, to)} />
}

/** The sound of a piece, cut from the waveform of the whole original. Only a drawing: without it the bar still says what it is. */
function Waveform({ projectId, sourceSeconds, document, item }: { projectId: string; sourceSeconds: number; document: SequenceDocument; item: TrackItem }) {
  const segment = segmentOf(document, item)
  const length = segment ? segment.sourceEndSeconds - segment.sourceStartSeconds : 0
  if (!segment || !(sourceSeconds > 0) || !(length > 0)) return null
  return <img alt="" src={`${API}/projects/${projectId}/waveform`} onError={event => { event.currentTarget.hidden = true }}
    style={{ width: `${100 * sourceSeconds / length}%`, left: `${-100 * segment.sourceStartSeconds / length}%` }} />
}
