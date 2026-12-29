import { useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import ColorAuto from './ColorAuto'
import ColorCurves from './ColorCurves'
import ColorEffects from './ColorEffects'
import ColorExport from './ColorExport'
import { Controls, LayerHeader, Layers, StyleControls } from './ColorLayers'
import ColorLibrary from './ColorLibrary'
import ColorMarker from './ColorMarker'
import ColorMask from './ColorMask'
import type { MarkSource } from './ColorMarker'
import ColorPreview from './ColorPreview'
import ColorRecording from './ColorRecording'
import type { Recording } from './ColorRecording'
import ColorWheels from './ColorWheels'
import ColorWindow from './ColorWindow'
import { ColorKeys } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import { gestureOf, record, redo, seal, startHistory, undo } from '../animation/documentHistory'
import { isTyped } from '../shared/isTyped'
import { request } from '../shared/projectMedia'
import { both, pickRange, pickWhite, readNotices, reasonOf } from './sequenceColorApi'
import type { ColorNotice } from './sequenceColorApi'
import { measureRefusal, panelText, withOthers } from './sequenceColorAuto'
import type { Found, PanelColors } from './sequenceColorAuto'
import type { FinishCapabilities, Operation, SequenceDocument, VideoFinish } from '../sequence/base/sequenceAssembly'
import { currentFinish } from '../sequence/base/sequenceFinishForm'
import { addPart, changePart, followed, followProblem, heldAt, isWindow, newPart, partTitle, personBlocks, placedLayers, regionOf, setNumbers, usesPerson, withoutGaps } from './sequenceColorMask'
import type { FollowReport } from './sequenceColorMask'
import { FACE, useColorAuto } from './useColorAuto'
import { refusalOf } from './sequenceColorWords'
import { useColorLibrary } from './useColorLibrary'
import { useSegmentWork } from './useSegmentWork'
import { useSequenceScreen } from '../sequence/base/useSequenceScreen'
import { ADJUST, addLayer, adjustGroups, asConversion, changeLayer, colorOperation, convertGrade, convertRefusal, copyRefusal, copyTargets, currentMath, cutFinish, emptyGrade, freshIds, gradeText, gradeToSave,
  hasConversions, hasEffects, isConversion, isOn, layerId, putEffect, layerTitle, lengthOf, newLayer, oldColors, oldCurves, pictureAt, sequenceGrade, setValue, shiftGrade, STRENGTH, typeName, ungrouped, usesOldColors, written } from './sequenceColor'
import type { ColorCapabilities, ColorEffect, ColorLayer, Grade } from './sequenceColor'

type Props = {
  path: string; revisionId: string; document: SequenceDocument
  /** Null is the colour of the whole sequence, which comes after the one of each segment. */
  segmentId: string | null
  capabilities: FinishCapabilities & { grade: ColorCapabilities }
  recording: Recording; onReadRecording: () => void
  /** Operations already in the batch, which the document does not show. */
  batch: Operation[]; most: number
  /** Writes a new version with these operations only; the answer is why it did not. */
  onSave: (operations: Operation[]) => Promise<Error | null>
  onStage: (operations: Operation[]) => void
  onClose: () => void
}

/** A cut keeps its framing in its own revision, and the first finishing of the segment has to repeat it. */
async function framingOf(document: SequenceDocument, segmentId: string, batch: Operation[], screen: { width: number; height: number }): Promise<VideoFinish | undefined> {
  const segment = document.segments.find(item => item.id === segmentId)
  if (!segment?.editRevisionId || !segment.clipId || currentFinish('finish-video', document, segmentId, batch)) return undefined
  const revisions = await request<{ id: string; document: Parameters<typeof cutFinish>[0] }[]>(`/clips/${segment.clipId}/edit-revisions`)
  const saved = revisions.find(revision => revision.id === segment.editRevisionId)
  if (!saved) throw new Error('A versão do corte deste trecho não foi encontrada, e sem ela o enquadramento se perderia.')
  return cutFinish(saved.document, screen, document.original)
}

const tabs = [['light', 'Luz e branco'], ['wheels', 'Rodas'], ['curves', 'Curvas'], ['intensity', 'Cor']] as const
type Tab = typeof tabs[number][0]
type Place = 'adjust' | 'library' | 'out'
const DEFAULT_CUBES = [17, 33, 65, 129]

/** The colour of a segment or of the whole sequence, over the whole window (docs/index.html#cor-tela). Every number that leaves here goes in the document, and the server makes the colour. */
export default function ColorPanel({ path, revisionId, document: sequence, segmentId, capabilities, recording, onReadRecording, batch, most, onSave, onStage, onClose }: Props) {
  const { grade: known, gradeUse } = capabilities
  const whole = segmentId === null
  const { format } = useSequenceScreen()
  const dialog = useRef<HTMLDialogElement>(null)
  const [at, setAt] = useState(0)
  const [local, setLocal] = useState(0)
  // The version may change under the panel, when what was on its way to the server arrives: nothing that was done here is lost then.
  const exists = (id: string) => sequence.segments.some(item => item.id === id)
  // In the whole sequence the picture is the one of the segment under the slider.
  const shown = whole ? pictureAt(sequence, at)! : { segmentId, frame: Math.min(local, lengthOf(sequence.segments.find(item => item.id === segmentId)!) - 1) }
  const segment = sequence.segments.find(item => item.id === shown.segmentId)!
  const { frame } = shown
  const current = useMemo(() => currentFinish('finish-video', sequence, shown.segmentId, batch), [sequence, shown.segmentId, batch])
  const wholeSaved = useMemo(() => sequenceGrade(sequence, batch), [sequence, batch])
  const offset = current?.offset ?? 0
  const opened = (whole ? wholeSaved : current?.settings.grade) ?? null
  const start = () => startHistory(panelText({ own: opened && (opened.layers.length || hasEffects(opened)) ? opened : addLayer(emptyGrade(known), newLayer(ADJUST, emptyGrade(known)), known), others: {} }))
  const [history, setHistory] = useState(start)
  const [from, setFrom] = useState(gradeText(opened))
  if (from !== gradeText(opened)) {
    setFrom(gradeText(opened))
    // Untouched, it shows the colour that the segment has now. What the person did stays.
    if (!history.past.length && !history.future.length) setHistory(start())
  }
  // `received`: what other segments accepted here. It is in the same history, so one step undoes a proposal in all of them.
  const { own: grade, others: given } = useMemo(() => JSON.parse(history.present) as PanelColors, [history.present])
  const received = useMemo(() => Object.fromEntries(Object.entries(given).filter(([id]) => sequence.segments.some(item => item.id === id))), [given, sequence])
  /** The colour of now, for an answer that was asked for some time ago. */
  const latest = useRef(history.present)
  useEffect(() => { latest.current = history.present }, [history.present])
  const kept = useMemo(() => gradeToSave(grade), [grade])
  const text = useMemo(() => kept && JSON.stringify(kept), [kept])
  const [chosen, setChosen] = useState(() => grade.layers.at(-1)?.id ?? '')
  const [place, setPlace] = useState<Place>('adjust')
  const [visited, setVisited] = useState(false)
  const [tab, setTab] = useState<Tab>('light')
  const [leftOld, setLeftOld] = useState(false)
  const [refusal, setRefusal] = useState<Error | null>(null)
  const [accepted, setAccepted] = useState<string | null>(null)
  const [dropping, setDropping] = useState<false | 'white' | 'range'>(false)
  const [dropNote, setDropNote] = useState('')
  // The mask of the layer: the part in the hand, whether the next drag draws it, and whether it is on the screen in black and white.
  const [partId, setPartId] = useState('')
  const [drawing, setDrawing] = useState(false)
  const [seesMask, setSeesMask] = useState(false)
  const [uncut, setUncut] = useState(false)
  const [renewed, setRenewed] = useState(0)
  const [pictureSize, setPictureSize] = useState({ width: 16, height: 9 })
  const work = useSegmentWork(path, revisionId, personBlocks(sequence, segment.id))
  const [checked, setCopies] = useState<string[]>([])
  const copies = checked.filter(exists)
  const [convertAll, setConvertAll] = useState(false)
  const [withWhole, setWithWhole] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const reading = useRef<AbortController | null>(null)
  const closing = useRef(false)

  const hasOld = !whole && usesOldColors(current?.settings) && !opened && !leftOld
  // The last layer can be taken away too: then there is none.
  const layer = grade.layers.find(item => item.id === chosen) ?? grade.layers.at(-1)
  const changed = gradeText(kept) !== gradeText(opened)
  const siblings = whole ? [] : sequence.segments.filter(item => item.id !== segmentId)
  /** The batch with what the other segments received here. */
  const pending = useMemo(() => withOthers(batch, received, (id, colour) => colorOperation(sequence, id, batch, colour)), [sequence, batch, received])
  const targets = whole ? [] : copyTargets(sequence, copies, pending, kept, offset)
  const conversions = grade.layers.filter(item => isConversion(item, known))
  // Every segment comes from the one recording of the project. One that receives the whole colour already receives the conversion with it.
  const numbered = (id: string) => { const index = sequence.segments.findIndex(item => item.id === id); return `${index + 1} · ${sequence.segments[index].label}` }
  const waiting = siblings.filter(({ id }) => !targets.includes(id) && !(conversions.length && hasConversions(currentFinish('finish-video', sequence, id, pending)?.settings.grade, conversions, known)))
    .map(({ id }) => ({ id, reason: convertRefusal(sequence, id, pending, conversions, known) }))
  const convertible = waiting.filter(item => !item.reason)
  const toConvert = convertAll && conversions.length ? convertible : []
  // A copy takes the place of what the segment received, and a conversion goes over it.
  const receivers = Object.keys(received).filter(id => !targets.includes(id) && !toConvert.some(item => item.id === id))
  const changing = Number(changed) + targets.length + toConvert.length + receivers.length
  const dirty = changing > 0
  const clock = whole ? segment.startFrame + frame : offset + frame
  const span = whole ? { offset: 0, length: sequence.durationFrames } : { offset, length: lengthOf(segment) }
  const canMove = whole || !capabilities.gradeMotion || span.length <= capabilities.gradeMotion.maxFrames
  const library = useColorLibrary(visited)
  // A technical table converts the recording, and that is of each segment.
  const offered = useMemo(() => (whole ? { ...known, types: Object.fromEntries(Object.entries(known.types).filter(([, type]) => !type.first)) } : known), [whole, known])

  // ---- The automatic colour ----
  const gradeOf = (id: string) => (id === segmentId ? grade : received[id] ?? currentFinish('finish-video', sequence, id, batch)?.settings.grade ?? emptyGrade(known))
  const measured = whole ? [] : sequence.segments.map(({ id }) => ({ id, title: numbered(id),
    refusal: measureRefusal(sequence, id, id !== segmentId && usesOldColors(currentFinish('finish-video', sequence, id, pending)?.settings)) }))
  /** What a reading looks at: the segment, from one of its frames on. */
  const spanFrom = (from = 0) => { const item = itemOf(sequence, segment.id); return item && { ...item, startFrame: segment.startFrame + from, endFrame: segment.endFrame } }
  // For the skin: every window that a layer of this segment already has, which may be on the right face of two.
  const windows = whole || !known.masks ? [] : grade.layers.flatMap(item => item.mask?.parts.filter(entry => isWindow(entry, known.masks!)).map(entry => ({ area: `${item.id}/${entry.id}`, title: `«${layerTitle(item)}» (${partTitle(item.mask!, entry).toLowerCase()})`, part: entry })) ?? [])
  const windowFor = async (area: string) => {
    if (area !== FACE) return windows.find(item => item.area === area)?.part ?? null
    const wanted = spanFrom()
    const found = wanted && await work.run<FollowReport>('mask-follow', wanted)
    if (found && !found.part) work.fail('mask-follow', followProblem(found, true))
    return found?.part ?? null
  }
  const auto = useColorAuto({ path, revisionId, segmentId, order: measured.filter(({ refusal }) => !refusal).map(({ id }) => id), gradeOf, windowFor })
  /** The proposal on the screen, which may be of another segment. */
  const view = place === 'adjust' ? auto.looking : undefined
  const [looks, setLooks] = useState<Record<string, number>>({})
  const recorded = useRef<HTMLDivElement>(null)
  const middleOf = (id: string) => Math.floor(lengthOf(sequence.segments.find(item => item.id === id)!) / 2)
  const frameOf = (id: string) => (whole || id === segmentId ? frame : looks[id] ?? middleOf(id))
  const offsetOf = (id: string) => (whole || id === segmentId ? offset : currentFinish('finish-video', sequence, id, batch)?.offset ?? 0)
  const seenId = view?.answer.segmentId ?? segment.id
  const seen = sequence.segments.find(item => item.id === seenId)!
  const textOf = (colour: Grade) => { const written = gradeToSave(colour); return written && JSON.stringify(written) }
  const markSource = (id: string): MarkSource => {
    const { startFrame } = sequence.segments.find(item => item.id === id)!
    const colour = textOf(gradeOf(id))
    const base = `${path}/revisions/${revisionId}/segments/${id}/color/frame?frame=`
    return { startFrame, length: lengthOf(sequence.segments.find(item => item.id === id)!), at: frameOf(id),
      url: at => (colour ? { url: `${base}${at}&clock=${offsetOf(id) + at - startFrame}`, colors: `{"segment":${colour},"sequence":null}` } : { url: `${base}${at}` }) }
  }
  function accept(found: Found[]) {
    const mine = found.find(({ answer }) => answer.segmentId === segmentId)
    const rest = found.filter(item => item !== mine)
    setHistory(now => record(now, panelText({ own: mine?.grade ?? grade, others: { ...received, ...Object.fromEntries(rest.map(item => [item.answer.segmentId, item.grade!])) } })))
    if (mine) setChosen(mine.answer.layers[0].layer.id)
    setCopies(copies.filter(id => !rest.some(({ answer }) => answer.segmentId === id)))
    auto.close()
  }
  /** One step to undo, for the segments that still have no conversion. */
  function convertAndMeasure(conversion: ColorLayer, ids: string[]) {
    const made = Object.fromEntries(ids.filter(id => !gradeOf(id).layers.some(item => isOn(item) && isConversion(item, known))).map(id =>
      [id, convertGrade(gradeOf(id), [{ ...conversion, id: layerId(typeName(conversion.type), gradeOf(id).layers.map(item => item.id)) }], known)]))
    const { [segmentId ?? '']: mine = grade, ...rest } = made
    setHistory(now => record(now, panelText({ own: mine, others: { ...received, ...rest } })))
    void auto.measure(id => ({ segmentId: id, grade: made[id] ?? gradeOf(id) }))
  }
  function toCamera() {
    auto.close()
    requestAnimationFrame(() => {
      const list = recorded.current?.querySelector('select')
      list?.closest('details')?.setAttribute('open', '')
      list?.focus()
    })
  }

  useEffect(() => { dialog.current?.showModal() }, [])
  // Whoever puts the dropper down, by any way, no longer wants the colour that is being read.
  useEffect(() => () => reading.current?.abort(), [dropping])
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  function put(next: Grade) {
    setError('')
    // Read now: by the time React runs the change, the element that made it may be gone.
    const gesture = gestureOf(document.activeElement)
    setHistory(now => record(now, panelText({ own: next, others: received }), gesture))
  }
  const change = (next: ColorLayer) => put(changeLayer(grade, layer?.id ?? '', now => currentMath(now, next, grade, known)))
  // ---- Where the layer acts ----
  const masks = !whole && layer && known.types[layer.type] && !isConversion(layer, known) ? known.masks : undefined
  const part = masks && (layer!.mask?.parts.find(item => item.id === partId) ?? layer!.mask?.parts[0])
  const holding = place === 'adjust' && !auto.task && !auto.marking ? part : undefined
  /** Leaves what was being done over the picture. */
  const rest = () => { setDropping(false); setDrawing(false); setDropNote('') }
  async function cut() {
    const wanted = spanFrom()
    if (wanted && await work.run('person-mask', wanted)) setRenewed(now => now + 1)
  }
  /** Follows the face under the window of now, from this frame on, or looks for the only one there is. The answer is a window with ordinary keys. */
  async function follow(withWindow: boolean) {
    if (!layer || !masks) return
    const { id } = layer
    const held = withWindow && part ? regionOf(heldAt(part, masks.types[part.type], clock, pictureSize), pictureSize) : null
    const wanted = spanFrom(held ? frame : 0)
    if (!wanted) return
    rest()
    const found = await work.run<FollowReport>('mask-follow', { ...wanted, ...(held && { reframeRegion: held }) })
    if (!found) return
    const { part: face } = found
    if (!face) { work.fail('mask-follow', followProblem(found)); return }
    // Over the colour of now, which may have changed meanwhile, and only where the window still is.
    const mask = (JSON.parse(latest.current) as PanelColors).own.layers.find(item => item.id === id)?.mask
    if (!withWindow && (mask?.parts.length ?? 0) >= masks.maxParts) { work.fail('mask-follow', `O rosto foi seguido, mas a máscara já tem ${masks.maxParts} partes. Tire uma e siga o rosto de novo.`); return }
    const entered = part && withWindow ? part.id : newPart('ellipse', mask).id
    setHistory(now => {
      const colours = JSON.parse(now.present) as PanelColors
      return record(now, panelText({ ...colours, own: changeLayer(colours.own, id, item => (withWindow ? changePart(item, entered, window => followed(window, face)) : addPart(item, { ...face, id: entered }))) }))
    })
    setPartId(entered)
  }
  /** What closing the panel would throw away besides the colour: it closes after a version is saved too. The cut-out of a person goes on without it. */
  const unfinished = auto.run ? 'a medida que está correndo' : auto.ready.length ? 'a proposta que você ainda não aceitou' : work.work?.mode === 'mask-follow' ? 'a janela que está seguindo o rosto' : ''
  function close() {
    if (busy || ((dirty || unfinished) && !window.confirm(!unfinished ? 'Descartar as alterações não salvas?' : dirty ? `Descartar as alterações não salvas e ${unfinished}?` : `Descartar ${unfinished}?`))) return
    closing.current = true
    onClose()
  }
  const go = (next: Place) => { setPlace(next); rest(); setSeesMask(false); if (next === 'library') setVisited(true) }

  // On the window: when the element with the keyboard goes away, the page has it and the panel would hear nothing.
  const pressed = useRef<(event: KeyboardEvent) => void>(() => {})
  useEffect(() => {
    pressed.current = event => {
      if (event.defaultPrevented) return
      if (event.key === 'Escape') {
        // Here and not in `onCancel`: the browser lets a page refuse a second Esc only on the key itself.
        event.preventDefault()
        if (event.repeat) return
        if (auto.marking) auto.setMarking(null); else if (auto.run) auto.cancel(); else if (dropping || drawing) rest(); else if (auto.task && place === 'adjust') auto.close(); else close()
        return
      }
      if (!(event.ctrlKey || event.metaKey) || isTyped(event.target instanceof Element ? event.target : null)) return
      const key = event.key.toLowerCase()
      if (key !== 'z' && key !== 'y') return
      event.preventDefault()
      if (!busy && !auto.task) setHistory(key === 'y' || event.shiftKey ? redo : undo)
    }
  })
  useEffect(() => {
    const down = (event: KeyboardEvent) => pressed.current(event)
    const up = (event: KeyboardEvent) => { if (!isTyped(event.target instanceof Element ? event.target : null)) setHistory(seal) }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    return () => { window.removeEventListener('keydown', down); window.removeEventListener('keyup', up) }
  }, [])

  async function finish(action: 'save' | 'stage') {
    if (unfinished && !window.confirm(`O painel fecha, e ${unfinished} fica de fora. Continuar assim mesmo?`)) return
    setBusy(true)
    setError('')
    try {
      const operations: Operation[] = []
      if (whole) { if (changed) operations.push({ op: 'grade-sequence', settings: kept }) } else {
        if (changed) operations.push(colorOperation(sequence, segmentId, batch, kept, await framingOf(sequence, segmentId, batch, format)))
        for (const id of targets) {
          const there = currentFinish('finish-video', sequence, id, batch)?.offset ?? 0
          operations.push(colorOperation(sequence, id, batch, kept && shiftGrade(withoutGaps(kept), there - offset), await framingOf(sequence, id, batch, format)))
        }
        for (const { id } of toConvert) {
          operations.push(colorOperation(sequence, id, batch, convertGrade(gradeOf(id), conversions, known), await framingOf(sequence, id, batch, format)))
        }
        for (const id of receivers) operations.push(colorOperation(sequence, id, batch, gradeToSave(received[id]), await framingOf(sequence, id, batch, format)))
      }
      if (operations.length > most) throw new Error(`Ainda ${most === 1 ? 'cabe 1 mudança' : `cabem ${most} mudanças`}, e aqui são ${operations.length}. Aplique as que esperam, ou mude menos trechos de uma vez.`)
      if (action === 'stage') { onStage(operations); return }
      const reason = await onSave(operations)
      setError(reason ? reasonOf(reason, grade) : '')
      if (!reason) { setCopies([]); setConvertAll(false); setHistory(now => record(now, panelText({ own: grade, others: {} }))) }
    } catch (reason) { setError(reasonOf(reason)) }
    setBusy(false)
  }

  async function drop(pixels: number[][]) {
    if (!layer) return
    const controller = new AbortController()
    reading.current?.abort()
    reading.current = controller
    setDropNote('Lendo o ponto…')
    try {
      if (dropping === 'range') {
        const values = await pickRange(path, { grade, layer: layer.id, frame: clock, pixels })
        if (controller.signal.aborted || !part || !masks) return
        setHistory(now => {
          const colours = JSON.parse(now.present) as PanelColors
          return record(now, panelText({ ...colours, own: changeLayer(colours.own, layer.id, item => changePart(item, part.id, range => setNumbers(range, values, masks.types.range, clock))) }))
        })
        setDropNote('Faixa posta nesta cor. Confira em «Ver a máscara».')
        setDropping(false)
        return
      }
      const { temperature, tint } = await pickWhite(path, { grade, layer: layer.id, frame: clock, pixels })
      if (controller.signal.aborted) return
      const { values } = known.types[layer.type]
      // Over the colour of now: a control may have moved while the server was answering.
      setHistory(now => {
        const colours = JSON.parse(now.present) as PanelColors
        return record(now, panelText({ ...colours, own: changeLayer(colours.own, layer.id, item => setValue(setValue(item, 'temperature', temperature, values.temperature, clock), 'tint', tint, values.tint, clock)) }))
      })
      setDropNote(`Temperatura ${written(temperature)} e matiz ${written(tint)}.`)
      setDropping(false)
    } catch (reason) { if (!controller.signal.aborted) setDropNote(reasonOf(reason, grade)) }
  }

  const under = whole ? current?.settings.grade ?? null : null
  const { notices, growth } = useNotices(path, grade, under, known)
  const offersConversion = !whole && !conversions.length && recording.value?.hint?.type === 'hdr'
  const said = notices.filter(notice => !(offersConversion && notice.code === 'hdr-not-converted'))
  const blocked = Boolean(refusal) || busy
  const { layer: refusedLayer, halation: refusedHalation, mesh: refusedPoint, text: refused } = refusal ? refusalOf(refusal, grade) : { text: '' }
  // Saved before the server refused it: the controls that would take it away are not shown for a conversion.
  const cleaned = refusedLayer && asConversion(refusedLayer, known)
  const type = layer && known.types[layer.type]
  const editing: LayerEditing | null = layer ? { layer, clock, change, canMove: canMove && !type?.first } : null
  const specs = type ? { ...type.values, ...(type.takesStrength && { [STRENGTH]: known.strength }) } : {}
  const underText = useMemo(() => under && JSON.stringify(under), [under])
  const wholeText = useMemo(() => wholeSaved && JSON.stringify(wholeSaved), [wholeSaved])
  const restore = accepted ? () => put(JSON.parse(accepted) as Grade) : undefined
  const places: [Place, string][] = [['adjust', 'Ajuste'], ['library', 'Estilos e LUTs'], ['out', siblings.length ? 'Copiar e exportar' : 'Exportar']]
  return <dialog ref={dialog} className="color-panel" aria-labelledby="color-title"
    // Ways of closing that are not a key, as the gesture of a phone. The one of a file field also comes up to here, and is only of that field.
    onCancel={event => { if (event.target !== event.currentTarget) return; event.preventDefault(); if (auto.marking) auto.setMarking(null); else if (dropping || drawing) rest(); else close() }}
    // A browser may close it all the same. With changes inside, it comes back.
    onClose={event => { if (event.target === event.currentTarget && !closing.current) dialog.current?.showModal() }}
    // One drag, or one key held, is one step to undo.
    onPointerUp={() => setHistory(seal)}>
    <header className="color-header">
      <h2 id="color-title">{whole ? 'Cor da sequência inteira' : 'Cor'} <small>{whole ? `${sequence.segments.length} ${sequence.segments.length === 1 ? 'trecho' : 'trechos'}` : segment.label} · {(span.length / 30).toFixed(1).replace('.', ',')} s</small></h2>
      <div className="color-row">
        <button type="button" className="mini-button" disabled={!history.past.length || busy || Boolean(auto.task)} onClick={() => setHistory(undo)}>Desfazer</button>
        <button type="button" className="mini-button" disabled={!history.future.length || busy || Boolean(auto.task)} onClick={() => setHistory(redo)}>Refazer</button>
      </div>
      <p role="status">{busy ? 'Gravando…' : refusal ? 'Cor recusada: a imagem mostra a última aceita' : dirty ? `Alterações não gravadas${changing > Number(changed) ? ` em ${changing} ${changing === 1 ? 'trecho' : 'trechos'}` : ''}` : 'Sem alterações'}</p>
      <div className="color-row color-actions">
        <button type="button" className="secondary" disabled={busy} onClick={close}>Fechar</button>
        <button type="button" className={batch.length ? 'primary' : 'secondary'} disabled={!dirty || blocked || hasOld} onClick={() => void finish('stage')}
          title="Junta com as outras mudanças que esperam, para gravar tudo de uma vez">Juntar às mudanças</button>
        {!batch.length && <button type="button" className="primary" disabled={!dirty || blocked || hasOld} onClick={() => void finish('save')}>Gravar nova versão</button>}
      </div>
    </header>
    {error && <p role="alert" className="color-error">{error}</p>}
    {/* What was changed now would not be in the version that is being written, and the panel closes with it. */}
    <div className="color-body" inert={busy}>
      <div className="color-view" inert={Boolean(auto.marking)}>
      <ColorPreview path={path} revisionId={revisionId} segment={seen} item={itemOf(sequence, seen.id)} frame={frameOf(seen.id)} offset={offsetOf(seen.id)} known={known}
        onFrame={value => {
          const inside = Math.min(lengthOf(seen) - 1, Math.max(0, value))
          if (whole) setAt(seen.startFrame + inside); else if (seen.id === segmentId) setLocal(inside); else setLooks(now => ({ ...now, [seen.id]: inside }))
        }}
        editing={whole ? 'sequence' : 'segment'} grade={whole ? underText : view ? textOf(view.grade ?? gradeOf(seen.id)) : text} against={view?.grade ? textOf(gradeOf(seen.id)) : undefined} whole={whole ? text : withWhole ? wholeText : null}
        video={whole ? both(underText, text) : both(view ? textOf(view.grade ?? gradeOf(seen.id)) : text, wholeText)}
        timeline={whole ? { length: sequence.durationFrames, at, onGo: setAt } : undefined}
        tools={!whole && wholeSaved && <button type="button" className="mini-button" aria-pressed={withWhole} onClick={() => setWithWhole(!withWhole)}
          aria-label="Mostrar também a cor da sequência" title="A cor da sequência inteira entra por cima desta no vídeo">Com a da sequência</button>}
        dropping={dropping} onDrop={pixels => void drop(pixels)} onCancelDrop={rest}
        masked={seesMask && holding ? layer!.id : null} onUncut={setUncut} renewed={renewed}
        overlay={holding && isWindow(holding, masks!) ? size => <Sized size={size} onSize={setPictureSize}><ColorWindow key={holding.id} size={size} part={holding} kind={masks!.types[holding.type]} clock={clock} drawing={drawing} onDrawn={() => setDrawing(false)}
          change={next => change(changePart(layer!, holding.id, () => next))} /></Sized> : undefined}
        onAnswer={(answered, reason) => { if (view) return; setRefusal(reason); if (!reason) setAccepted(answered) }} />
      </div>
      {auto.marking && <ColorMarker key={auto.marking.title + auto.marking.panes.map(({ segmentId: id }) => id).join()} marking={auto.marking} sourceOf={markSource} onCancel={() => auto.setMarking(null)} />}
      <div className="color-side-panel" inert={Boolean(auto.marking)}>
        {hasOld ? <OldColors settings={current!.settings} onLeave={() => setLeftOld(true)} onClose={onClose} /> : <>
          <div className="color-tabs color-places" role="group" aria-label="Partes do painel">
            {places.map(([key, label]) => <button key={key} type="button" aria-pressed={place === key} onClick={() => go(key)}>{label}</button>)}
          </div>
          {refusal && (place !== 'adjust' || layer?.type !== 'color-warper') && <div className="color-refusal" role="alert"><p>{refused}</p>
            {refusedLayer && (place !== 'adjust' || refusedLayer !== layer) && !auto.task && <button type="button" className="mini-button" onClick={() => { go('adjust'); setChosen(refusedLayer.id); rest() }}>Ir para a camada</button>}
            {cleaned && cleaned.left.length > 0 && <button type="button" className="mini-button" onClick={() => put(changeLayer(grade, refusedLayer.id, () => cleaned.layer))}>Tirar {cleaned.left.join(', ')}</button>}
            {refusedHalation && <button type="button" className="mini-button" onClick={() => put(putEffect(grade, 'halation', undefined))}>Desligar o halo</button>}
            {restore && <button type="button" className="mini-button" onClick={restore}>Voltar à última cor aceita</button>}</div>}
          {place === 'adjust' && <>
            {whole ? <p className="color-note">Entra por cima da cor de cada trecho, no vídeo todo. Não alcança legendas, títulos, gráficos nem B-roll.
              {!current?.settings.grade && usesOldColors(current?.settings) && ' O trecho na tela usa brilho e contraste antigos, que a prévia não mostra.'}</p> :
              <div className="color-recorded" ref={recorded}><ColorRecording recording={recording} conversions={conversions} others={convertible.length} skipped={waiting.filter(item => item.reason).map(item => `${numbered(item.id)}: ${item.reason}`)}
                all={convertAll} onAll={setConvertAll} onRetry={onReadRecording} onLibrary={() => go('library')}
                onConvert={(conversion, all) => {
                  const entered = { ...conversion, id: layerId(typeName(conversion.type), grade.layers.map(item => item.id)) }
                  put(convertGrade(grade, [entered], known))
                  setChosen(entered.id)
                  setConvertAll(all)
                }} /></div>}
            {leftOld && <OldNumbers settings={current!.settings} />}
            {!whole && <ColorAuto auto={auto} known={known} segmentId={segmentId} segments={measured} sourceOf={markSource} over={wholeText} onAccept={accept} onConvert={convertAndMeasure} onCamera={toCamera}
              windows={windows} length={lengthOf(segment)} work={work} uncut={uncut} onCut={() => void cut()} />}
            {receivers.length > 0 && !auto.task && <p className="color-note" role="status">Quando você gravar, a cor também muda em {receivers.map(numbered).join(', ')}. «Desfazer» volta atrás.</p>}
            {/* The layers wait while a proposal is being judged: it was measured on them. */}
            {!auto.task && <>
            <Layers grade={grade} known={offered} chosen={layer?.id} refused={refusedLayer?.id} onChoose={id => { setChosen(id); rest(); setSeesMask(false) }} onChange={(next, id) => { put(next); if (id) setChosen(id) }} onLibrary={() => go('library')} />
            {said.length > 0 && <ul className="color-notices" role="status" aria-label="Avisos sobre a cor">{said.map((notice, index) => {
              const about = grade.layers.find(item => item.id === notice.layerId)
              return <li key={index}>{about && `${layerTitle(about)}: `}{notice.message}</li>
            })}</ul>}
            <ColorEffects grade={grade} known={known} whole={whole} sequence={whole ? null : wholeSaved} growth={growth} onChange={put} />
            {layer && !type && <p>Esta versão da tela não conhece o tipo «{layer.type}». A camada fica como está.</p>}
            {layer && type && editing && <div className="color-layer" key={layer.id}>
              <LayerHeader type={type} known={known} editing={editing} />
              {masks && <ColorMask layer={layer} known={masks} clock={clock} change={change} offset={offset} length={lengthOf(segment)} onGo={setLocal} chosen={part} onChoose={setPartId}
                drawing={drawing} onDrawing={on => { setDrawing(on); if (on) { setDropping(false); setSeesMask(false) } }}
                dropping={dropping === 'range'} onDropping={on => { setDropping(on && 'range'); setDropNote(''); if (on) { setDrawing(false); setSeesMask(false) } }} dropNote={dropping === 'white' ? '' : dropNote}
                seen={seesMask} onSee={on => { setSeesMask(on); if (on) rest() }} uncut={uncut} onCut={() => void cut()} onFollow={withWindow => void follow(withWindow)} work={work} />}
              {layer.type === ADJUST ? <>
                <div className="color-tabs" role="group" aria-label="Controles da correção">
                  {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>{label}</button>)}
                </div>
                {tab === 'light' && <>
                  <div className="color-white">
                    <button type="button" className="mini-button" aria-pressed={dropping === 'white'} onClick={() => { const on = dropping !== 'white'; rest(); if (on) setDropping('white') }}>Conta-gotas do branco</button>
                    <p role="status">{(dropping !== 'range' && dropNote) || 'Aponte algo que devia ser cinza ou branco.'}</p>
                  </div>
                  <Controls names={adjustGroups.white} specs={type.values} editing={editing} />
                  <Controls names={adjustGroups.light} specs={type.values} editing={editing} />
                </>}
                {tab === 'wheels' && <ColorWheels {...editing} specs={type.values} />}
                {tab === 'curves' && <ColorCurves layer={layer} specs={type.curves} most={known.maxCurvePoints} old={oldCurves(layer, grade, known)} change={change} />}
                {tab === 'intensity' && <Controls names={[...adjustGroups.intensity, ...ungrouped(type)]} specs={type.values} editing={editing} />}
              </> : <StyleControls type={type} known={known} editing={editing} refusal={refused} refused={refusedPoint} onRestore={restore} />}
              <ColorKeys {...editing} offset={span.offset} length={span.length} where={whole ? 'na sequência' : 'no trecho'} specs={specs} capabilities={capabilities} onGo={whole ? setAt : setLocal} />
              {!canMove && <p className="color-note">Só um trecho de até {Math.round(capabilities.gradeMotion!.maxFrames / 30)} segundos pode ter a cor animada. Divida o trecho para animar.</p>}
            </div>}
            </>}
          </>}
          {/* It stays while hidden: a form half filled is not lost by looking at a control. */}
          {visited && <div className="color-shelves" hidden={place !== 'library'}>
            <ColorLibrary library={library} grade={grade} known={known} offset={span.offset} whole={whole} maxStyleName={gradeUse?.style.maxName ?? 80} maxFileBytes={gradeUse?.lut.maxBytes ?? 2 ** 26}
              onApply={next => { put(next); setChosen(next.layers.at(-1)?.id ?? '') }}
              onUse={entry => { const entered = { ...entry, id: layerId(typeName(entry.type), grade.layers.map(item => item.id)) }; put(addLayer(grade, entered, known)); setChosen(entered.id) }} />
          </div>}
          {place === 'out' && <div className="color-shelves">
            {siblings.length > 0 && <section className="color-shelf color-copy" aria-label="Copiar esta cor para outros trechos">
              <h3>Copiar esta cor para outros trechos</h3>
              <p className="color-note">A cor inteira dos trechos marcados é trocada por esta quando você gravar.</p>
              <CopiedMasks grade={kept} />
              {siblings.map(other => {
                const reason = copyRefusal(sequence, other.id, pending, kept, offset)
                return <label key={other.id} className="assembly-check"><input type="checkbox" checked={copies.includes(other.id) && !reason} disabled={Boolean(reason)}
                  onChange={event => setCopies(event.target.checked ? [...copies, other.id] : copies.filter(id => id !== other.id))} />
                  <span>{numbered(other.id)}{reason && <small> ({copies.includes(other.id) ? 'não recebe mais' : 'não recebe'}: {reason})</small>}{!reason && received[other.id] && <small> (já recebe uma proposta: a cópia fica no lugar dela)</small>}</span></label>
              })}
            </section>}
            <ColorExport path={path} grade={kept} clock={clock} frame={whole ? at : frame} sizes={gradeUse?.cubeSizes ?? DEFAULT_CUBES} name={fileName(whole ? 'cor da sequência' : `cor ${segment.label}`)} disabled={blocked} />
          </div>}
        </>}
      </div>
    </div>
  </dialog>
}

