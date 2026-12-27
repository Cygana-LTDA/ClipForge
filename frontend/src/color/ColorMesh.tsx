import { useRef, useState } from 'react'
import DragHandle from '../shared/DragHandle'
import { ColorNumber } from './ColorControl'
import { meshHome, meshRows, MESH_RIM, moveMesh, setGrids, stepOf, written } from './sequenceColor'
import type { ColorGridSpec, ColorLayer, MeshPoint } from './sequenceColor'

type Grids = { hue: number[][]; saturation: number[][] }
type Move = { start: Grids; point: MeshPoint; to: { hue: number; saturation: number } }

const place = (hue: number, chroma: number) => {
  const [angle, far] = [hue * Math.PI / 180, Math.min(1, chroma / MESH_RIM)]
  return { x: .5 + far * Math.cos(angle) / 2, y: .5 - far * Math.sin(angle) / 2 }
}
/** The colours of the circle by name, for the lists and for a screen reader. */
const hueName = (degrees: number) => ['rosa', 'vermelho', 'laranja', 'amarelo', 'verde-limão', 'verde', 'verde-água', 'ciano', 'azul-claro', 'azul', 'violeta', 'magenta'][Math.round(degrees / 30) % 12]
const ringNames = ['quase cinza', 'fraca', 'média', 'forte', 'muito forte']

/**
 * The mesh of the Color Warper on the circle of the colours: around is the hue and away from the middle is the intensity. A point goes with its
 * neighbours, because one alone soon passes over the next. The server decides what folds, and here the refusal becomes something to do.
 */
