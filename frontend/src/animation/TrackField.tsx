import { useId, useState } from 'react'
import { resolveTrack } from '@clipforge/animation'
import type { TrackTiming } from '@clipforge/animation'
import CurveEditor from './CurveEditor'
import type { CurveStretch } from './CurveEditor'
import { asArr, asObj } from './documentModel'
import type { Obj } from './documentModel'

/** When the values of the layer being edited happen. */
export type LayerClock = {
  timing: Pick<TrackTiming, 'durationFrames' | 'wordFrame'>
  /** First frame of the layer in the video; null while the preview does not have the layer. */
  start: number | null
  /** Frame of the preview. */
  frame: number
  onSeek: (frame: number) => void
}

export type UndoButton = { can: boolean; run: () => void }

/** The frame of each point, words included; null when it cannot be told here. */
function pointFrames(track: Obj, clock: LayerClock | undefined): number[] | null {
  const duration = clock?.timing.durationFrames
  if (typeof duration !== 'number' || !Number.isInteger(duration) || duration < 1) return null
  // Only the frames are read: how much a node of the path is worth does not change them.
  const { track: read } = resolveTrack({ points: track.points }, { ...clock!.timing, nodeAt: () => 0 })
  return read?.kind === 'points' ? read.points.map(point => point.frame) : null
}

const worth = (point: Obj) => ('node' in point ? 'nó ' + String(point.node) : String(point.value).replace('.', ','))
const moment = (point: Obj) => ('word' in point ? 'palavra ' + String(point.word) : point.from === 'end' ? String(point.frame) + ' q do fim' : 'q ' + String(point.frame))

function describe(track: Obj): string {
  const extra = ('repeat' in track ? ', que se repete' : '') + ('wobble' in track ? ', com tremor' : '')
  if ('link' in track) return 'Vínculo com ' + String(track.link) + extra
  if (!('points' in track)) return 'Tremor em volta de ' + String(track.value)
  const count = asArr(track.points).length
  return `Movimento em ${count} ${count === 1 ? 'ponto' : 'pontos'}${extra}`
}

/** A value that moves: what it does in one line and, opened, the curve of each stretch. The rest of it is in the JSON tab. */
export default function TrackField({ value, pointer, label, clock, undo, onChange, onFix }: {
  value: Obj; pointer: string; label: string; clock?: LayerClock; undo?: UndoButton
  onChange: (value: Obj) => void
  /** Exchanges the movement for a fixed value. */
  onFix: () => void
}) {
  const name = useId()
  const [open, setOpen] = useState(false)
  const [chosen, setChosen] = useState(0)
  const points = asArr(value.points).map(asObj)
  const linked = 'link' in value
  const count = linked ? 1 : points.length - 1
  const index = Math.min(chosen, count - 1)
  const frames = open && !linked ? pointFrames(value, clock) : null

  const written = linked ? value.curve : points[index]?.curve
  // Without a curve the engine goes in a straight line; the key is only written when one is chosen.
  const curve = written === undefined ? 'linear' : written
  const ends = linked ? asArr(value.to).map(end => String(end).replace('.', ',')) : points.slice(index, index + 2).map(worth)
  const length = frames && frames[index + 1] - frames[index]
  const first = frames && clock?.start != null ? clock.start + frames[index] : null
  const share = first !== null && length ? (clock!.frame - first) / length : -1
  const stretch: CurveStretch = { from: ends[0] ?? '?', to: ends[1] ?? '?', frames: length, now: share >= 0 && share <= 1 ? share : null }

  function write(next: string) {
    onChange(linked ? { ...value, curve: next }
      : { ...value, points: asArr(value.points).map((point, at) => (at === index ? { ...asObj(point), curve: next } : point)) })
  }

  return <div className="animation-track" data-pointer={pointer} tabIndex={-1}>
    <div className="animation-row">
      <span>{describe(value)}.</span>
      {count > 0 && <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Fechar a curva' : 'Editar a curva'}</button>}
      <button type="button" className="animation-link" onClick={onFix}>trocar por valor fixo</button>
    </div>
    {open && count > 0 && <>
      {count > 1 && <div className="animation-stretches" role="group" aria-label={'Trechos de ' + label}>
        {points.slice(0, -1).map((point, at) => <button key={at} type="button" aria-pressed={at === index} onClick={() => setChosen(at)}>
          <strong>Trecho {at + 1}</strong><span>{moment(point)} → {moment(points[at + 1])}</span>
        </button>)}
      </div>}
      <div className="animation-row">
        <span>De <strong>{stretch.from}</strong> a <strong>{stretch.to}</strong>{length ? ` em ${length} quadros (${(length / 30).toFixed(2).replace('.', ',')} s)` : ''}</span>
        {first !== null && length !== null && <button type="button" onClick={() => clock!.onSeek(first + Math.round(length / 2))}>Mostrar o meio na prévia</button>}
        {undo && <button type="button" disabled={!undo.can} onClick={undo.run}>Desfazer</button>}
      </div>
      {ends[0] === ends[1] && <p className="animation-note">Os dois pontos têm o mesmo valor: nada se move aqui, seja qual for a curva.</p>}
      {!linked && !frames && <p className="animation-muted">A duração deste trecho ainda não é conhecida aqui (ponto por palavra, ou erro no tempo). A forma da curva é a mesma.</p>}
      {typeof curve === 'string'
        ? <CurveEditor key={index} name={name} value={curve} pointer={pointer + (linked ? '/curve' : `/points/${index}/curve`)} stretch={stretch} onChange={write} />
        : <p className="animation-error">A curva deste trecho não é um texto. Corrija na aba JSON.</p>}
    </>}
  </div>
}
