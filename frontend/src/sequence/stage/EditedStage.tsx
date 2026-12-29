import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { CSSProperties } from 'react'
import type { MusicAsset } from '../../audio/sequence/sequenceMusic'
import type { FinishCapabilities, SequenceDocument } from '../base/sequenceAssembly'
import { clockText } from '../base/sequenceTime'
import { useSequenceScreen } from '../base/useSequenceScreen'
import { useDesk } from '../desk/sequenceDesk'
import { frameOfSource, sourceOfFrame } from '../timeline/timelineMap'
import ToolIcon from '../tools/ToolIcon'
import { onlyInRender } from './stageNotices'
import { nothingYet, songFile, StagePlayer } from './stagePlayer'
import { useStageParts } from './useStageParts'
import './stage.css'

/** What has a use of its own for the space bar. A piece of the timeline is chosen with Enter too, and there the space plays, as in any editor. */
const typesSpace = 'button:not(.timeline-item), a, input:not([type="range"]), select, textarea, video, summary, [contenteditable]'

/**
 * The edited video in the middle of the screen, made here from the recording and the version, without a render (docs/index.html#palco-editado).
 * `document`: what the screen shows, with what is still on its way to be saved. `revisionId`: the last saved one, which the server knows.
 */
export default function EditedStage({ document, path, revisionId, music, finishing }: {
  document: SequenceDocument; path: string; revisionId: string; music: MusicAsset | null; finishing?: FinishCapabilities
}) {
  const { source, view, area, sourceSize: recording } = useDesk()
  const { format } = useSequenceScreen()
  const shown = view === 'edited' && area !== 'cuts' && area !== 'review'
  const parts = useStageParts(document, `${path}/revisions/${revisionId}/transcripts`)
  const canvas = useRef<HTMLCanvasElement>(null)
  const [player, setPlayer] = useState<StagePlayer | null>(null)
  const [{ tell, subscribe }] = useState(() => {
    const listeners = new Set<() => void>()
    return { tell: () => { for (const listener of listeners) listener() }, subscribe: (onChange: () => void) => { listeners.add(onChange); return () => { listeners.delete(onChange) } } }
  })
  const state = useSyncExternalStore(subscribe, () => player?.state ?? nothingYet)
  /** While something is carried, the version as it would be with it. It goes away with the next version. */
  const [carried, setCarried] = useState<{ document: SequenceDocument; over: SequenceDocument } | null>(null)
  const drawn = carried?.over === document ? carried.document : document
  const latest = useRef(drawn)
  useEffect(() => { latest.current = drawn })

  useEffect(() => {
    const made = new StagePlayer(canvas.current!, format, tell)
    // oxlint-disable-next-line react/set-state-in-effect
    setPlayer(made)
    return () => { made.close(); setPlayer(null) }
  }, [format, tell])
  const version = useMemo(() => ({ document: drawn, format, recording, edits: parts.edits, words: parts.words, presets: finishing?.textPresets ?? {}, colours: finishing?.grade, address: { path, revisionId }, music }),
    [drawn, format, recording, parts, finishing, path, revisionId, music])
  useEffect(() => { if (player && shown) player.show(version) }, [player, version, shown])

  // The two views are of one clock: each one starts at the moment where the other was.
  const over = useRef(document)
  useEffect(() => { over.current = document })
  useEffect(() => {
    if (!player || !shown) return
    const { segments } = latest.current
    // Nobody went anywhere yet: the edited video starts at its own beginning, and not at the piece that has the beginning of the recording.
    const start = source.place() || source.read() > 0 ? frameOfSource(segments, source.read(), source.place()) : null
    if (start !== null) player.seek(start)
    source.follow({
      frame: () => player.state.frame,
      place: () => sourceOfFrame(latest.current.segments, player.state.frame),
      show: (frame, of) => { setCarried(of && of !== over.current ? { document: of, over: over.current } : null); if (of) latest.current = of; player.seek(frame, of) },
      frameOf: seconds => frameOfSource(latest.current.segments, seconds, sourceOfFrame(latest.current.segments, player.state.frame)),
      pause: () => player.pause(),
      playing: () => player.state.playing,
      subscribe,
    })
    return () => { player.pause(); source.follow(null) }
  }, [player, shown, source, subscribe])

  // Nobody watches a page that is hidden, and it would go on spending the machine.
  useEffect(() => {
    const hide = () => { if (window.document.hidden) player?.pause() }
    window.document.addEventListener('visibilitychange', hide)
    return () => window.document.removeEventListener('visibilitychange', hide)
  }, [player])

  const toggle = () => { if (player?.state.playing) player.pause(); else void player?.play() }
  const act = useRef(toggle)
  useEffect(() => { act.current = toggle })
  useEffect(() => {
    if (!shown) return
    const listen = (event: KeyboardEvent) => {
      if (event.key !== ' ' || event.repeat || event.ctrlKey || event.altKey || event.metaKey || event.defaultPrevented) return
      if ((event.target instanceof Element && event.target.closest(typesSpace)) || window.document.querySelector('dialog[open], [role=menu]')) return
      event.preventDefault()
      act.current()
    }
    // The click of a button comes with the key going up.
    const release = (event: KeyboardEvent) => { if (event.key === ' ' && event.target instanceof Element && event.target.matches('.timeline-item')) event.preventDefault() }
    window.addEventListener('keydown', listen)
    window.addEventListener('keyup', release)
    return () => { window.removeEventListener('keydown', listen); window.removeEventListener('keyup', release) }
  }, [shown])

  // The sharpness follows the size on the screen.
  useEffect(() => {
    if (!player || !canvas.current) return
    const watch = new ResizeObserver(() => player.redraw())
    watch.observe(canvas.current)
    return () => watch.disconnect()
  }, [player])

  // The player is who asks whether the server is back, also for what the version only names.
  const { failed, retry: readAgain } = parts
  const { away } = state
  useEffect(() => { if (failed === 'away') player?.lose() }, [failed, player])
  const wasAway = useRef(false)
  useEffect(() => { if (wasAway.current && !away && failed === 'away') readAgain(); wasAway.current = away }, [away, failed, readAgain])
  const again = () => { readAgain(); player?.retry() }
  const named = (ids: string[], why: string) => ids.flatMap(id => {
    const title = id === songFile ? document.assembly?.music && 'Música' : document.broll?.items.find(item => item.asset.id === id)?.asset.credit.title
    return title ? [`${id === songFile ? title : `Imagem «${title}»`}: ${why}`] : []
  })
  const notices = useMemo(() => onlyInRender(document), [document])
  const said = [...notices.map(({ name, why }) => `${name}: ${why}`), ...state.hidden.map(name => `Cor «${name}»: a área se move, e aparece com o vídeo parado`),
    ...named(state.broken, 'este navegador não abriu o arquivo'), ...named(state.mixed, 'a cor das partes transparentes pode ser outra'),
    ...state.lost.length ? ['Animação: este navegador não abriu o arquivo'] : [], ...state.unreadable ? ['Este navegador não toca esta gravação: aqui ela aparece quadro a quadro, sem som'] : []]
  return <div className="stage-edited">
    <div className="stage-screen"><canvas ref={canvas} role="img" aria-label="Vídeo editado" style={{ '--shape': format.width / format.height } as CSSProperties} onClick={toggle} /></div>
    {(state.away || state.colour || failed) && <div role="alert" className="stage-problem"><span>{state.away || failed === 'away' ? 'O ClipForge não respondeu, e parte do vídeo não abriu. Ela volta sozinha quando ele responder.'
      : state.colour ? `A cor não apareceu aqui. ${state.colour}` : 'Parte da montagem não abriu, e a imagem pode estar incompleta.'}</span>
      {(state.away || failed) && <button type="button" className="secondary" onClick={again}>Tentar de novo</button>}</div>}
    <div className="stage-bar">
      <button type="button" className="primary stage-play" onClick={toggle} aria-keyshortcuts="Space" title="Tocar ou pausar (barra de espaço)"><ToolIcon name={state.playing ? 'pause' : 'play'} />{state.playing ? 'Pausar' : 'Tocar'}</button>
      <span className="stage-time"><b>{clockText(state.frame)}</b> / {clockText(document.durationFrames)}</span>
      {state.playing && state.slow && <span role="status">Abrindo…</span>}
      {said.length > 0 && <details className="stage-notices"><summary><ToolIcon name="alert" /><span>{said.length === 1 && notices.length === 1 ? `${notices[0].name}: só na prévia exata` : `${said.length} ${said.length === 1 ? 'coisa só aparece' : 'coisas só aparecem'} na prévia exata`}</span></summary>
        <div><ul>{said.map(text => <li key={text}>{text}</li>)}</ul><p>Veja em «Revisar», na prévia exata.</p></div></details>}
    </div>
  </div>
}