export default function ColorMesh({ layer, specs, refusal, refused, change, onRestore }: {
  layer: ColorLayer; specs: { hue: ColorGridSpec; saturation: ColorGridSpec }
  /** Why the server refused what is drawn, when it did. */
  refusal: string
  /** The point that folds, when that is why. */
  refused?: MeshPoint; change: (layer: ColorLayer) => void
  /** Back to the last colour the server took, when there is one. */
  onRestore?: () => void
}) {
  const [point, setPoint] = useState<MeshPoint>({ row: Math.min(1, specs.hue.rows - 1), column: 1 })
  const [reach, setReach] = useState(2)
  const box = useRef<HTMLDivElement>(null)
  // What the last move started from: with more neighbours it is made again from there.
  const [last, setLast] = useState<Move | null>(null)
  const dragging = useRef<{ start: Grids; point: MeshPoint } | null>(null)
  // Apart from the one above: the moves of the handle also reach the circle under it.
  const held = useRef<Grids | null>(null)
  const { rows, columns } = specs.hue
  const grids: Grids = { hue: meshRows(layer.grids, 'hue', specs.hue), saturation: meshRows(layer.grids, 'saturation', specs.saturation) }
  const at = ({ row, column }: MeshPoint) => {
    const home = meshHome({ row, column }, columns)
    return place(home.hue + grids.hue[row][column], home.chroma * grids.saturation[row][column])
  }
  const own = { hue: grids.hue[point.row][point.column], saturation: grids.saturation[point.row][point.column] }
  const farthest = Math.max(rows, columns / 2)

  function move(step: Move, neighbours = reach) {
    setLast(step)
    change(setGrids(layer, moveMesh(step.start, step.point, step.to, neighbours, specs), specs))
  }
  /** What a place on the circle means for a point: a turn, by the shorter way, and a factor. */
  function meaning(x: number, y: number, of: MeshPoint) {
    const home = meshHome(of, columns)
    const [right, up] = [2 * x - 1, 1 - 2 * y]
    const turn = Math.atan2(up, right) * 180 / Math.PI - home.hue
    return { hue: Math.round((turn + 900) % 360 - 180), saturation: Number((Math.hypot(right, up) * MESH_RIM / home.chroma).toFixed(2)) }
  }
  const nearest = (x: number, y: number) => {
    let [best, distance] = [point, Infinity]
    for (let row = 0; row < rows; row++) for (let column = 0; column < columns; column++) {
      const there = at({ row, column })
      const far = Math.hypot(there.x - x, there.y - y)
      if (far < distance) [best, distance] = [{ row, column }, far]
    }
    return best
  }
  const under = (event: { clientX: number; clientY: number; currentTarget: HTMLElement }) => {
    const { left, top, width, height } = event.currentTarget.getBoundingClientRect()
    return [(event.clientX - left) / width, (event.clientY - top) / height] as const
  }
  const line = (places: { x: number; y: number }[], closed: boolean) => places.map(({ x, y }, index) => `${index ? 'L' : 'M'}${x * 100} ${y * 100}`).join('') + (closed ? 'Z' : '')
  const every = (count: number) => Array.from({ length: count }, (_, index) => index)
  const home = meshHome(point, columns)
  const words = `${hueName(home.hue)}, ${ringNames[point.row] ?? `anel ${point.row + 1}`}`
  return <div className="color-mesh">
    <p className="color-note">Arraste uma cor: em volta do círculo muda o tom, para fora ou para dentro muda a intensidade. O centro é o cinza.</p>
    <div className="color-disc color-mesh-box" ref={box}
      onPointerDown={event => {
        if (event.button !== 0) return
        // The handle is what `data-gesture` marks: with the keyboard in it, one drag is one step to undo. Without the first line the browser would take it away again.
        event.preventDefault()
        event.currentTarget.querySelector<HTMLElement>('.drag-handle')?.focus({ preventScroll: true })
        const chosen = nearest(...under(event))
        setPoint(chosen)
        dragging.current = { start: grids, point: chosen }
        event.currentTarget.setPointerCapture(event.pointerId)
      }}
      onPointerMove={event => { if (dragging.current) move({ ...dragging.current, to: meaning(...under(event), dragging.current.point) }) }}
      onPointerUp={() => { dragging.current = null }} onPointerCancel={() => { dragging.current = null }}>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        {every(rows).map(row => <path key={row} d={line(every(columns).map(column => at({ row, column })), true)} />)}
        {every(columns).map(column => <path key={column} d={line([{ x: .5, y: .5 }, ...every(rows).map(row => at({ row, column }))], false)} />)}
        {every(rows).flatMap(row => every(columns).map(column => {
          const { x, y } = at({ row, column })
          return <circle key={`${row}:${column}`} cx={x * 100} cy={y * 100} r={1.3} data-refused={(refused?.row === row && refused.column === column) || undefined} />
        }))}
      </svg>
      <DragHandle box={box} shape="node" selected at={at(point)} label={`Ponto da malha: ${words}`} now={own.hue} min={specs.hue.min} max={specs.hue.max}
        text={`giro ${written(own.hue)}°, intensidade ${written(own.saturation)}`} onStart={() => { held.current = grids }}
        onDrag={({ x, y }) => { if (held.current) move({ start: held.current, point, to: meaning(x, y, point) }) }} onEnd={() => { held.current = null }}
        onNudge={(right, up) => move({ start: grids, point, to: { hue: own.hue - right, saturation: own.saturation + up * .02 } })}
        onRemove={() => move({ start: grids, point, to: { hue: specs.hue.default, saturation: specs.saturation.default } })} />
    </div>
    {refusal && <div className="color-refusal" role="alert">
      <p>{refused ? 'Assim uma cor passaria por cima da outra, no ponto em vermelho.' : refusal}</p>
      <div className="color-row">
        {refused && <button type="button" className="mini-button" disabled={!last || reach >= farthest}
          onClick={() => { setReach(reach + 1); if (last) move(last, reach + 1) }}>Levar mais vizinhos junto</button>}
        {onRestore && <button type="button" className="mini-button" onClick={onRestore}>Voltar à última malha aceita</button>}
      </div>
    </div>}
    <div className="color-pair">
      <label>Cor do ponto<select value={point.column} onChange={event => setPoint({ ...point, column: Number(event.target.value) })}>
        {every(columns).map(column => <option key={column} value={column}>{hueName(meshHome({ row: 0, column }, columns).hue)}</option>)}
      </select></label>
      <label>Intensidade do ponto<select value={point.row} onChange={event => setPoint({ ...point, row: Number(event.target.value) })}>
        {every(rows).map(row => <option key={row} value={row}>{ringNames[row] ?? `anel ${row + 1}`}</option>)}
      </select></label>
      <label>Giro (°)<ColorNumber label="Giro do ponto, em graus" value={own.hue} min={specs.hue.min} max={specs.hue.max} step={stepOf(specs.hue)}
        onChange={hue => move({ start: grids, point, to: { hue, saturation: own.saturation } })} /></label>
      <label>Multiplica a intensidade<ColorNumber label="Quanto multiplica a intensidade do ponto" value={own.saturation} min={specs.saturation.min} max={specs.saturation.max} step={.05}
        onChange={saturation => move({ start: grids, point, to: { hue: own.hue, saturation } })} /></label>
    </div>
    <label className="color-reach">Vizinhos que vão junto<input type="range" min={0} max={farthest} step={1} value={reach} aria-valuetext={reach ? `até ${reach} de distância` : 'nenhum'}
      onChange={event => setReach(event.target.valueAsNumber)} /><output>{reach || 'nenhum'}</output></label>
    <button type="button" className="mini-button" disabled={!layer.grids} onClick={() => { setLast(null); const { grids: _, ...rest } = layer; change(rest) }}>Zerar a malha</button>
  </div>
}
