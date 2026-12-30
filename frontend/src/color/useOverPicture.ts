import { useCallback, useEffect, useRef, useState } from 'react'
import { pickRange, pickWhite, reasonOf } from './sequenceColorApi'
import { addPart, changePart, followed, followProblem, heldAt, newPart, regionOf, setNumbers } from './sequenceColorMask'
import type { FollowReport } from './sequenceColorMask'
import { withCorrection } from './sequenceColorStyles'
import { ADJUST, changeLayer, isConversion, setValue, written } from './sequenceColor'
import type { ColorCapabilities, ColorLayer, Grade } from './sequenceColor'
import type { ColorHand } from './useColorHand'
import type { SegmentWork, WorkSpan } from './useSegmentWork'

/**
 * What the hand does over the picture in the area Cor (docs/index.html#cor-mascaras): the part of the picture where an adjustment acts, the dropper, following
 * a face and cutting the person out. `layer`: the adjustment that is chosen; `target`: the one that the controls move. `busy`: the program is measuring, and
 * the picture is its.
 */
export function useOverPicture({ path, known, whole, segmentId, grade, layer, target, placed, hand, clock, frame, busy, work, spanFrom, onChoose }: {
  path: string; known: ColorCapabilities; whole: boolean; segmentId: string | null
  grade: Grade; layer: ColorLayer | undefined; target: ColorLayer; placed: (next: ColorLayer) => Grade; hand: ColorHand
  clock: number; frame: number; busy: boolean
  work: SegmentWork; spanFrom: (from?: number) => WorkSpan | null; onChoose: (id: string) => void
}) {
  const [dropping, setDropping] = useState<false | 'white' | 'range'>(false)
  const [dropNote, setDropNote] = useState('')
  const [partId, setPartId] = useState('')
  const [drawing, setDrawing] = useState(false)
  /** The window that has just followed a face: whoever asked has to look at it. */
  const [followedId, setFollowedId] = useState('')
  const [seesMask, setSeesMask] = useState(false)
  const [uncut, setUncut] = useState(false)
  const [renewed, setRenewed] = useState(0)
  const [pictureSize, setPictureSize] = useState({ width: 16, height: 9 })
  const masks = whole ? undefined : known.masks
  const masked = masks && layer?.mask && !isConversion(layer, known) ? layer : undefined
  const part = masked?.mask && (masked.mask.parts.find(item => item.id === partId) ?? masked.mask.parts[0])
  const holding = !busy ? part : undefined
  /** Leaves what was being done over the picture. */
  const rest = useCallback(() => { setDropping(false); setDrawing(false); setDropNote('') }, [])
  /** The same, and whatever was chosen of a mask: another adjustment, or another segment, is on the screen now. */
  const clear = () => { setPartId(''); setFollowedId(''); rest(); setSeesMask(false) }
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
    onChoose(into.id)
    setPartId(enteredPart)
    setFollowedId(enteredPart)
  }

  return { masks, masked, part, justFollowed: Boolean(part) && part!.id === followedId, holding, setPartId, dropping, setDropping, dropNote, setDropNote, drawing, setDrawing, seesMask, setSeesMask, uncut, setUncut, renewed, setPictureSize, rest, clear, drop, cut, follow }
}
export type OverPicture = ReturnType<typeof useOverPicture>
