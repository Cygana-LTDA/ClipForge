import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { MarkSource } from './ColorMarker'
import type { LayerEditing } from './ColorControl'
import type { Recording } from './ColorRecording'
import { isTyped } from '../shared/isTyped'
import { keepWork, projectPath, staysOnPage } from '../shared/navigation'
import { currentFinish } from '../sequence/base/sequenceFinishForm'
import type { FinishCapabilities, Operation, SequenceDocument } from '../sequence/base/sequenceAssembly'
import { pickRange, pickWhite, reasonOf } from './sequenceColorApi'
import { measureRefusal } from './sequenceColorAuto'
import type { Found } from './sequenceColorAuto'
import { addPart, changePart, followed, followProblem, heldAt, isWindow, newPart, partTitle, personBlocks, regionOf, setNumbers, withoutGaps } from './sequenceColorMask'
import type { FollowReport } from './sequenceColorMask'
import { correctionOf, styleOn, withCorrection } from './sequenceColorStyles'
import { wordsOf } from './sequenceColorHand'
import { refusalOf } from './sequenceColorWords'
import { ADJUST, changeLayer, convertGrade, convertRefusal, copyRefusal, copyTargets, currentMath, emptyGrade, gradeToSave, hasConversions, isConversion, isOn, layerId, layerTitle, lengthOf, newLayer, pictureAt, sequenceGrade,
  setValue, shiftGrade, typeName, usesOldColors, written } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'
import type { ColourOnStage } from './colorOnStage'
import { FACE, useColorAuto } from './useColorAuto'
import { useColorHand } from './useColorHand'
import { useColorLibrary } from './useColorLibrary'
import { useColorNotices } from './useColorNotices'
import { useSegmentWork } from './useSegmentWork'

/** The edited video, by the frames of the version. Null while the stage shows the recording as it came. */
export type ColorClock = { frame: () => number | null; playing: () => boolean; show: (frame: number) => boolean; subscribe: (onChange: () => void) => () => void }
export type ColorDeskProps = {
  path: string
  /** The last version that the server has: every picture is asked for with it. */
  revisionId: string; saved: SequenceDocument
  /** The same with what is still on its way, which is what the screen shows. `batch`: operations that are not in it. */
  document: SequenceDocument; batch: Operation[]; most: number
  /** False while something on its way may change the finishing of a picture in a way that the screen does not know yet. */
  ready: boolean
  /** Why the colour cannot be changed now, or an empty text. */
  blocked: string
  /** The segment that is chosen on the timeline, and whether the colour is asked for the whole video. */
  selected: string | null; wantsWhole: boolean; onWhole: (whole: boolean) => void
  clock: ColorClock
  /** Where the line of the timeline is, also when the stage shows the recording. */
  playhead: () => number | null
  /** Puts the edited video on the stage. */
  onLook: () => void
  /** The area is on the screen. */
  shown: boolean
  stage: ColourOnStage
  /** Saves them as one step to undo. The answer is why it was not done, or an empty text. */
  onSave: (steps: Operation[], document: SequenceDocument | null) => string
  onHold: (settle: (() => void) | null) => void
}

const has = (document: SequenceDocument, id: string) => document.segments.some(item => item.id === id)
/** A segment as the server knows it. The second half of a cut that is still being saved has no picture there: until then it is the piece before it, which was cut. */
const reached = (saved: SequenceDocument, shown: SequenceDocument, id: string) => {
  const before = shown.segments.slice(0, shown.segments.findIndex(item => item.id === id) + 1)
  return (before.findLast(item => has(saved, item.id)) ?? shown.segments.find(item => has(saved, item.id)) ?? saved.segments[0]).id
}
/** A segment whose video is on no track has no picture to colour. */
export const isBlind = (document: SequenceDocument, id: string) => { const entry = document.assembly?.segments.find(item => item.input.id === id); return Boolean(entry && !entry.video) }
/** What the picture of the recording depends on in a version. While it is the same, the pictures already read serve. */
const shapeOf = ({ segments, tracks }: SequenceDocument) => JSON.stringify([segments.map(({ id, startFrame, endFrame }) => [id, startFrame, endFrame]), tracks.filter(({ kind }) => kind === 'video')])