/** The size of the picture goes to who has to say where a face is in it. */
function Sized({ size, onSize, children }: { size: { width: number; height: number }; onSize: (size: { width: number; height: number }) => void; children: ReactNode }) {
  const { width, height } = size
  useEffect(() => { onSize({ width, height }) }, [width, height, onSize])
  return children
}

/** A mask is a place of the picture, and in another segment something else may be there. */
function CopiedMasks({ grade }: { grade: Grade | null }) {
  const layers = placedLayers(grade)
  if (!layers.length) return null
  const windows = layers.some(({ mask }) => mask!.parts.some(({ type }) => type !== 'range' && type !== 'person'))
  return <div className="color-card is-warning"><p>{windows ? <><strong>A janela vai junto, no mesmo lugar da imagem.</strong> No outro trecho ela pode não cair no rosto ou no objeto certo. Depois de gravar, abra a cor de cada um e confira.</>
    : <><strong>A máscara vai junto.</strong> Confira cada trecho depois de gravar.</>}{layers.some(({ mask }) => usesPerson(mask)) && ' A pessoa é recortada de novo em cada trecho, na hora de exportar ou quando você pedir.'}</p></div>
}

const fileName = (text: string) => layerId(text, []).slice(0, 60)

/**
 * What the server has to say about the conversions, asked for again when the layers are others and not at every move of a control. It is only advice:
 * without an answer nothing is said. `under`: the colour of the segment that comes before the one of the sequence.
 */
