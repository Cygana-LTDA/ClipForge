import { useState } from 'react'
import type { FocusEvent, ReactNode } from 'react'
import type { Clip } from '../../shared/projectMedia'
import { AssetCredits } from '../base/SequenceAssetImport'
import { brollTrackId } from '../base/sequenceAssembly'
import type { FinishCapabilities, Operation, SequenceDocument, ZoomCapabilities } from '../base/sequenceAssembly'
import { secondsOf, spanText } from '../base/sequenceTime'
import { useOpening } from '../base/useOpening'
import { describeMusic, musicSeconds, musicTrackId } from '../../audio/sequence/sequenceMusic'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import { useDesk } from '../desk/sequenceDesk'
import { framesOfItem, itemName, segmentOf } from '../timeline/timelineItems'
import type { ChosenItem } from '../timeline/timelineItems'
import ToolButton from '../tools/ToolButton'
import { toolOf } from '../tools/tools'
import type { ToolId } from '../tools/tools'
import { howItSaves } from './howItSaves'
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
  const live = howItSaves(desk.form.op) === 'live'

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
        <FreshForm turn={desk.form.turn} brings={Boolean(desk.form.preset)} item={item?.id ?? ''} version={live ? about(document, target?.id) : editor.version} live={live} exists={id => document.tracks.some(lane => lane.items.some(entry => entry.id === id))}>
          {(key, sent, fresh, held) => <OperationForm key={key} held={held} opening={fresh ? desk.form : { ...desk.form, preset: undefined }} document={document} segment={target}
            item={track.kind === 'titles' ? item?.segmentId : item?.id} clips={editor.clips} path={editor.path} disabled={editor.disabled}
            finishing={editor.finishing} zoom={editor.zoom} batch={editor.batch} onSegment={chooseSegment} onAdd={(steps, name) => { sent(); editor.onAdd(steps, name) }}
            onKept={next => sent(next && about(next, target?.id))} />}
        </FreshForm>
      </section>}
    </>}
    <SequenceDetails document={document} chosen={chosen} />
  </div>
}

/** Everything that the forms of settings are about: a piece with its place, and what belongs to the whole version. */
const about = (document: SequenceDocument, segmentId?: string) => JSON.stringify([document.segments.find(segment => segment.id === segmentId),
  document.assembly?.segments.find(segment => segment.input.id === segmentId), document.assembly?.titles, document.assembly?.tracks, document.durationFrames])

/**
 * Starts the fields again from the version, each time that it changes. A form that the person is using, or where something was already typed,
 * stays as it is: a gesture on the timeline takes nothing from it. With another `turn` or `item` the form is about something else, and starts again
 * in any case. It says so when the person did not choose that: what was written was about an item that does not exist any more.
 * `live`: the form saves by itself, so what it says is in the version, and it only starts again when something else changed what it is about.
 */
function FreshForm({ turn, brings, item, version, live, exists, children }: {
  turn: number; item: string; version: string; live: boolean
  /** Whether the tool came with a choice, that is done as soon as the form can. */
  brings: boolean
  exists: (item: string) => boolean
  /** `sent`: what was written went on its way; with the version that has it, or null when the form has to start again. `fresh`: it is as the person opened it, and what the tool brings chosen is for this item and not for the next one that is chosen. `held`: as in useOpening. */
  children: (key: string, sent: (version?: string | null) => void, fresh: boolean, held: boolean) => ReactNode
}) {
  const [form, setForm] = useState({ turn, brings, item, version, round: 0, moved: false, touched: false, inside: false, lost: false, undone: false })
  const opening = useOpening(`${form.turn} ${form.item} ${form.round}`)
  const held = live && opening.held
  if (form.turn !== turn || form.item !== item) setForm({ turn, brings: brings && form.turn !== turn, item, version, round: 0, moved: form.turn === turn, touched: false, inside: false,
    lost: form.turn === turn && form.touched && !exists(form.item), undone: held && form.brings })
  // What waits starts from the version that comes, and is still as the person opened it.
  else if (held && form.version !== version) setForm({ ...form, version })
  else if (form.version !== version && !form.touched && (live || !form.inside)) setForm({ ...form, version, round: form.round + 1 })
  const change = (now: Partial<typeof form>) => setForm(before => ({ ...before, ...now }))
  const leaves = (event: FocusEvent) => { if (!event.currentTarget.contains(event.relatedTarget)) change({ inside: false }) }
  const sent = (next?: string | null) => setForm(before => ({ ...before, touched: false, ...(next && { version: next }), ...(next === null && { round: before.round + 1 }) }))
  return <div onInput={() => change({ touched: true, lost: false, undone: false })} onFocus={() => change({ inside: true })} onBlur={leaves}>
    {form.lost && <p role="alert">O item que você estava mudando saiu da montagem, e o que estava escrito aqui saiu com ele.</p>}
    {form.undone && <p role="alert">O que você escolheu antes não entrou, porque a mudança anterior ainda estava sendo gravada. Volte ao trecho e escolha de novo.</p>}
    {children(`${form.turn} ${form.item} ${form.round} ${live ? opening.round : 0}`, sent, form.round === 0 && !(live && form.moved), held)}
  </div>
}
