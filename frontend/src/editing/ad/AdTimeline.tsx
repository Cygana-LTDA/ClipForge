import { useId, useMemo, useState } from 'react'
import type { CSSProperties } from 'react'
import { useOneStop } from '../../shared/useOneStop'
import { clockText, framesOf, secondsOf, spanText } from '../../sequence/base/sequenceTime'
import { TimelineLane, TimelineLine, TimelineRuler } from '../../sequence/timeline/TimelineParts'
import { timelinePlace } from '../../sequence/timeline/timelineMap'
import { listeningKindLabels } from './adApi'
import type { ListeningItem, VerticalAdDetail } from './adApi'
import { itemStatus, statusLabels } from './adListening'
import { adTimeline } from './adLanes'
import type { AdSpan } from './adLanes'
import { useClock } from './useAdPlayer'
import type { AdPlayer } from './useAdPlayer'

/** What a click opens. Each one also takes the video there. */
export type AdOpening = { point: (item: ListeningItem) => void; take: (id: string) => void; music: () => void }

/** The timeline of an ad: it shows and leads to the point, and changes nothing, because the ad is made by the agent. */
export default function AdTimeline({ ad, items, player, chosen, opening, onVoices }: {
  ad: VerticalAdDetail; items: ListeningItem[]; player: AdPlayer; opening: AdOpening
  /** The point and the take that are open. */
  chosen: { point?: string; take?: string }
  /** Goes back to the map of the voices, when it has given its place to this. */
  onVoices?: () => void
}) {
  const id = useId()
  const [scale, setScale] = useState(1)
  const line = useMemo(() => adTimeline(ad, items, player.length), [ad, items, player.length])
  const { total, music } = line
  const go = (frame: number) => player.goTo(secondsOf(frame))
  const openTake = (take: AdSpan) => { go(take.start); opening.take(take.id) }
  const turn = music?.within ?? (music?.turn != null ? { start: music.turn, end: music.turn + 1 } : null)
  return <section className="sequence-timeline" aria-labelledby={id}>
    <header className="timeline-bar">
      {onVoices && <button type="button" className="mini-button" onClick={onVoices}>Ver o mapa de vozes</button>}
      <p className="ad-who">Quem monta este anúncio é o agente. Peça a mudança a ele.</p>
      <h3 id={id}><span>Linha do tempo</span><small>{total ? clockText(total) : ''}</small></h3>
      <label className="timeline-scale">Ampliar<input type="range" min={1} max={12} step={.5} value={scale} onChange={event => setScale(Number(event.target.value))} /></label>
    </header>
    {!total ? <p className="timeline-empty">Os tempos aparecem aqui quando o vídeo for montado.</p> : <div className="timeline-scroll">
      <div className="timeline-lanes" style={{ '--scale': scale } as CSSProperties}>
        <TimelineRuler total={total} scale={scale}><Line player={player} total={total} /></TimelineRuler>
        <Lane kind="points" name="A escuta" icon="listen" total={total} spans={line.points} rows={line.rows} chosen={chosen.point} onChoose={point => opening.point(point.item)}
          label={point => `${listeningKindLabels[point.item.kind] ?? point.item.kind}: ${point.name}, ${statusLabels[itemStatus(point.item)].toLowerCase()}`} state={point => itemStatus(point.item)} />
        <Lane kind="captions" name="Legendas" icon="caption" total={total} spans={line.captions} chosen={chosen.take} onChoose={openTake} label={caption => `Legenda do trecho ${caption.id}: ${caption.name}`} />
        <Lane kind="video" name="Trechos" icon="clips" main total={total} spans={[...line.ends, ...line.takes].sort((a, b) => a.start - b.start)} chosen={chosen.take}
          onChoose={take => line.takes.includes(take) ? openTake(take) : go(take.start)} label={take => line.takes.includes(take) ? `Trecho ${take.name}` : take.name} />
        <TimelineLane kind="music" name="Música" icon="music" empty={!music}>
          {music && <button type="button" className="timeline-item" style={timelinePlace(0, total, total)} title={`${music.file}${music.at && ` · vira: ${music.at}`}`}
            onClick={() => { if (turn) go(turn.start); opening.music() }}><span>{music.file}{music.at && <small> · vira: {music.at}</small>}</span></button>}
          {turn && <i className={music!.within ? 'ad-turn-within' : 'ad-turn'} style={timelinePlace(turn.start, turn.end, total)} />}
        </TimelineLane>
      </div>
    </div>}
  </section>
}

/** Only this draws again while the video plays. */
function Line({ player, total }: { player: AdPlayer; total: number }) {
  const frame = Math.min(framesOf(useClock(player)), total)
  return <TimelineLine total={total} frame={frame} onGo={to => player.goTo(secondsOf(to))} />
}

function Lane<Span extends AdSpan & { row?: number }>({ kind, name, icon, main, total, spans, rows, chosen, label, state, onChoose }: {
  kind: string; name: string; icon: 'listen' | 'caption' | 'clips'; main?: boolean; total: number; spans: Span[]; rows?: number; chosen?: string
  label: (span: Span) => string; state?: (span: Span) => string; onChoose: (span: Span) => void
}) {
  const { stop, list } = useOneStop(spans.length, spans.findIndex(span => span.id === chosen), 'ArrowLeft', 'ArrowRight')
  return <TimelineLane kind={kind} name={name} icon={icon} main={main} empty={!spans.length} rows={rows} list={list}>
    {spans.map((span, index) => <button type="button" key={span.id} className="timeline-item" data-stop tabIndex={index === stop ? 0 : -1} aria-pressed={span.id === chosen} data-status={state?.(span)}
      aria-label={`${label(span)}, ${spanText(span.start, span.end)}`} title={label(span)} style={{ ...timelinePlace(span.start, span.end, total), ...(span.row !== undefined && { top: `${span.row * 1.25}rem`, bottom: 'auto', height: '1.25rem' }) }}
      onClick={() => onChoose(span)}><span>{span.name}</span></button>)}
  </TimelineLane>
}
