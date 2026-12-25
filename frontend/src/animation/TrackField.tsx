import { useId, useState } from 'react'
import { MAX_TRACK_POINTS, trackAt } from '@clipforge/animation'
import type { TrackPropSchema } from '@clipforge/animation'
import CurveEditor from './CurveEditor'
import type { CurveStretch } from './CurveEditor'
import { asArr, asObj } from './documentModel'
import type { Obj } from './documentModel'
import { layerFrame, readTrack } from './layerClock'
import type { LayerClock } from './layerClock'
import NumberInput from './NumberInput'
import TrackGraph from './TrackGraph'
import { holdsTime, holdsValue, onGrid, pointAdded, pointAtValue, releaseNode, releaseWord, valueStep } from './trackPoints'

const worth = (point: Obj) => ('node' in point ? 'nó ' + String(point.node) : String(point.value).replace('.', ','))
const moment = (point: Obj) => ('word' in point ? 'palavra ' + String(point.word) : point.from === 'end' ? String(point.frame) + ' q do fim' : 'q ' + String(point.frame))

function describe(track: Obj): string {
  const extra = ('repeat' in track ? ', que se repete' : '') + ('wobble' in track ? ', com tremor' : '')
  if ('link' in track) return 'Vínculo com ' + String(track.link) + extra
  if (!('points' in track)) return 'Tremor em volta de ' + String(track.value)
  const count = asArr(track.points).length
  return `Movimento em ${count} ${count === 1 ? 'ponto' : 'pontos'}${extra}`
}

/**
 * A value that moves: what it does in one line and, opened, its points in time and the curve of each stretch. How it
 * repeats, its wobble and what a link follows are in the JSON tab.
 */
