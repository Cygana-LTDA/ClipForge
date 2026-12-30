import { useRef } from 'react'
import { ColorControl, MoveButton } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import ColorWork from './ColorWork'
import { addPart, asLayer, changePart, combineNames, dropKeys, fromLayer, gapReason, invertMask, invertPart, isMovingWindow, isWindow, keyFrames, maskControlNames, maskNames, maskScale, newPart, partTitle, putParts,
  removePart, splitSide, togglePath } from './sequenceColorMask'
import type { MaskCapabilities, MaskKind, MaskPart } from './sequenceColorMask'
import { STRENGTH } from './sequenceColor'
import type { ColorLayer } from './sequenceColor'
import { spanText } from '../sequence/base/sequenceTime'
import { followTime } from './useSegmentWork'
import type { SegmentWork } from './useSegmentWork'

type Props = {
  layer: ColorLayer; known: MaskCapabilities; clock: number; change: (layer: ColorLayer) => void
  /** The segment, in frames, and where it begins on the clock of the keys. */
  offset: number; length: number; onGo: (frame: number) => void
  /** Where the segment begins in the video, to say a moment as the ruler of the timeline does. */
  start: number
  /** The window has just followed a face, and nobody looked at it yet. */
  justFollowed: boolean
  chosen: MaskPart | undefined; onChoose: (id: string) => void
  /** The next drag over the picture makes the window. */
  drawing: boolean; onDrawing: (on: boolean) => void
  dropping: boolean; onDropping: (on: boolean) => void; dropNote: string
  /** The mask is on the screen, in black and white. */
  seen: boolean; onSee: (on: boolean) => void
  /** The person of this segment was not cut out yet. */
  uncut: boolean; onCut: () => void
  /** With the window as it is now, or looking for the face by itself. */
  onFollow: (withWindow: boolean) => void
  work: SegmentWork
}

const groups: { title: string; names: string[] }[] = [
  { title: 'A cor', names: ['hueStart', 'hueEnd', 'hueSoftness'] }, { title: 'A intensidade e o brilho', names: ['saturationStart', 'saturationEnd', 'saturationSoftness', 'lumaStart', 'lumaEnd', 'lumaSoftness'] },
]

/** Where in the picture a layer acts (docs/index.html#cor-tela): the parts of its mask, and what each one needs. */
export default function ColorMask(props: Props) {
  const { layer, known, change, chosen, onChoose, onDrawing, onDropping, seen, onSee, onFollow } = props
  const adding = useRef<HTMLDetailsElement>(null)
  const { mask } = layer
  const parts = mask?.parts ?? []
  const full = parts.length >= known.maxParts
  const add = (type: string) => {
    const part = newPart(type, mask)
    change(addPart(layer, part))
    onChoose(part.id)
    if (adding.current) adding.current.open = false
    // What comes next is on the picture: drawing the window, or pointing at the colour.
    onDrawing(isWindow(part, known))
    onDropping(type === 'range')
  }
  const offered = Object.keys(known.types)
  return <div className="color-mask">
    {!mask ? <>
      <p className="color-note">Escolha uma parte da imagem, e o resto fica como está.</p>
      <ul className="color-choices">{offered.map(type => <li key={type}><button type="button" onClick={() => add(type)}>{maskNames[type]?.name ?? type}<small>{maskNames[type]?.about} {maskNames[type]?.english}</small></button></li>)}
        {known.types.ellipse && <li><button type="button" disabled={Boolean(props.work.work)} onClick={() => onFollow(false)}>Rosto, seguido sozinho<small>Acha o rosto e faz a janela andar com ele. Leva {followTime(props.length)}, mais a espera na fila. Face Tracking</small></button></li>}</ul>
      <ColorWork mode="mask-follow" work={props.work} />
    </> : <>
      <div className="color-row">
        <button type="button" className="mini-button" aria-pressed={seen} onClick={() => onSee(!seen)} title="Branco: o ajuste age inteiro. Preto: não age">Ver a parte escolhida</button>
        <button type="button" className="mini-button" onClick={() => { onDrawing(false); onDropping(false); onSee(false); change(putParts(layer, [])) }}>Valer na imagem inteira</button>
      </div>
      <label className="assembly-check"><input type="checkbox" checked={Boolean(mask.invert)} onChange={event => change(invertMask(layer, event.target.checked))} />
        <span>Pelo avesso<small> age em tudo, menos aqui</small></span></label>
      <ol className="color-parts" aria-label="Partes da imagem">{parts.map(part => {
        const title = partTitle(mask, part)
        return <li key={part.id} data-chosen={part === chosen || undefined}>
          <button type="button" aria-pressed={part === chosen} onClick={() => { onChoose(part.id); onDrawing(false); onDropping(false) }}>{title}{part !== parts[0] && <small>{(combineNames[part.combine ?? 'add'] ?? part.combine!).split(':')[0].toLowerCase()}</small>}</button>
          <button type="button" className="mini-button" aria-label={`Tirar a parte: ${title}`} title="Tirar esta parte" onClick={() => { onDrawing(false); onDropping(false); change(removePart(layer, part.id)) }}>×</button></li>
      })}</ol>
      <details className="color-add" ref={adding} onKeyDown={event => { if (event.key === 'Escape' && adding.current?.open) { event.preventDefault(); event.stopPropagation(); adding.current.open = false } }}>
        <summary className="mini-button" aria-disabled={full || undefined}>Juntar outra parte</summary>
        {full ? <p>São no máximo {known.maxParts} partes.</p> : <ul>{offered.map(type => <li key={type}><button type="button" onClick={() => add(type)}>{maskNames[type]?.name ?? type}<small>{maskNames[type]?.about}</small></button></li>)}</ul>}
      </details>
      {chosen && known.types[chosen.type] ? <Part key={chosen.id} {...props} part={chosen} kind={known.types[chosen.type]} title={partTitle(mask, chosen)} first={chosen === parts[0]} />
        : chosen && <p>Esta versão da tela não conhece a parte «{chosen.type}». Ela fica como está.</p>}
    </>}
  </div>
}