function useNotices(path: string, grade: Grade, under: Grade | null, known: ColorCapabilities): { notices: ColorNotice[]; growth?: string } {
  const [found, setFound] = useState<{ of: string; notices: ColorNotice[]; growth?: string }>({ of: '', notices: [] })
  // Only what the notices read, or a drag would ask at every move. The keys stay out, and the strength only says whether the layer is on.
  const shape = JSON.stringify({ grain: grade.grain, layers: [under, grade].map(part => part?.layers.map(({ id, type, options, strength, enabled, values }) =>
    ({ id, type, options, enabled, ...(strength === 0 && { strength }), ...(known.types[type]?.first && { values }) })) ?? null) })
  useEffect(() => {
    const { grain, layers: [before, own] } = JSON.parse(shape) as { grain?: ColorEffect; layers: [ColorLayer[] | null, ColorLayer[]] }
    // An untouched correction says nothing to the server, which would call it off.
    const empty = emptyGrade(known)
    const first = { ...empty, layers: before ?? [] }
    const entered = freshIds(own, first)
    const layers = [...first.layers, ...entered]
    if (layers.length > known.maxLayers) return
    const controller = new AbortController()
    const wait = setTimeout(() => {
      readNotices(path, { ...empty, layers, ...(grain && { grain }) }, controller.signal).then(({ conversions, video }) => setFound({ of: shape, growth: video?.map(({ message }) => message).join(' '), notices: conversions.flatMap(notice => {
        if (notice.layerId === null) return [notice]
        const index = entered.findIndex(layer => layer.id === notice.layerId)
        // What is about the colour of the segment is said in its own panel.
        return index < 0 ? [] : [{ ...notice, layerId: own[index].id }]
      }) }), () => {})
    }, 250)
    return () => { clearTimeout(wait); controller.abort() }
  }, [path, shape, known])
  return found.of === shape ? found : { notices: [] }
}

