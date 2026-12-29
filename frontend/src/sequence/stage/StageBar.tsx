import type { ReactNode } from 'react'
import { clockText } from '../base/sequenceTime'
import ToolIcon from '../tools/ToolIcon'
import './stage.css'

/** What is under the video of the stage: playing, the time, and what each video has to say. */
export function StageBar({ playing, frame, total, disabled, onToggle, children }: {
  playing: boolean; frame: number; total: number; disabled?: boolean; onToggle: () => void; children?: ReactNode
}) {
  return <div className="stage-bar">
    <button type="button" className="primary stage-play" disabled={disabled} onClick={onToggle} aria-keyshortcuts="Space" title="Tocar ou pausar (barra de espaço)"><ToolIcon name={playing ? 'pause' : 'play'} />{playing ? 'Pausar' : 'Tocar'}</button>
    <span className="stage-time"><b>{clockText(frame)}</b> / {clockText(total)}</span>
    {children}
  </div>
}
