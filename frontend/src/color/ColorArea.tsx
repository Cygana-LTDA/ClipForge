import { useCallback, useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import ToolIcon from '../sequence/tools/ToolIcon'
import type { FinishCapabilities } from '../sequence/base/sequenceAssembly'
import ColorAdjust from './ColorAdjust'
import ColorPicture from './ColorPicture'
import type { Recording } from './ColorRecording'
import ColorStyles from './ColorStyles'
import { readRecording } from './sequenceColorApi'
import type { ColorCapabilities } from './sequenceColor'
import { useColorDesk } from './useColorDesk'
import { useColourCards } from './useColourCards'
import type { ColorDesk, ColorDeskProps } from './useColorDesk'
import './SequenceColor.css'

/** The regions of the screen that this area fills. `over` covers the edited video, and `bar` is the end of the bar under it. */
export type ColorDocks = { styles?: HTMLElement | null; adjust?: HTMLElement | null; over: HTMLElement | null; bar: HTMLElement | null }
type Props = ColorDeskProps & { capabilities?: FinishCapabilities; docks: ColorDocks }

/** The colour on the editing screen (docs/index.html#cor-tela): the styles on the left, the video in the middle and the adjustments on the right. */
export default function ColorArea({ capabilities, docks, ...props }: Props) {
  // It starts with the area, and then stays out of sight: a reading goes on, and what is half done is still there.
  const [started, setStarted] = useState(props.shown)
  if (props.shown && !started) setStarted(true)
  const { path, saved, document } = props
  const { grade } = capabilities ?? {}
  const empty = !saved.segments.length || !document.segments.length
  const [recording, setRecording] = useState<Recording>({})
  const read = useCallback(() => {
    setRecording({})
    readRecording(path).then(value => setRecording({ value }), (error: unknown) => setRecording({ error }))
  }, [path])
  const ready = started && Boolean(grade) && !empty
  // oxlint-disable-next-line react/set-state-in-effect
  useEffect(() => { if (ready) read() }, [ready, read])
  if (!started) return null
  if (!capabilities || !grade || empty) return docks.styles ? createPortal(<p role="status">{capabilities ? 'Não há nenhum trecho para colorir nesta montagem.' : 'Carregando a cor…'}</p>, docks.styles) : null
  return <Area {...props} docks={docks} capabilities={{ ...capabilities, grade }} recording={recording} onReadAgain={read} />
}

function Area({ docks, stage, onReadAgain, ...props }: ColorDeskProps & { docks: ColorDocks; capabilities: FinishCapabilities & { grade: ColorCapabilities }; recording: Recording; onReadAgain: () => void }) {
  const desk: ColorDesk = useColorDesk({ ...props, stage, onReadAgain })
  const cards = useColourCards(props.path, props.capabilities.grade, props.shown)
  const { bare, over: { renewed } } = desk
  useEffect(() => { if (renewed) stage.cut() }, [renewed, stage])
  useEffect(() => {
    if (!bare) return
    stage.put('bare')
    return () => stage.put(null)
  }, [bare, stage])
  return <>
    {docks.styles && createPortal(<ColorStyles desk={desk} cards={cards} />, docks.styles)}
    {docks.adjust && createPortal(<ColorAdjust desk={desk} />, docks.adjust)}
    {docks.over && createPortal(<ColorPicture desk={desk} cards={cards} stage={stage} />, docks.over)}
    {docks.bar && createPortal(<Bar desk={desk} />, docks.bar)}
  </>
}

/** What goes beside the play button: comparing with calm, and a quick look without the colour. */
function Bar({ desk: { measuring, setMeasuring, bare, setBare, blind } }: { desk: ColorDesk }) {
  return <>
    <button type="button" className="tool-button" aria-pressed={measuring} disabled={blind} onClick={() => setMeasuring(!measuring)} aria-label="Comparar e medir" title="Antes e depois lado a lado, e os medidores da imagem"><ToolIcon name="compare" /><span>Comparar<span className="color-longer"> e medir</span></span></button>
    <button type="button" className="tool-button" aria-pressed={bare} title="Enquanto você segura, o vídeo aparece como veio da câmera"
      onPointerDown={event => { if (event.button === 0) { event.currentTarget.setPointerCapture(event.pointerId); setBare(true) } }} onPointerUp={() => setBare(false)} onPointerCancel={() => setBare(false)} onContextMenu={event => event.preventDefault()}
      onKeyDown={event => { if (event.key === ' ' || event.key === 'Enter') { event.preventDefault(); setBare(true) } }} onKeyUp={() => setBare(false)} onBlur={() => setBare(false)}><ToolIcon name="eye" />Segure para ver sem a cor</button>
  </>
}