export default function TrackField({ value, schema, pointer, label, clock, undo, onChange, onFix }: {
  value: Obj; schema: TrackPropSchema; pointer: string; label: string; clock?: LayerClock; undo?: { can: boolean; run: () => void }
  onChange: (value: Obj) => void
  /** Exchanges the movement for a fixed value. */
  onFix: () => void
}) {
  const name = useId()
  const linked = 'link' in value
  const written = asArr(value.points)
  const points = written.map(asObj)
  // A movement just made has one point: it opens to get the others.
  const [open, setOpen] = useState(points.length === 1)
  const [chosen, setChosen] = useState(0)
  const opens = linked || points.length > 0
  const point = Math.min(chosen, Math.max(0, points.length - 1))
  const count = linked ? 1 : points.length - 1
  const index = Math.min(point, count - 1)

  const track = open && !linked ? readTrack(value, clock) : null
  const read = track?.kind === 'points' ? track : null
  const frames = read && read.points.map(item => item.frame)
  const last = (clock?.timing.durationFrames ?? 1) - 1
  const now = layerFrame(clock)

  const curveText = linked ? value.curve : points[index]?.curve
  // Without a curve the engine goes in a straight line; the key is only written when one is chosen.
  const curve = curveText === undefined ? 'linear' : curveText
  const ends = linked ? asArr(value.to).map(end => String(end).replace('.', ',')) : points.slice(index, index + 2).map(worth)
  const length = frames && count > 0 ? frames[index + 1] - frames[index] : null
  const first = frames && clock?.start != null ? clock.start + frames[Math.max(0, index)] : null
  const share = first !== null && length ? (clock!.frame - first) / length : -1
  const stretch: CurveStretch = { from: ends[0] ?? '?', to: ends[1] ?? '?', frames: length, now: share >= 0 && share <= 1 ? share : null }

  const writePoints = (next: unknown[]) => onChange({ ...value, points: next })
  const writeCurve = (next: string) => (linked ? onChange({ ...value, curve: next })
    : writePoints(written.map((item, at) => (at === index ? { ...asObj(item), curve: next } : item))))
  const writeTime = (key: 'frame' | 'word', time: number) => writePoints(written.map((item, at) => (at === point ? { ...asObj(item), [key]: time } : item)))

  const repeats = 'repeat' in value
  const refusal = now === null ? 'Leve a prévia a um quadro desta camada para pôr um ponto nele.'
    : frames?.includes(now) ? `O quadro ${now} já tem um ponto.`
      : points.length >= MAX_TRACK_POINTS ? `O limite é de ${MAX_TRACK_POINTS} pontos.`
        : repeats && frames && (now < frames[0] || now > frames[frames.length - 1]) ? 'Num movimento que se repete, o ponto novo entra entre os que já existem.' : ''
  function add() {
    if (!read || !frames || now === null) return
    const span = Math.max(...read.points.map(item => item.value)) - Math.min(...read.points.map(item => item.value))
    // Where the value already is, so that the movement stays as it was; the wobble goes on over it.
    const next = pointAdded(written, frames, now, onGrid(trackAt({ ...read, wobble: undefined, repeat: undefined }, now), span ? valueStep(span) / 10 : .0001))
    writePoints(next.points)
    setChosen(next.index)
  }
  const least = repeats ? 2 : 1
  function remove(at: number) {
    writePoints(written.filter((_, position) => position !== at))
    setChosen(Math.max(0, at - 1))
  }
  const current = points[point]

  return <div className="animation-track" data-pointer={pointer} tabIndex={-1} data-open={open || undefined}>
    <div className="animation-row">
      <span>{describe(value)}.</span>
      {opens && <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Fechar' : linked ? 'Editar a curva' : 'Editar o movimento'}</button>}
      <button type="button" className="animation-link" onClick={onFix}>trocar por valor fixo</button>
    </div>
    {open && !linked && current && <>
      {read && frames
        ? <TrackGraph track={read} points={written} frames={frames} chosen={point} now={now} last={last} limits={schema} onChoose={setChosen}
          onSeek={clock!.start === null ? undefined : frame => clock!.onSeek(clock!.start! + frame)} onChange={writePoints} onRemove={points.length > least ? remove : undefined} />
        : <p className="animation-curve-broken" role="status">O desenho aparece quando os pontos estiverem na ordem do tempo e a duração for conhecida (um ponto por palavra precisa de «Validar na API»). Os números continuam aqui.</p>}
      <div className="animation-row">
        <button type="button" disabled={!read || refusal !== ''} onClick={add}>Pôr ponto no quadro {now ?? '?'}</button>
        <button type="button" disabled={points.length <= least} onClick={() => remove(point)}>Apagar o ponto {point + 1}</button>
        {undo && <button type="button" disabled={!undo.can} onClick={undo.run}>Desfazer</button>}
      </div>
      <p className="animation-muted">{refusal || 'Arraste um ponto para os lados (tempo) ou para cima e para baixo (valor). Tocar no desenho leva a prévia àquele quadro.'}</p>
      <div className="animation-point" role="group" aria-label={`Ponto ${point + 1} de ${points.length}`}>
        <div className="animation-row">
          <button type="button" disabled={point === 0} onClick={() => setChosen(point - 1)} aria-label="Ponto anterior">‹</button>
          <strong>Ponto {point + 1} de {points.length}</strong>
          <button type="button" disabled={point === points.length - 1} onClick={() => setChosen(point + 1)} aria-label="Próximo ponto">›</button>
        </div>
        <div className="animation-grid-2" key={point}>
          {holdsTime(current)
            ? <label className="animation-field"><span>Palavra da narração{frames && ` (quadro ${frames[point]})`}</span>
              <NumberInput label="Palavra da narração" value={current.word} min={0} step={1} onChange={next => writeTime('word', next)} /></label>
            : <label className="animation-field"><span>{current.from === 'end' ? 'Quadros antes do fim' : 'Quadro'} (0 a {last})</span>
              <NumberInput label={current.from === 'end' ? 'Quadros antes do fim' : 'Quadro'} value={current.frame} min={0} max={last} step={1} onChange={next => writeTime('frame', next)} /></label>}
          {holdsValue(current)
            ? <p className="animation-field">Valor: o do nó «{String(current.node)}» do caminho</p>
            : <label className="animation-field"><span>Valor ({String(schema.min).replace('.', ',')} a {String(schema.max).replace('.', ',')})</span>
              <NumberInput label="Valor" value={current.value} min={schema.min} max={schema.max} onChange={next => writePoints(pointAtValue(written, point, next))} /></label>}
        </div>
        {frames && holdsTime(current) && <p>Este ponto acompanha a palavra. <button type="button" onClick={() => writePoints(releaseWord(written, point, frames[point]))}>Soltar da palavra e deixar no quadro {frames[point]}</button></p>}
        {read && holdsValue(current) && <p>Este ponto acompanha o nó. <button type="button" onClick={() => writePoints(releaseNode(written, point, onGrid(read.points[point].value, .0001)))}>Soltar do nó e deixar o número</button></p>}
      </div>
    </>}
    {open && count > 0 && <>
      <h4>Curva{count > 1 && ' de cada trecho'}</h4>
      {count > 1 && <div className="animation-stretches" role="group" aria-label={'Trechos de ' + label}>
        {points.slice(0, -1).map((item, at) => <button key={at} type="button" aria-pressed={at === index} onClick={() => setChosen(at)}>
          <strong>Trecho {at + 1}</strong><span>{moment(item)} → {moment(points[at + 1])}</span>
        </button>)}
      </div>}
      <div className="animation-row">
        <span>De <strong>{stretch.from}</strong> a <strong>{stretch.to}</strong>{length ? ` em ${length} quadros (${(length / 30).toFixed(2).replace('.', ',')} s)` : ''}</span>
        {first !== null && length !== null && <button type="button" onClick={() => clock!.onSeek(first + Math.round(length / 2))}>Mostrar o meio na prévia</button>}
      </div>
      {ends[0] === ends[1] && <p className="animation-note">Os dois pontos têm o mesmo valor: nada se move aqui, seja qual for a curva.</p>}
      {typeof curve === 'string'
        ? <CurveEditor key={index} name={name} value={curve} pointer={pointer + (linked ? '/curve' : `/points/${index}/curve`)} stretch={stretch} onChange={writeCurve} />
        : <p className="animation-error">A curva deste trecho não é um texto. Corrija na aba JSON.</p>}
    </>}
    {open && linked && undo && <div className="animation-row"><button type="button" disabled={!undo.can} onClick={undo.run}>Desfazer</button></div>}
  </div>
}