/** The item of the timeline that shows a segment, whatever its track. */
function itemOf(document: SequenceDocument, segmentId: string) {
  for (const track of document.tracks) if (track.kind === 'video') {
    const item = track.items.find(candidate => candidate.segmentId === segmentId && !candidate.assetId)
    if (item) return { trackId: track.id, itemId: item.id }
  }
  return null
}

const oldNames: Record<string, string> = { brightness: 'brilho', contrast: 'contraste', saturation: 'saturação' }
const oldText = (settings: VideoFinish) => oldColors.filter(name => settings.keys?.[name]).map(name => {
  const points = settings.keys![name]
  return `${oldNames[name]} ${points.length > 1 ? `de ${written(points[0].value)} a ${written(points[points.length - 1].value)}` : written(points[0].value)}`
}).join(', ')

function OldColors({ settings, onLeave, onClose }: { settings: VideoFinish; onLeave: () => void; onClose: () => void }) {
  return <section className="color-old">
    <h3>Este trecho usa os controles antigos</h3>
    <p>Ele tem {oldText(settings)}, feitos no ajuste antigo de imagem. Eles não andam junto com este painel: é um ou outro.</p>
    <p>O ajuste novo trabalha com a luz de outro jeito, e não existe um número que dê exatamente a mesma imagem. Por isso ele começa neutro, e os números antigos ficam à vista para você se guiar.</p>
    <p>A imagem ao lado aparece sem eles. Nada muda no trecho até você gravar.</p>
    <div className="color-row"><button type="button" className="primary" onClick={onLeave}>Passar para o ajuste novo</button>
      <button type="button" className="secondary" onClick={onClose}>Continuar com os antigos</button></div>
  </section>
}
const OldNumbers = ({ settings }: { settings: VideoFinish }) =>
  <p className="color-note">Antes: {oldText(settings)}. Saem quando você gravar a cor nova.</p>
