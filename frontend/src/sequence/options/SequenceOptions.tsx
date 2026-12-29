import { useState } from 'react'
import type { FocusEvent, ReactNode } from 'react'
import type { Clip } from '../../shared/projectMedia'
import { AssetCredits } from '../base/SequenceAssetImport'
import { brollTrackId } from '../base/sequenceAssembly'
import type { FinishCapabilities, Operation, SequenceDocument, ZoomCapabilities } from '../base/sequenceAssembly'
import { secondsOf, spanText } from '../base/sequenceTime'
import { describeMusic, musicSeconds, musicTrackId } from '../../audio/sequence/sequenceMusic'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import { framesOfItem, itemName, segmentOf } from '../timeline/timelineItems'
import type { ChosenItem } from '../timeline/timelineItems'
import ToolButton from '../tools/ToolButton'
import { toolOf } from '../tools/tools'
import type { ToolId } from '../tools/tools'
import OperationForm from './OperationForm'
import SequenceDetails from './SequenceDetails'
import './options.css'

/** What is used most with each kind of item. The rest is on the shelf. */
const nearby: Record<string, ToolId[]> = {
  video: ['blurred-fit', 'crop', 'zoom-in', 'motion', 'dissolve', 'color-all'], audio: ['voice', 'sound-fade', 'mix-track'],
  captions: ['put-caption', 'layout-caption', 'caption-style', 'highlight', 'delete-caption'], titles: ['title', 'segment-title', 'delete-title'],
}

/** The right side of the screen: what is chosen on the timeline and the form of the tool that is open. */
export default function SequenceOptions({ document, chosen, music, editor, notice }: {
  document: SequenceDocument; chosen: ChosenItem; music: MusicAsset | null
  /** Why nothing can be changed here. It takes the place of the form. */
  notice?: ReactNode
  editor?: {
    /** Changes when the version under the form changes. */
    version: string; path: string; clips: Clip[]; finishing?: FinishCapabilities; zoom?: ZoomCapabilities; batch: Operation[]; disabled: boolean
    onAdd: (steps: Operation[], name?: string) => void
  }
}) {
  const desk = useDesk()
  const { track, item } = chosen
  const span = item && framesOfItem(document, track, item)
  const segment = segmentOf(document, item)
  // A title or an image over the video has no stretch of its own: the tools of a stretch then start on the first one.
  const target = segment ?? document.segments[0]
  const mix = document.assembly?.tracks.find(candidate => candidate.id === track.id)?.mix
  const added = document.assembly?.music
  const credit = item?.id === musicTrackId ? music?.credit : item?.assetId ? document.broll?.items.find(entry => entry.id === item.segmentId)?.asset.credit : undefined
  // These have their fields on the shelf, where their files are: a form about a stretch would not be about them.
  const panel: ToolId | undefined = !item ? undefined : track.id === brollTrackId ? 'broll' : item.id === musicTrackId ? 'music' : track.kind === 'graphics' ? 'graphics' : undefined
  // The form keeps its name while it is there, also when the shelf goes to another subject.
  const formTool = toolOf(desk.form.tool)

  function chooseSegment(id: string) {
    const lane = document.tracks.find(candidate => candidate.kind === (track.kind === 'audio' ? 'audio' : 'video') && candidate.id !== brollTrackId && candidate.items.some(entry => entry.segmentId === id && !entry.assetId))
    const next = lane?.items.find(entry => entry.segmentId === id)
    if (lane && next) desk.select({ trackId: lane.id, itemId: next.id })
  }

  return <div className="sequence-options">
    <header>
      <h3>{item ? itemName(document, track, item, music) : 'Nada escolhido'}</h3>
      {span && <p>{spanText(span.start, span.end)}</p>}
      {mix && <p>{mix.muted ? 'Faixa sem som' : `Volume da faixa ${mix.gain} dB`}</p>}
      {added && item?.id === musicTrackId && <p>{describeMusic(added)} · começa em {musicSeconds(added.fromSeconds)} da música · sobe em {musicSeconds(secondsOf(added.fadeInFrames))} e desce em {musicSeconds(secondsOf(added.fadeOutFrames))}</p>}
      {credit && <AssetCredits credit={credit} />}
      {segment && <button type="button" className="mini-button" onClick={() => desk.inspectSource(segment.sourceStartSeconds, segment.sourceEndSeconds)}>Ver na gravação original</button>}
    </header>
    {notice}
    {editor && <>
      {nearby[track.kind] && track.id !== brollTrackId && <div className="options-nearby" role="group" aria-label="Mais usados com este item">
        {nearby[track.kind].map(id => <ToolButton key={id} id={id} pressed={desk.form.tool === id} onClick={() => desk.openTool(id)} />)}
      </div>}
      {panel && !formTool ? <section aria-label="Opções"><p>Os ajustes ficam no painel à esquerda.</p>
        <ToolButton id={panel} pressed={desk.tool === panel} onClick={() => desk.openTool(panel)} /></section> : <section aria-label={formTool?.name ?? 'Encaixe'}>
        <h4>{formTool?.name ?? 'Encaixe'}</h4><p>{formTool?.phrase ?? 'Como a imagem ocupa a tela'}.</p>
        <FreshForm turn={desk.form.turn} item={item?.id ?? ''} version={editor.version} exists={id => document.tracks.some(lane => lane.items.some(entry => entry.id === id))}>
          {(key, sent) => <OperationForm key={key} opening={desk.form} document={document} segment={target}
            item={track.kind === 'titles' ? item?.segmentId : item?.id} clips={editor.clips} path={editor.path} disabled={editor.disabled}
            finishing={editor.finishing} zoom={editor.zoom} batch={editor.batch} onSegment={chooseSegment} onAdd={(steps, name) => { sent(); editor.onAdd(steps, name) }} />}
        </FreshForm>
      </section>}
    </>}
    <SequenceDetails document={document} chosen={chosen} />
  </div>
}

/**
 * Starts the fields again from the version, each time that it changes. A form that the person is using, or where something was already typed,
 * stays as it is: a gesture on the timeline takes nothing from it. With another `turn` or `item` the form is about something else, and starts again
 * in any case. It says so when the person did not choose that: what was written was about an item that does not exist any more.
 */
function FreshForm({ turn, item, version, exists, children }: {
  turn: number; item: string; version: string; exists: (item: string) => boolean; children: (key: string, sent: () => void) => ReactNode
}) {
  const [form, setForm] = useState({ turn, item, version, touched: false, inside: false, lost: false })
  if (form.turn !== turn || form.item !== item) setForm({ turn, item, version, touched: false, inside: false, lost: form.turn === turn && form.touched && !exists(form.item) })
  else if (form.version !== version && !form.touched && !form.inside) setForm({ ...form, version })
  const change = (now: Partial<typeof form>) => setForm(before => ({ ...before, ...now }))
  const leaves = (event: FocusEvent) => { if (!event.currentTarget.contains(event.relatedTarget)) change({ inside: false }) }
  return <div onInput={() => change({ touched: true, lost: false })} onFocus={() => change({ inside: true })} onBlur={leaves}>
    {form.lost && <p role="alert">O item que você estava mudando saiu da montagem, e o que estava escrito aqui saiu com ele.</p>}
    {children(`${form.turn} ${form.item} ${form.version}`, () => change({ touched: false }))}
  </div>
}
