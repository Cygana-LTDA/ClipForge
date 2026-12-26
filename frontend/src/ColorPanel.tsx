import { useEffect, useMemo, useRef, useState } from 'react'
import ColorAuto from './ColorAuto'
import ColorCurves from './ColorCurves'
import ColorEffects from './ColorEffects'
import ColorExport from './ColorExport'
import { Controls, LayerHeader, Layers, StyleControls } from './ColorLayers'
import ColorLibrary from './ColorLibrary'
import ColorMarker from './ColorMarker'
import type { MarkSource } from './ColorMarker'
import ColorPreview from './ColorPreview'
import ColorRecording from './ColorRecording'
import type { Recording } from './ColorRecording'
import ColorWheels from './ColorWheels'
import { ColorKeys } from './ColorControl'
import type { LayerEditing } from './ColorControl'
import { gestureOf, isTyped, record, redo, seal, startHistory, undo } from './animation/documentHistory'
import { request } from './projectMedia'
import { both, pickWhite, readNotices, reasonOf } from './sequenceColorApi'
import type { ColorNotice } from './sequenceColorApi'
import { measureRefusal, panelText, withOthers } from './sequenceColorAuto'
import type { Found, PanelColors } from './sequenceColorAuto'
import type { FinishCapabilities, Operation, SequenceDocument, VideoFinish } from './sequenceAssembly'
import { currentFinish } from './sequenceFinishForm'
import { useColorAuto } from './useColorAuto'
import { useColorLibrary } from './useColorLibrary'
import { useSequenceScreen } from './useSequenceScreen'
import { ADJUST, addLayer, adjustGroups, changeLayer, colorOperation, convertGrade, convertRefusal, copyRefusal, copyTargets, cutFinish, emptyGrade, freshIds, gradeText, gradeToSave,
  hasConversions, hasEffects, isConversion, isOn, layerId, putEffect, layerTitle, lengthOf, newLayer, oldColors, pictureAt, sequenceGrade, setValue, shiftGrade, STRENGTH, typeName, ungrouped, usesOldColors, written } from './sequenceColor'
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
  onSave: (operations: Operation[]) => Promise<string>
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
  // In the whole sequence the picture is the one of the segment under the slider.
  const shown = whole ? pictureAt(sequence, at)! : { segmentId, frame: local }
  const segment = sequence.segments.find(item => item.id === shown.segmentId)!
  const { frame } = shown
  const current = useMemo(() => currentFinish('finish-video', sequence, shown.segmentId, batch), [sequence, shown.segmentId, batch])
  const wholeSaved = useMemo(() => sequenceGrade(sequence, batch), [sequence, batch])
  const offset = current?.offset ?? 0
  const opened = (whole ? wholeSaved : current?.settings.grade) ?? null
  const [history, setHistory] = useState(() => startHistory(panelText({ own: opened && (opened.layers.length || hasEffects(opened)) ? opened : addLayer(emptyGrade(known), newLayer(ADJUST, emptyGrade(known)), known), others: {} })))
  // `received`: what other segments accepted here. It is in the same history, so one step undoes a proposal in all of them.
  const { own: grade, others: received } = useMemo(() => JSON.parse(history.present) as PanelColors, [history.present])
  const kept = useMemo(() => gradeToSave(grade), [grade])
  const text = useMemo(() => kept && JSON.stringify(kept), [kept])
  const [chosen, setChosen] = useState(() => grade.layers.at(-1)?.id ?? '')
  const [place, setPlace] = useState<Place>('adjust')
  const [visited, setVisited] = useState(false)
  const [tab, setTab] = useState<Tab>('light')
  const [leftOld, setLeftOld] = useState(false)
  const [refusal, setRefusal] = useState('')
  const [accepted, setAccepted] = useState<string | null>(null)
  const [dropping, setDropping] = useState(false)
  const [dropNote, setDropNote] = useState('')
  const [copies, setCopies] = useState<string[]>([])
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
  const others = whole ? [] : sequence.segments.filter(item => item.id !== segmentId)
  /** The batch with what the other segments received here. */
  const pending = useMemo(() => withOthers(batch, received, (id, colour) => colorOperation(sequence, id, batch, colour)), [sequence, batch, received])
  const targets = whole ? [] : copyTargets(sequence, copies, pending, kept, offset)
  const conversions = grade.layers.filter(item => isConversion(item, known))
  // Every segment comes from the one recording of the project. One that receives the whole colour already receives the conversion with it.
  const numbered = (id: string) => { const index = sequence.segments.findIndex(item => item.id === id); return `${index + 1} · ${sequence.segments[index].label}` }
  const waiting = others.filter(({ id }) => !targets.includes(id) && !(conversions.length && hasConversions(currentFinish('finish-video', sequence, id, pending)?.settings.grade, conversions, known)))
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
  const auto = useColorAuto({ path, revisionId, segmentId, order: measured.filter(({ refusal }) => !refusal).map(({ id }) => id), gradeOf })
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
  useEffect(() => () => reading.current?.abort(), [])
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
  const change = (next: ColorLayer) => put(changeLayer(grade, layer?.id ?? '', () => next))
  function close() {
    if (busy || (dirty && !window.confirm('Descartar as alterações não salvas?'))) return
    closing.current = true
    onClose()
  }
  const go = (next: Place) => { setPlace(next); setDropping(false); if (next === 'library') setVisited(true) }

  // On the window: when the element with the keyboard goes away, the page has it and the panel would hear nothing.
  const pressed = useRef<(event: KeyboardEvent) => void>(() => {})
  useEffect(() => {
    pressed.current = event => {
      if (event.defaultPrevented) return
      if (event.key === 'Escape') {
        // Here and not in `onCancel`: the browser lets a page refuse a second Esc only on the key itself.
        event.preventDefault()
        if (event.repeat) return
        if (auto.marking) auto.setMarking(null); else if (auto.run) auto.cancel(); else if (dropping) setDropping(false); else if (auto.task && place === 'adjust') auto.close(); else close()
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
    setBusy(true)
    setError('')
    try {
      const operations: Operation[] = []
      if (whole) { if (changed) operations.push({ op: 'grade-sequence', settings: kept }) } else {
        if (changed) operations.push(colorOperation(sequence, segmentId, batch, kept, await framingOf(sequence, segmentId, batch, format)))
        for (const id of targets) {
          const there = currentFinish('finish-video', sequence, id, batch)?.offset ?? 0
          operations.push(colorOperation(sequence, id, batch, kept && shiftGrade(kept, there - offset), await framingOf(sequence, id, batch, format)))
        }
        for (const { id } of toConvert) {
          operations.push(colorOperation(sequence, id, batch, convertGrade(gradeOf(id), conversions, known), await framingOf(sequence, id, batch, format)))
        }
        for (const id of receivers) operations.push(colorOperation(sequence, id, batch, gradeToSave(received[id]), await framingOf(sequence, id, batch, format)))
      }
      if (operations.length > most) throw new Error(`O lote ainda aceita ${most} ${most === 1 ? 'operação' : 'operações'}, e aqui são ${operations.length}. Aplique o que já está nele, ou mude menos trechos de uma vez.`)
      if (action === 'stage') { onStage(operations); return }
      const reason = await onSave(operations)
      setError(reason)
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
    } catch (reason) { if (!controller.signal.aborted) setDropNote(reasonOf(reason)) }
  }

  const under = whole ? current?.settings.grade ?? null : null
  const { notices, growth } = useNotices(path, grade, under, known)
  const offersConversion = !whole && !conversions.length && recording.value?.hint?.type === 'hdr'
  const said = notices.filter(notice => !(offersConversion && notice.code === 'hdr-not-converted'))
  const blocked = Boolean(refusal) || busy
  // The server speaks of the fields of the document. Here it is a layer with a name and a box that can be unticked.
  const reader = /^Cor, camada ([^:]+): com o halo ligado/.exec(refusal)?.[1]
  const readerLayer = reader && grade.layers.find(item => item.id === reader)
  const refused = readerLayer ? `Com o halo ligado, «${layerTitle(readerLayer)}» não pode ler a imagem original depois de uma correção, porque a imagem original não tem o halo. Desmarque «Ler a imagem original» nessa camada, em «Nome, força e mistura», ou desligue o halo.` : refusal
  const type = layer && known.types[layer.type]
  const editing: LayerEditing | null = layer ? { layer, clock, change, canMove: canMove && !type?.first } : null
  const specs = type ? { ...type.values, ...(type.takesStrength && { [STRENGTH]: known.strength }) } : {}
  const underText = useMemo(() => under && JSON.stringify(under), [under])
  const wholeText = useMemo(() => wholeSaved && JSON.stringify(wholeSaved), [wholeSaved])
  const restore = accepted ? () => put(JSON.parse(accepted) as Grade) : undefined
  const places: [Place, string][] = [['adjust', 'Ajuste'], ['library', 'Estilos e LUTs'], ['out', others.length ? 'Copiar e exportar' : 'Exportar']]
  return <dialog ref={dialog} className="color-panel" aria-labelledby="color-title"
    // Ways of closing that are not a key, as the gesture of a phone. The one of a file field also comes up to here, and is only of that field.
    onCancel={event => { if (event.target !== event.currentTarget) return; event.preventDefault(); if (auto.marking) auto.setMarking(null); else if (dropping) setDropping(false); else close() }}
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
          title="Junta com as outras operações da montagem, para gravar tudo de uma vez">Adicionar ao lote</button>
        {!batch.length && <button type="button" className="primary" disabled={!dirty || blocked || hasOld} onClick={() => void finish('save')}>Gravar nova versão</button>}
      </div>
    </header>
    {error && <p role="alert" className="color-error">{error}</p>}
    <div className="color-body">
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
        dropping={dropping} onDrop={pixels => void drop(pixels)} onCancelDrop={() => { setDropping(false); setDropNote('') }}
        onAnswer={(answered, reason) => { if (view) return; setRefusal(reason); if (!reason) setAccepted(answered) }} />
      </div>
      {auto.marking && <ColorMarker key={auto.marking.title + auto.marking.panes.map(({ segmentId: id }) => id).join()} marking={auto.marking} sourceOf={markSource} onCancel={() => auto.setMarking(null)} />}
      <div className="color-side-panel" inert={Boolean(auto.marking)}>
        {hasOld ? <OldColors settings={current!.settings} onLeave={() => setLeftOld(true)} onClose={onClose} /> : <>
          <div className="color-tabs color-places" role="group" aria-label="Partes do painel">
            {places.map(([key, label]) => <button key={key} type="button" aria-pressed={place === key} onClick={() => go(key)}>{label}</button>)}
          </div>
          {refusal && (place !== 'adjust' || layer?.type !== 'color-warper') && <div className="color-refusal" role="alert"><p>{refused}</p>
            {readerLayer && <button type="button" className="mini-button" onClick={() => put(putEffect(grade, 'halation', undefined))}>Desligar o halo</button>}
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
            {!whole && <ColorAuto auto={auto} known={known} segmentId={segmentId} segments={measured} sourceOf={markSource} over={wholeText} onAccept={accept} onConvert={convertAndMeasure} onCamera={toCamera} />}
            {receivers.length > 0 && !auto.task && <p className="color-note" role="status">Quando você gravar, a cor também muda em {receivers.map(numbered).join(', ')}. «Desfazer» volta atrás.</p>}
            {/* The layers wait while a proposal is being judged: it was measured on them. */}
            {!auto.task && <>
            <Layers grade={grade} known={offered} chosen={layer?.id} onChoose={id => { setChosen(id); setDropping(false) }} onChange={(next, id) => { put(next); if (id) setChosen(id) }} onLibrary={() => go('library')} />
            {said.length > 0 && <ul className="color-notices" role="status" aria-label="Avisos sobre a cor">{said.map((notice, index) => {
              const about = grade.layers.find(item => item.id === notice.layerId)
              return <li key={index}>{about && `${layerTitle(about)}: `}{notice.message}</li>
            })}</ul>}
            <ColorEffects grade={grade} known={known} whole={whole} sequence={whole ? null : wholeSaved} growth={growth} onChange={put} />
            {layer && !type && <p>Esta versão da tela não conhece o tipo «{layer.type}». A camada fica como está.</p>}
            {layer && type && editing && <div className="color-layer" key={layer.id}>
              <LayerHeader type={type} known={known} editing={editing} />
              {layer.type === ADJUST ? <>
                <div className="color-tabs" role="group" aria-label="Controles da correção">
                  {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} onClick={() => setTab(key)}>{label}</button>)}
                </div>
                {tab === 'light' && <>
                  <div className="color-white">
                    <button type="button" className="mini-button" aria-pressed={dropping} onClick={() => { setDropping(!dropping); setDropNote('') }}>Conta-gotas do branco</button>
                    <p role="status">{dropNote || 'Aponte algo que devia ser cinza ou branco.'}</p>
                  </div>
                  <Controls names={adjustGroups.white} specs={type.values} editing={editing} />
                  <Controls names={adjustGroups.light} specs={type.values} editing={editing} />
                </>}
                {tab === 'wheels' && <ColorWheels {...editing} specs={type.values} />}
                {tab === 'curves' && <ColorCurves layer={layer} specs={type.curves} most={known.maxCurvePoints} change={change} />}
                {tab === 'intensity' && <Controls names={[...adjustGroups.intensity, ...ungrouped(type)]} specs={type.values} editing={editing} />}
              </> : <StyleControls type={type} known={known} editing={editing} refusal={refusal} onRestore={restore} />}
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
            {others.length > 0 && <section className="color-shelf color-copy" aria-label="Copiar esta cor para outros trechos">
              <h3>Copiar esta cor para outros trechos</h3>
              <p className="color-note">A cor inteira dos trechos marcados é trocada por esta quando você gravar.</p>
              {others.map(other => {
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
    <p>Ele tem {oldText(settings)}, feitos em «Compor e tratar imagem». Eles não andam junto com este painel: é um ou outro.</p>
    <p>O ajuste novo trabalha com a luz de outro jeito, e não existe um número que dê exatamente a mesma imagem. Por isso ele começa neutro, e os números antigos ficam à vista para você se guiar.</p>
    <p>A imagem ao lado aparece sem eles. Nada muda no trecho até você gravar.</p>
    <div className="color-row"><button type="button" className="primary" onClick={onLeave}>Passar para o ajuste novo</button>
      <button type="button" className="secondary" onClick={onClose}>Continuar com os antigos</button></div>
  </section>
}
const OldNumbers = ({ settings }: { settings: VideoFinish }) =>
  <p className="color-note">Antes: {oldText(settings)}. Saem quando você gravar a cor nova.</p>
