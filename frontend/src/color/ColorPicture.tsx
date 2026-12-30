import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import ColorMarker from './ColorMarker'
import ColorPreview from './ColorPreview'
import ColorWindow from './ColorWindow'
import { both } from './sequenceColorApi'
import type { ColourCards } from './colorCards'
import type { ColourOnStage } from './colorOnStage'
import { changePart, isWindow } from './sequenceColorMask'
import type { ColorDesk } from './useColorDesk'

/**
 * What the area Cor puts over the edited video (docs/index.html#cor-tela): the whole picture of the recording, to point at a colour, to hold a window, to
 * compare and to measure. The edited video shows through whenever none of that is being done, and the live picture goes on underneath, making the tables of both.
 */
export default function ColorPicture({ desk, cards, stage }: { desk: ColorDesk; cards: ColourCards | null; stage: ColourOnStage }) {
  const { auto, whole, seen, segment, proposed, text, under, wholeSaved, over: { masked, holding, masks }, clock, shown, playing, hand } = desk
  const over = wholeSaved && JSON.stringify(wholeSaved)
  // Only in the comparing: the edited video, the measures and what is saved always have both.
  const [alone, setAlone] = useState(false)
  /** How many times in a row the picture did not come. It may fail before there are cards to tell. */
  const [missed, setMissed] = useState(0)
  useEffect(() => { if (missed) cards?.lose() }, [cards, missed])
  const seenOver = alone && desk.measuring ? null : over
  const underText = under && JSON.stringify(under)
  const windowed = Boolean(holding && isWindow(holding, masks!))
  const open = shown && !playing && (desk.measuring || Boolean(desk.over.dropping) || windowed || desk.over.seesMask || Boolean(auto.task && (proposed || auto.marking)))
  const own = seen.id === segment.id
  const frame = desk.frameOf(seen.id)
  return <>
    <ColorPreview path={desk.path} revisionId={desk.pictures} currentRevisionId={desk.revisionId} segment={seen} item={desk.itemOf(seen.id)} frame={frame} pictured={desk.picturedAt(seen.id, frame)} offset={desk.offsetOf(seen.id)} known={desk.known}
      active={shown && !desk.blind} open={open && !auto.marking} stage={stage} held={Boolean(hand.held) && !proposed} bare={desk.bare} measuring={desk.measuring}
      onFrame={value => desk.setWalking({ id: seen.id, frame: value })}
      onStill={value => { if (own) desk.goTo(whole ? segment.startFrame + value : value); else { desk.setWalking(null); desk.setLooks(now => ({ ...now, [seen.id]: value })) } }}
      editing={whole ? 'sequence' : 'segment'} grade={whole ? underText : proposed ? proposed.next : text} against={proposed?.judged ? proposed.now : undefined} whole={whole ? text : seenOver}
      tools={desk.measuring && !whole && over && <button type="button" className="mini-button" aria-pressed={!alone} onClick={() => setAlone(!alone)} title="A cor do vídeo inteiro entra por cima da cor deste trecho">Com a cor do vídeo inteiro</button>}
      video={whole ? both(underText, text) : both(proposed ? proposed.next : text, over)}
      onPicture={(image, moment) => { setMissed(0); cards?.setPicture(image, moment) }} onNoPicture={() => setMissed(times => times + 1)} again={desk.asked}
      dropping={desk.over.dropping} onDrop={pixels => void desk.over.drop(pixels)} onCancelDrop={desk.over.rest}
      masked={desk.over.seesMask && masked ? masked.id : null} onUncut={desk.over.setUncut} renewed={desk.over.renewed}
      overlay={windowed ? size => <Sized size={size} onSize={desk.over.setPictureSize}><ColorWindow key={holding!.id} size={size} part={holding!} kind={masks!.types[holding!.type]} clock={clock} drawing={desk.over.drawing} onDrawn={() => desk.over.setDrawing(false)}
        change={next => desk.put(desk.placed(changePart(masked!, holding!.id, () => next)))} /></Sized> : undefined}
      onAnswer={(answered, refusal) => { if (!proposed) hand.hand.answer(answered, refusal) }} />
    {auto.marking && <ColorMarker key={auto.marking.title + auto.marking.panes.map(({ segmentId }) => segmentId).join()} marking={auto.marking} sourceOf={desk.markSource} onCancel={() => auto.setMarking(null)} />}
  </>
}

/** The size of the picture goes to who has to say where a face is in it. */
function Sized({ size, onSize, children }: { size: { width: number; height: number }; onSize: (size: { width: number; height: number }) => void; children: ReactNode }) {
  const { width, height } = size
  useEffect(() => { onSize({ width, height }) }, [width, height, onSize])
  return children
}