/**
 * The state of the area Cor (docs/index.html#cor-tela): whose colour is in the area, the colour in the hand, what is being done over the picture and what the
 * program proposes. The regions of the screen only draw it.
 */
export function useColorDesk({ path, revisionId, saved, document: sequence, capabilities, recording, batch, most, ready, blocked, selected, wantsWhole: asksWhole, onWhole, clock: video, playhead, shown, onLook, onSave, onHold, onReadAgain }: ColorDeskProps & {
  capabilities: FinishCapabilities & { grade: ColorCapabilities }; recording: Recording; onReadAgain: () => void
}) {
  const { grade: known } = capabilities
  // ---- Whose colour ----
  const kept = useRef(0)
  // The area does not walk with the video that plays: the picture and the numbers wait for it to stop.
  const at = useSyncExternalStore(video.subscribe, () => { if (shown && !video.playing()) kept.current = playhead() ?? kept.current; return kept.current })
  const playing = useSyncExternalStore(video.subscribe, video.playing)
  const under = pictureAt(sequence, Math.min(at, Math.max(0, sequence.durationFrames - 1)))
  const wantedPiece = reached(saved, sequence, selected && has(sequence, selected) ? selected : under?.segmentId ?? sequence.segments[0].id)
  const [whole, setWhole] = useState(asksWhole)
  const [piece, setPiece] = useState(wantedPiece)
  const segmentId = whole ? null : piece
  const shownId = whole ? under && has(saved, under.segmentId) ? under.segmentId : piece : piece
  // A segment that is gone from the version still has its picture until the area goes to another one, below.
  const segment = saved.segments.find(item => item.id === shownId) ?? saved.segments[0]
  const drawnAt = sequence.segments.find(item => item.id === segment.id) ?? segment
  const [walking, setWalking] = useState<{ id: string; frame: number } | null>(null)
  const inside = (id: string, frame: number) => Math.max(0, Math.min(lengthOf(saved.segments.find(item => item.id === id)!) - 1, frame))
  const frame = walking?.id === segment.id ? walking.frame : inside(segment.id, whole && under?.segmentId === segment.id ? under.frame : at - drawnAt.startFrame)
  const outside = !whole && (at < drawnAt.startFrame || at >= drawnAt.endFrame)
  const [place, setPlace] = useState(() => ({ revisionId, shape: shapeOf(saved) }))
  const shape = useMemo(() => shapeOf(saved), [saved])
  if (place.shape !== shape) setPlace({ revisionId, shape })
  const go = useCallback((to: number) => { if (!video.show(to)) onLook() }, [video, onLook])
  const goTo = (local: number) => { setWalking(null); go(whole ? local : drawnAt.startFrame + local) }

  // ---- The colour ----
  const current = useMemo(() => currentFinish('finish-video', sequence, segment.id, batch), [sequence, segment.id, batch])
  const wholeSaved = useMemo(() => sequenceGrade(sequence, batch), [sequence, batch])
  const offset = current?.offset ?? 0
  const opened = (whole ? wholeSaved : current?.settings.grade) ?? null
  const start = useMemo(() => opened ?? emptyGrade(known), [opened, known])
  const [leftOld, setLeftOld] = useState('')
  const old = usesOldColors(current?.settings) && !current?.settings.grade
  const hasOld = !whole && old && leftOld !== segment.id
  const hand = useColorHand({ scope: segmentId, saved: opened, start, document: sequence, batch, most, ready: ready && !blocked, shown, onSave, onHold })
  const grade = hand.held ?? start
  const changed = useMemo(() => gradeToSave(grade), [grade])
  const text = useMemo(() => wordsOf(grade), [grade])
  const clock = whole ? drawnAt.startFrame + frame : offset + frame
  const span = whole ? { offset: 0, length: sequence.durationFrames } : { offset, length: lengthOf(segment) }
  const canMove = whole || !capabilities.gradeMotion || span.length <= capabilities.gradeMotion.maxFrames
  // A conversion is of each segment: the recording is one, and the colour of the whole video comes after everything.
  const offered = useMemo(() => (whole ? { ...known, types: Object.fromEntries(Object.entries(known.types).filter(([, type]) => !type.first)) } : known), [whole, known])
  const library = useColorLibrary(shown)
  const style = useMemo(() => styleOn(grade, library.styles ?? [], known), [grade, library.styles, known])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  /** A change made by a control. Out of the segment, the video goes to it: nobody would see what is changing. */
  function put(next: Grade) {
    setError('')
    if (video.frame() === null) onLook()
    else if (outside && !video.playing()) go(drawnAt.startFrame + frame)
    hand.put(next)
  }
  /** Colours that enter at once, in one step to undo. */
  async function putMany(colours: { id: string | null; grade: Grade }[]) {
    setBusy(true)
    setError('')
    const problem = await hand.hand.many(colours.map(({ id, grade: colour }) => ({ id, grade: gradeToSave(colour) })))
    setBusy(false)
    setError(problem)
    return !problem
  }

  // ---- The adjustment that the controls move ----
  const [chosen, setChosen] = useState('')
  const layer = grade.layers.find(item => item.id === chosen)
  const base = correctionOf(grade, style)
  const target = useMemo(() => layer?.type === ADJUST && isOn(layer) ? layer : base ?? newLayer(ADJUST, grade), [layer, base, grade])
  /** The layer in its place, or one more when it is not there yet. */
  const placed = (next: ColorLayer) => (grade.layers.some(item => item.id === next.id) ? changeLayer(grade, next.id, now => currentMath(now, next, grade, known))
    : withCorrection(grade, currentMath({ id: next.id, type: next.type }, next, grade, known), known))
  const editingOf = (item: ColorLayer): LayerEditing => ({ layer: item, clock, change: next => put(placed(next)), canMove: canMove && !known.types[item.type]?.first })

  // ---- The other segments ----
  const siblings = whole ? [] : sequence.segments.filter(item => item.id !== segmentId)
  const numbered = (id: string) => { const index = sequence.segments.findIndex(item => item.id === id); return `${index + 1} · ${sequence.segments[index]?.label}` }
  const gradeOf = (id: string) => (id === segmentId ? grade : currentFinish('finish-video', sequence, id, batch)?.settings.grade ?? emptyGrade(known))
  const conversions = grade.layers.filter(item => isConversion(item, known))
  const others = siblings.filter(({ id }) => !(conversions.length && hasConversions(gradeOf(id), conversions, known))).map(({ id }) => ({ id, reason: convertRefusal(sequence, id, batch, conversions, known) }))
  const convertible = others.filter(item => !item.reason)
  const entered = (conversion: Omit<ColorLayer, 'id'>, into: Grade): ColorLayer => ({ ...conversion, id: layerId(typeName(conversion.type), into.layers.map(item => item.id)) })
  const convert = (conversion: ColorLayer, all: boolean) => putMany([{ id: segmentId, grade: convertGrade(grade, [entered(conversion, grade)], known) },
    ...(all ? convertible.map(({ id }) => ({ id, grade: convertGrade(gradeOf(id), [entered(conversion, gradeOf(id))], known) })) : [])])
  const convertOthers = () => putMany(convertible.map(({ id }) => ({ id, grade: convertGrade(gradeOf(id), conversions, known) })))
  const copies = siblings.map(({ id }) => ({ id, title: numbered(id), refusal: copyRefusal(sequence, id, batch, changed, offset) }))
  function copy(ids: readonly string[]) {
    const plain = changed && withoutGaps(changed)
    return putMany(copyTargets(sequence, ids, batch, changed, offset).map(id => ({ id, grade: plain ? shiftGrade(plain, (currentFinish('finish-video', sequence, id, batch)?.offset ?? 0) - offset) : emptyGrade(known) })))
  }

  // ---- The automatic colour ----
  const measured = whole ? [] : saved.segments.filter(({ id }) => has(sequence, id)).map(({ id }) => ({ id, title: numbered(id),
    refusal: measureRefusal(sequence, id, id !== segmentId && usesOldColors(currentFinish('finish-video', sequence, id, batch)?.settings)) }))
  /** What a reading looks at: the segment, from one of its frames on. */
  const spanFrom = (from = 0) => { const item = itemOf(saved, segment.id); return item && { ...item, startFrame: segment.startFrame + from, endFrame: segment.endFrame } }
  const work = useSegmentWork(path, revisionId, personBlocks(saved, segment.id))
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
  const { looking } = auto
  const [looks, setLooks] = useState<Record<string, number>>({})
  const frameOf = (id: string) => (id === segment.id ? frame : walking?.id === id ? walking.frame : looks[id] ?? Math.floor(lengthOf(saved.segments.find(item => item.id === id)!) / 2))
  const offsetOf = (id: string) => (id === segment.id ? offset : currentFinish('finish-video', sequence, id, batch)?.offset ?? 0)
  /** The segment on the picture, which may be the one of a proposal. */
  const seen = saved.segments.find(item => item.id === (looking?.answer.segmentId ?? segment.id)) ?? segment
  const markSource = (id: string): MarkSource => {
    const { startFrame, endFrame } = saved.segments.find(item => item.id === id)!
    const colour = wordsOf(gradeOf(id))
    const address = `${path}/revisions/${place.revisionId}/segments/${id}/color/frame?frame=`
    return { startFrame, length: endFrame - startFrame, at: frameOf(id),
      url: moment => (colour ? { url: `${address}${moment}&clock=${offsetOf(id) + moment - startFrame}`, colors: `{"segment":${colour},"sequence":null}` } : { url: `${address}${moment}` }) }
  }
  async function accept(found: Found[]) {
    if (!await putMany(found.map(({ answer, grade: colour }) => ({ id: answer.segmentId, grade: colour! })))) return
    const mine = found.find(({ answer }) => answer.segmentId === segmentId)
    // What changes only a part of the picture stays in the hand: the person may want to see and move the window.
    setChosen(mine?.answer.layers.find(item => item.layer.mask)?.layer.id ?? '')
    auto.close()
  }
  /** One step to undo, for the segments that still have no conversion. */
  async function convertAndMeasure(conversion: ColorLayer, ids: string[]) {
    const made = Object.fromEntries(ids.filter(id => !gradeOf(id).layers.some(item => isOn(item) && isConversion(item, known))).map(id => [id, convertGrade(gradeOf(id), [entered(conversion, gradeOf(id))], known)]))
    if (await putMany(Object.entries(made).map(([id, colour]) => ({ id, grade: colour })))) void auto.measure(id => ({ segmentId: id, grade: made[id] ?? gradeOf(id) }))
  }

  // ---- What is done over the picture ----
  const [dropping, setDropping] = useState<false | 'white' | 'range'>(false)
  const [dropNote, setDropNote] = useState('')
  const [partId, setPartId] = useState('')
  const [drawing, setDrawing] = useState(false)
  const [seesMask, setSeesMask] = useState(false)
  const [uncut, setUncut] = useState(false)
  const [renewed, setRenewed] = useState(0)
  const [pictureSize, setPictureSize] = useState({ width: 16, height: 9 })
  const [measuring, setMeasuring] = useState(false)
  const [bare, setBare] = useState(false)
  const masks = whole ? undefined : known.masks
  const masked = masks && layer?.mask && !isConversion(layer, known) ? layer : undefined
  const part = masked?.mask && (masked.mask.parts.find(item => item.id === partId) ?? masked.mask.parts[0])
  const holding = !auto.task ? part : undefined
  /** Leaves what was being done over the picture. */
  const rest = useCallback(() => { setDropping(false); setDrawing(false); setDropNote('') }, [])
  const choose = (id: string) => { setChosen(id); setPartId(''); rest(); setSeesMask(false) }
  const reading = useRef<AbortController | null>(null)
  // Whoever puts the dropper down, by any way, no longer wants the colour that is being read.
  useEffect(() => () => reading.current?.abort(), [dropping, segmentId])

  async function drop(pixels: number[][]) {
    const controller = new AbortController()
    reading.current?.abort()
    reading.current = controller
    setDropNote('Lendo o ponto…')
    try {
      if (dropping === 'range') {
        if (!masked || !part || !masks) return
        const values = await pickRange(path, { grade, layer: masked.id, frame: clock, pixels })
        if (controller.signal.aborted) return
        hand.update(now => changeLayer(now, masked.id, item => changePart(item, part.id, range => setNumbers(range, values, masks.types.range, clock))))
        setDropNote('Pronto: o ajuste vale só nesta cor. Confira em «Ver a parte escolhida».')
      } else {
        const asked = placed(target)
        const { temperature, tint } = await pickWhite(path, { grade: asked, layer: target.id, frame: clock, pixels })
        if (controller.signal.aborted) return
        const { values } = known.types[ADJUST]
        const white = (item: ColorLayer) => setValue(setValue(item, 'temperature', temperature, values.temperature, clock), 'tint', tint, values.tint, clock)
        // Over the colour of now: a control may have moved while the server was answering.
        hand.update(now => (now.layers.some(({ id }) => id === target.id) ? changeLayer(now, target.id, white) : withCorrection(now, white(target), known)))
        setDropNote(`Quente ou frio: ${written(temperature)}. Verde ou rosa: ${written(tint)}.`)
      }
      setDropping(false)
    } catch (reason) { if (!controller.signal.aborted) setDropNote(reasonOf(reason, grade)) }
  }
  async function cut() {
    const wanted = spanFrom()
    if (wanted && await work.run('person-mask', wanted)) setRenewed(now => now + 1)
  }
  /** Follows the face under the window of now, from this frame on, or looks for the only one there is. The answer is a window with ordinary keys. `into`: the adjustment that is only for it. */
  async function follow(into: ColorLayer, withWindow: boolean) {
    if (!masks) return
    const held = withWindow && part ? regionOf(heldAt(part, masks.types[part.type], clock, pictureSize), pictureSize) : null
    const wanted = spanFrom(held ? frame : 0)
    if (!wanted) return
    rest()
    const found = await work.run<FollowReport>('mask-follow', { ...wanted, ...(held && { reframeRegion: held }) })
    if (!found) return
    const { part: face } = found
    if (!face) { work.fail('mask-follow', followProblem(found)); return }
    // Over the colour of now, which may have changed meanwhile, and only where the window still is.
    const now = hand.hand.now.layers.find(item => item.id === into.id)
    if (!withWindow && (now?.mask?.parts.length ?? 0) >= masks.maxParts) { work.fail('mask-follow', `O rosto foi seguido, mas este ajuste já tem ${masks.maxParts} partes da imagem. Tire uma e siga o rosto de novo.`); return }
    const enteredPart = part && withWindow ? part.id : newPart('ellipse', now?.mask).id
    hand.update(colour => (withWindow ? changeLayer(colour, into.id, item => changePart(item, enteredPart, window => followed(window, face)))
      : now ? changeLayer(colour, into.id, item => addPart(item, { ...face, id: enteredPart })) : withCorrection(colour, addPart(into, { ...face, id: enteredPart }), known)))
    setChosen(into.id)
    setPartId(enteredPart)
  }

  // ---- Going to another segment ----
  /** What going away would throw away, or an empty text. The cut-out of a person goes on without the area. */
  const unfinished = auto.run ? 'a medida que está correndo' : auto.ready.length ? 'a proposta que você ainda não aceitou' : work.work?.mode === 'mask-follow' ? 'a janela que está seguindo o rosto' : auto.task ? 'o que você marcou' : ''
  const nextWhole = unfinished ? whole : asksWhole
  const gone = !has(sequence, piece)
  const nextPiece = !unfinished || gone ? wantedPiece : piece
  if (nextWhole !== whole || (nextPiece !== piece && !whole)) {
    // The colour in the hand goes with the segment where it was made (ColourHand.sync).
    setWhole(nextWhole)
    setPiece(nextPiece)
    setChosen('')
    setPartId('')
    setDropping(false); setDrawing(false); setDropNote(''); setSeesMask(false); setWalking(null); setError('')
  }
  // The proposals of a segment that does not exist any more.
  const { close: closeAuto, task } = auto
  useEffect(() => { if (gone && task) closeAuto() }, [gone, task, closeAuto])
  const waitsFor = unfinished && !gone ? asksWhole !== whole ? asksWhole ? 'o vídeo inteiro' : 'um trecho só' : !whole && wantedPiece !== piece ? `o trecho ${numbered(wantedPiece)}` : '' : ''
  const leave = () => { work.cancel(); auto.close() }
  const project = /\/projects\/([^/]+)/.exec(path)?.[1] ?? ''
  useEffect(() => {
    if (!unfinished) return
    return keepWork({ keeps: to => staysOnPage(to, projectPath(project)), ask: next => { if (window.confirm(`Sair agora descarta ${unfinished}. Sair assim mesmo?`)) next() } })
    // `saved`: whoever saves also keeps the work, and lets go of it when the version arrives.
  }, [unfinished, project, saved])

  // ---- The keyboard ----
  // On the window: when the element with the keyboard goes away, the page has it and the area would hear nothing.
  const pressed = useRef<(event: KeyboardEvent) => void>(() => {})
  useEffect(() => {
    pressed.current = event => {
      if (event.defaultPrevented || !shown) return
      if (event.key !== 'Escape' || event.repeat) return
      if (auto.marking) auto.setMarking(null); else if (auto.run) auto.cancel(); else if (dropping || drawing) rest(); else if (auto.task && !auto.ready.length) auto.close(); else if (seesMask) setSeesMask(false); else if (measuring) setMeasuring(false); else return
      event.preventDefault()
    }
  })
  useEffect(() => {
    const down = (event: KeyboardEvent) => pressed.current(event)
    window.addEventListener('keydown', down)
    return () => window.removeEventListener('keydown', down)
  }, [])
  // A refused colour was never saved, so undoing takes only it away, and no version. Before the keys of the whole screen, which leave alone what was answered.
  const refusedNow = Boolean(hand.held && hand.refusal) && shown
  const { hand: held } = hand
  useEffect(() => {
    if (!refusedNow) return
    const undo = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey || event.key.toLowerCase() !== 'z' || isTyped(event.target instanceof Element ? event.target : null)) return
      event.preventDefault()
      held.drop()
    }
    window.addEventListener('keydown', undo, true)
    return () => window.removeEventListener('keydown', undo, true)
  }, [refusedNow, held])

  const underGrade = whole ? current?.settings.grade ?? null : null
  const { notices, growth } = useColorNotices(path, grade, underGrade, known)
  const offersConversion = !whole && !conversions.length && recording.value?.hint?.type === 'hdr'
  const said = notices.filter(notice => !(offersConversion && notice.code === 'hdr-not-converted'))
  const refused = hand.refusal ? refusalOf(hand.refusal, grade) : null
  const proposed = looking && { now: wordsOf(gradeOf(seen.id)), next: looking.grade ? wordsOf(looking.grade) : wordsOf(gradeOf(seen.id)), judged: Boolean(looking.grade) }
  return {
    path, revisionId, pictures: place.revisionId, sequence, capabilities, known, offered, recording, readAgain: onReadAgain, most, blocked, shown, busy, error, setError, playing,
    whole, setWhole: onWhole, asksWhole, segmentId, segment, numbered, blind: !whole && isBlind(sequence, segment.id), outside, waitsFor, unfinished, leave,
    frame, clock, offset, span, canMove, at, go, goTo, setWalking, setLooks, frameOf, offsetOf, itemOf: (id: string) => itemOf(saved, id),
    hand, grade, changed, text, put, putMany, opened, under: underGrade, wholeSaved, old, hasOld, settings: current?.settings, leaveOld: () => setLeftOld(segment.id), leftOld: old && leftOld === segment.id,
    library, style, layer, base, target, choose, editingOf, placed,
    conversions, others, convertible, convert, convertOthers, entered, copies, copy,
    measured, auto, windows, work, seen, proposed, markSource, accept, convertAndMeasure,
    masks, masked, part, holding, setPartId, dropping, setDropping, dropNote, setDropNote, drawing, setDrawing, seesMask, setSeesMask, uncut, setUncut, renewed, setPictureSize, rest, drop, cut, follow,
    measuring, setMeasuring, bare, setBare, said, growth, refused,
  }
}
export type ColorDesk = ReturnType<typeof useColorDesk>

/** The item of the timeline that shows a segment, whatever its track. */
function itemOf(document: SequenceDocument, segmentId: string) {
  for (const track of document.tracks) if (track.kind === 'video') {
    const item = track.items.find(candidate => candidate.segmentId === segmentId && !candidate.assetId)
    if (item) return { trackId: track.id, itemId: item.id }
  }
  return null
}