function Part({ part, kind, title, first, layer, known, clock, change, offset, length, start, justFollowed, onGo, drawing, onDrawing, dropping, onDropping, dropNote, uncut, onCut, onFollow, work }: Props & { part: MaskPart; kind: MaskKind; title: string; first: boolean }) {
  const put = (next: MaskPart) => change(changePart(layer, part.id, () => next))
  const editing: LayerEditing = { layer: asLayer(part), clock, change: next => put(fromLayer(next)), canMove: kind.keys ? length <= known.maxMovingFrames : null }
  const control = (name: string) => kind.values[name] && <ColorControl key={name} {...editing} name={name} spec={kind.values[name]} label={maskControlNames[name] ?? name} scale={maskScale(kind.values[name])} />
  const rest = Object.keys(kind.values).filter(name => !groups.some(({ names }) => names.includes(name)))
  const busy = Boolean(work.work)
  return <section className="color-part" aria-label={title}>
    <h4>{title}</h4>
    {!first && <label>Como se junta às partes de cima<select value={part.combine ?? 'add'} onChange={event => put({ ...part, combine: event.target.value })}>
      {known.combine.map(word => <option key={word} value={word}>{combineNames[word] ?? word}</option>)}</select></label>}
    {kind.keys && <>
      <div className="color-row">
        <button type="button" className="mini-button" aria-pressed={drawing} onClick={() => onDrawing(!drawing)}>Desenhar na imagem</button>
        {kind.points && <button type="button" className="mini-button" disabled={part.points!.length >= kind.points.max} onClick={() => put(splitSide(part))}>Mais um ponto</button>}
      </div>
      <p className="color-note">{drawing ? part.type === 'gradient' ? 'Arraste na imagem: comece onde o efeito é inteiro e solte onde ele acaba.' : 'Arraste na imagem para desenhar a janela.'
        : `Na imagem, arraste a janela ou use as setas do teclado nas alças.${kind.points ? ' Delete tira o ponto escolhido.' : ''}`}</p>
      {part.type === 'ellipse' && <>
        <div className="color-row"><button type="button" className="secondary" disabled={busy} onClick={() => onFollow(true)}>Seguir o rosto desta janela</button></div>
        <p className="color-note">Ponha a janela no rosto antes. Ela segue o rosto <strong>deste quadro até o fim do trecho</strong>. Leva {followTime(length - (clock - offset))}, mais a espera na fila.</p>
        <ColorWork mode="mask-follow" work={work} />
        {justFollowed && !busy && <div className="color-card is-warning" role="status"><p><strong>Confira a janela no vídeo.</strong> Ela pode ter seguido um reflexo, ou largado o rosto no meio, sem o programa perceber. Toque o trecho e olhe. Se ela estiver no lugar errado, pare nesse momento, ponha a janela no rosto e use de novo <strong>Seguir o rosto desta janela</strong>.</p></div>}
      </>}
      <WindowKeys part={part} kind={kind} editing={editing} put={put} clock={clock} offset={offset} length={length} start={start} onGo={onGo} title={title} />
    </>}
    {part.type === 'range' && <>
      <div className="color-white"><button type="button" className="mini-button" aria-pressed={dropping} onClick={() => onDropping(!dropping)}>Conta-gotas da cor</button>
        <p role="status">{dropNote || 'Aponte na imagem a cor que quer separar.'}</p></div>
      {!part.values && <p className="color-note">Sem apontar uma cor, a faixa pega todas.</p>}
    </>}
    {part.type === 'person' && (work.work?.mode === 'person-mask' || uncut ? <div className="color-card">
      <p><strong>Falta recortar a pessoa neste trecho.</strong> Até lá, este ajuste não aparece na prévia. Leva {work.personTime}, mais a espera na fila, e é uma vez só: depois fica guardado.</p>
      <ColorWork mode="person-mask" work={work} />
      {work.work?.mode !== 'person-mask' && <div className="color-row"><button type="button" className="primary" disabled={busy} onClick={onCut}>Recortar a pessoa</button></div>}
    </div> : <p className="color-note">Pega todas as pessoas que aparecem, sem separar uma da outra.</p>)}
    <div className="color-controls">
      <ColorControl {...editing} canMove={null} name={STRENGTH} spec={known.strength} label={maskControlNames[STRENGTH]} scale={maskScale(known.strength)} />
      {rest.filter(name => !['x', 'y', 'width', 'height'].includes(name)).map(control)}
    </div>
    <label className="assembly-check"><input type="checkbox" checked={Boolean(part.invert)} onChange={event => put(invertPart(part, event.target.checked))} /><span>Só esta parte pelo avesso</span></label>
    {kind.values.x && <details className="color-blend"><summary>Lugar e tamanho em números</summary><div className="color-controls">{['x', 'y', 'width', 'height'].map(control)}</div></details>}
    {groups.map(group => kind.values[group.names[0]] && <details key={group.title} className="color-blend" open={Boolean(part.values)}><summary>{group.title}</summary><div className="color-controls">{group.names.map(control)}</div></details>)}
  </section>
}

