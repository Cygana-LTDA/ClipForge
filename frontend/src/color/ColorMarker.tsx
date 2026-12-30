import { useEffect, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import DragHandle from '../shared/DragHandle'
import { fetchPicture, reasonOf } from './sequenceColorApi'
import { between, holds, moved, pairName, subjectNames } from './sequenceColorAuto'
import type { Region, Subject } from './sequenceColorAuto'
import { latestOnly } from '../shared/latestOnly'
import { clamp } from './sequenceColor'
import type { Marking } from './useColorAuto'

/** Where the picture of a segment comes from, and how long it is. */
/** `frame`: the one of the sequence that stands for a moment of the segment, which has no picture at every one (`picturedAt`). */
export type MarkSource = { startFrame: number; length: number; at: number; frame: (at: number) => number; url: (frame: number) => { url: string; colors?: string } }
type Draft = { at: number; region?: Region }
type Place = { x: number; y: number }

const percent = (value: number) => `${Math.round(100 * value)}%`

/**
 * Marks a rectangle on a frame, by the mouse or by the keyboard; for a pair, the same thing in two segments side by side (docs/index.html#cor-tela). The
 * picture is the one that is measured: the recording with the colour the segment has now.
 */
export default function ColorMarker({ marking, sourceOf, onCancel }: { marking: Marking; sourceOf: (segmentId: string) => MarkSource; onCancel: () => void }) {
  const { title, about, panes, pair, onDone } = marking
  const top = useRef<HTMLDivElement>(null)
  const [drafts, setDrafts] = useState<Draft[]>(() => panes.map(({ segmentId, region, source }) => {
    const { startFrame, length, at } = source ?? sourceOf(segmentId)
    return { at: region ? clamp(region.frame - startFrame, 0, length - 1) : at, region }
  }))
  const [subject, setSubject] = useState<Subject>(pair?.subject ?? 'same-thing')
  const [typed, setTyped] = useState(pair?.name ?? '')
  const own = pairName(subject, pair?.taken ?? [])
  const name = typed.trim() || own
  const repeated = pair?.taken.includes(name)
  // The keyboard goes with the eyes, and comes back to the button that opened this.
  useEffect(() => {
    const before = document.activeElement
    top.current?.focus()
    return () => { if (before instanceof HTMLElement) requestAnimationFrame(() => before.focus()) }
  }, [])
  const missing = drafts.flatMap(({ region }, index) => (region ? [] : [panes[index].title]))
  return <section className="color-marker" ref={top} tabIndex={-1} aria-labelledby="color-marker-title">
    <header>
      <h3 id="color-marker-title">{title}</h3>
      <p>{about} Arraste o mouse sobre a imagem para desenhar um retângulo, ou use «Pôr a marca no meio» e as setas do teclado.</p>
    </header>
    <div className="color-marker-panes" data-two={panes.length > 1 || undefined}>
      {panes.map((pane, index) => <MarkPicture key={pane.segmentId + index} title={pane.title} source={pane.source ?? sourceOf(pane.segmentId)} draft={drafts[index]}
        onDraft={change => setDrafts(now => now.map((draft, position) => (position === index ? change(draft) : draft)))} />)}
    </div>
    <footer>
      {pair && <>
        <fieldset><legend>O que há nas duas marcas?</legend>
          {(Object.keys(subjectNames) as Subject[]).map(key => <label key={key} className="assembly-check">
            <input type="radio" name="subject" checked={subject === key} onChange={() => setSubject(key)} /><span>{subjectNames[key].name}</span></label>)}
          <small>{subjectNames[subject].about}</small>
        </fieldset>
        <label className="color-marker-name">Nome da marca<input value={typed} maxLength={60} placeholder={own} onChange={event => setTyped(event.target.value)} />
          {repeated && <span className="color-bad" role="alert">Já há uma marca com este nome.</span>}</label>
      </>}
      <div className="color-row">
        <button type="button" className="primary" disabled={missing.length > 0 || repeated} onClick={() => onDone(drafts.map(({ region }) => region!), { subject, name })}>{pair ? 'Usar as duas marcas' : 'Usar a marca'}</button>
        <button type="button" className="secondary" onClick={onCancel}>Cancelar</button>
        <p role="status" className="color-note">{missing.length ? `Falta marcar${panes.length > 1 ? `: ${missing.join(' e ')}` : ''}.` : ''}</p>
      </div>
    </footer>
  </section>
}

function MarkPicture({ title, source, draft: { at, region }, onDraft }: { title: string; source: MarkSource; draft: Draft; onDraft: (change: (draft: Draft) => Draft) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const drag = useRef<{ from: Place; box: Region | null } | null>(null)
  const [picture, setPicture] = useState<{ url: string; of: string; ratio: number } | null>(null)
  const [failure, setFailure] = useState('')
  const [attempt, setAttempt] = useState(0)
  const frame = source.frame(at)
  const { url, colors } = source.url(frame)
  const wanted = `${url} ${colors ?? ''}`
  const pictures = useRef<ReturnType<typeof latestOnly<{ url: string; colors?: string; of: string }, { url: string; ratio: number }>> | null>(null)
  useEffect(() => {
    let shown = ''
    const live = latestOnly<{ url: string; colors?: string; of: string }, { url: string; ratio: number }>(async (ask, signal) => {
      const blob = await fetchPicture(ask.url, signal, ask.colors)
      const { width, height } = await createImageBitmap(blob)
      return { url: URL.createObjectURL(blob), ratio: width / height }
    }, {
      done: (made, { of }) => { URL.revokeObjectURL(shown); shown = made.url; setPicture({ ...made, of }); setFailure('') },
      failed: error => setFailure(reasonOf(error)),
    }, 8000)
    pictures.current = live
    return () => { live.cancel(); URL.revokeObjectURL(shown) }
  }, [])
  useEffect(() => { pictures.current?.ask({ url, colors, of: wanted }) }, [url, colors, wanted, attempt])

  // A mark is of one frame, because people move: on another one it is not drawn.
  const here = region?.frame === frame ? region : null
  const put = (next: Omit<Region, 'frame'>) => onDraft(now => ({ ...now, region: { ...next, frame } }))
  const under = (event: PointerEvent): Place => {
    const { left, top, width, height } = box.current!.getBoundingClientRect()
    return { x: (event.clientX - left) / width, y: (event.clientY - top) / height }
  }
  const middle = () => {
    put({ x: .45, y: .45, width: .1, height: .1 })
    requestAnimationFrame(() => box.current?.querySelector<HTMLElement>('.drag-handle')?.focus())
  }
  const says = here && `Marca de ${percent(here.width)} por ${percent(here.height)} da imagem, a ${percent(here.x)} da esquerda e ${percent(here.y)} do alto`
  const corners = here && [{ x: here.x, y: here.y }, { x: here.x + here.width, y: here.y + here.height }]
  return <figure className="color-mark-pane" title={title}>
    <figcaption>{title}</figcaption>
    <div className="color-mark-stage">
      <div className="color-picture" ref={box} data-dropping="" aria-label={`Quadro: ${title}`} role="group" style={picture ? { aspectRatio: picture.ratio, '--picture-ratio': picture.ratio } as React.CSSProperties : undefined}
        onPointerDown={event => {
          if (event.button !== 0 || !picture) return
          event.preventDefault()
          event.currentTarget.setPointerCapture(event.pointerId)
          const from = under(event)
          drag.current = { from, box: here && holds(here, from) ? here : null }
        }}
        onPointerMove={event => {
          if (!drag.current) return
          const [{ from, box: start }, to] = [drag.current, under(event)]
          put(start ? moved(start, start.x + to.x - from.x, start.y + to.y - from.y) : between(from, to))
        }}
        onPointerUp={() => { drag.current = null }} onPointerCancel={() => { drag.current = null }}>
        {picture && <img src={picture.url} alt={`Quadro ${at} de ${title}`} draggable={false} />}
        {here && corners && <>
          <span className="color-mark" aria-hidden="true" style={{ left: percent2(here.x), top: percent2(here.y), width: percent2(here.width), height: percent2(here.height) }} />
          <DragHandle box={box} shape="square" at={{ x: here.x + here.width / 2, y: here.y + here.height / 2 }} label={`Mover a marca, ${title}`} now={Math.round(100 * here.x)} min={0} max={100} text={says!} bubble="Mover"
            onDrag={to => put(moved(here, to.x - here.width / 2, to.y - here.height / 2))} onNudge={(right, up) => put(moved(here, here.x + right / 100, here.y - up / 100))} />
          {corners.map((corner, index) => <DragHandle key={index} box={box} shape="node" selected at={corner} label={`${index ? 'Canto de baixo, à direita' : 'Canto de cima, à esquerda'}, ${title}`}
            now={Math.round(100 * corner.x)} min={0} max={100} text={says!} bubble={`${percent(here.width)} × ${percent(here.height)}`}
            onDrag={to => put(between(to, corners[1 - index]))} onNudge={(right, up) => put(between({ x: corner.x + right / 100, y: corner.y - up / 100 }, corners[1 - index]))} />)}
        </>}
      </div>
      {failure && <div className="color-failure" role="alert"><p>{failure}</p><button type="button" className="secondary" onClick={() => { setFailure(''); setAttempt(attempt + 1) }}>Tentar de novo</button></div>}
    </div>
    <div className="color-time">
      <label>Quadro<input type="range" min={0} max={source.length - 1} step={1} value={at} aria-label={`Quadro de ${title}`} onChange={event => { const next = event.target.valueAsNumber; onDraft(now => ({ ...now, at: next })) }} /></label>
      <output>{at} de {source.length - 1}</output>
    </div>
    <div className="color-row">
      <button type="button" className="mini-button" disabled={!picture} onClick={middle}>Pôr a marca no meio</button>
      {region && !here && <button type="button" className="mini-button" onClick={() => onDraft(now => ({ ...now, at: region.frame - source.startFrame }))}>Voltar ao quadro da marca ({region.frame - source.startFrame})</button>}
      <p role="status" className="color-note">{picture?.of !== wanted && !failure ? 'Carregando a imagem…' : says ? `${says}.` : region ? 'A marca vale só no quadro em que foi feita. Desenhe outra aqui, ou volte a ele.' : 'Nada marcado.'}</p>
    </div>
  </figure>
}
const percent2 = (value: number) => `${100 * value}%`
