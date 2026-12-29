import type { HTMLAttributes, ReactNode } from 'react'
import { clockText } from '../base/sequenceTime'
import ToolIcon from '../tools/ToolIcon'
import type { ToolIconName } from '../tools/toolIcons'
import { rulerMarks } from './timelineMap'
import './timeline.css'

/** The pieces of a timeline that only draw: the one of a sequence is made of them, and so is the one of a vertical ad, which is only read. */

/** `total`: frames in the width. `from`: the frame where it begins, when the time it shows is of a recording. */
export function TimelineRuler({ total, scale, from = 0, children }: { total: number; scale: number; from?: number; children?: ReactNode }) {
  return <>
    <span className="timeline-name timeline-corner" />
    <div className="timeline-ruler">
      {rulerMarks(total / 30, scale).map(second => <span key={second} style={{ left: `${100 * second * 30 / total}%` }}>{clockText(from + second * 30).replace(/,0$/, '')}</span>)}
      {children}
    </div>
  </>
}

/** The line where the video is, over a native slider: so the ruler takes a click, a drag and the arrows. */
export function TimelineLine({ total, frame, nowhere, onGo }: {
  total: number; frame: number | null; onGo: (frame: number) => void
  /** What is said when the video shows something that is not in the timeline. */
  nowhere?: string
}) {
  return <>
    {frame !== null && <i className="timeline-head" style={{ left: `${100 * frame / total}%` }} />}
    <input type="range" min={0} max={Math.max(0, total - 1)} step={1} value={frame ?? 0} aria-label="Ponto do vídeo na linha do tempo"
      aria-valuetext={frame === null ? nowhere : clockText(frame)} onChange={event => onGo(Number(event.target.value))} />
  </>
}

export function TimelineLane({ kind, name, icon, main, empty, rows, list, children }: {
  kind: string; name: string; icon: ToolIconName; main?: boolean; empty?: boolean; children: ReactNode
  /** How many items may be one over the other. Without it the items never meet. */
  rows?: number; list?: HTMLAttributes<HTMLElement>
}) {
  return <div className="timeline-lane" role="group" data-kind={kind} aria-label={name} data-main={main || undefined} data-empty={empty || undefined}>
    <span className="timeline-name"><ToolIcon name={icon} /><span>{name}</span></span>
    <div className="timeline-items" style={rows ? { height: `${1.25 * rows}rem` } : undefined} {...list}>{children}</div>
  </div>
}