/** The window along the time. A face that was followed has dozens of keys, so they are walked through and not listed. */
function WindowKeys({ part, put, clock, offset, length, start, onGo, title, kind, editing }: { part: MaskPart; kind: MaskKind; editing: LayerEditing; put: (part: MaskPart) => void; clock: number; offset: number; length: number; start: number
  onGo: (frame: number) => void; title: string }) {
  const frames = keyFrames(part)
  const inside = frames.filter(frame => frame >= offset && frame < offset + length)
  const [before, after] = [inside.findLast(frame => frame < clock), inside.find(frame => frame > clock)]
  const path = ['x', 'y', 'width', 'height', 'rotation'].some(name => part.keys?.[name])
  const here = frames.includes(clock)
  return <>
    <div className="color-window-path"><MoveButton name={`lugar e tamanho, ${title}`} moving={path} disabled={!editing.canMove} onClick={() => put(togglePath(part, kind, clock))} />
      <span>{path ? 'O lugar e o tamanho mudam com o tempo' : 'Mudar o lugar e o tamanho com o tempo'}</span></div>
    {!editing.canMove && <p className="color-note">Só um trecho de até 2 minutos pode ter janela em movimento. Divida o trecho antes.</p>}
    {isMovingWindow(part) && <>
      <p className="color-note">{frames.length} {frames.length === 1 ? 'ponto no tempo' : 'pontos no tempo'}. Mover a janela marca um no momento que está na tela.</p>
      <div className="color-row" role="group" aria-label={`Pontos no tempo da ${title.toLowerCase()}`}>
        <button type="button" className="mini-button" disabled={before === undefined} onClick={() => onGo(before! - offset)}>Anterior</button>
        <button type="button" className="mini-button" disabled={after === undefined} onClick={() => onGo(after! - offset)}>Próximo</button>
        <button type="button" className="mini-button" disabled={!here || frames.length < 2} onClick={() => put(dropKeys(part, clock))}>Apagar o de agora</button>
      </div></>}
    {part.unseen && part.unseen.length > 0 && <div className="color-card is-warning"><p><strong>O rosto não foi visto em {part.unseen.length === 1 ? 'uma parte' : `${part.unseen.length} partes`} do trecho.</strong> Ali a janela espera parada. Confira e, se precisar, mova à mão.</p>
      <ul>{part.unseen.map(gap => { const [from, to] = [Math.max(0, gap.startFrame - offset), Math.min(length, gap.endFrame - offset) - 1]
        return to >= from && <li key={gap.startFrame}><button type="button" className="mini-button" onClick={() => onGo(from)}>Ir para {spanText(start + from, start + to + 1)}</button> {gapReason(gap.reason)}</li> })}</ul></div>}
  </>
}
