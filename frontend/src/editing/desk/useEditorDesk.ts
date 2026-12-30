import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { navigate, readLocation, subscribeLocation } from '../../shared/navigation'
import type { Project } from '../../shared/projectMedia'
import type { Desk, DockName, ReviewAsked, Selection, StageView, VersionState } from '../../sequence/desk/sequenceDesk'
import { areas, toolOf, toolsOf } from '../../sequence/tools/tools'
import type { FormOpening, GestureAct, Tool, ToolGroup } from '../../sequence/tools/tools'
import { anchorLink, checkAnchor, cutsAnchors, placeOf } from './deskArea'
import { useSourcePlayer } from './useSourcePlayer'

const dockNames: DockName[] = ['stage', 'shelf', 'options', 'changes', 'pending', 'timeline', 'color', 'adjust', 'check', 'review']
const opensShelf = (tool?: Tool) => Boolean(tool && 'shelf' in tool.opens)
/** What only makes sense with sound in the recording. */
const needsSound = ['voice', 'mix-track', 'sound-fade', 'voice-comparison', 'audio-recovery', 'pauses', 'word-captions']
/** These work without any version. */
const always = ['transcript', 'history', 'source', 'activity']

/** The state of the editing screen: the area comes from the address, and the rest is what the person has open. */
export function useEditorDesk(project: Project | null) {
  const location = useSyncExternalStore(subscribeLocation, readLocation)
  const place = placeOf(location)
  const { area } = place
  const [view, showView] = useState<StageView>('edited')
  const player = useSourcePlayer(showView)
  const [docks, setDocks] = useState<Desk['docks']>({})
  const [group, setGroup] = useState<ToolGroup>('speech')
  const [tool, setTool] = useState<string>('transcript')
  const [form, setForm] = useState<Desk['form']>({ op: 'finish-video', focus: 'fit', tool: '', turn: 0 })
  const [selection, setSelection] = useState<Selection | null>(null)
  const [check, setCheck] = useState<ReviewAsked>(place.check ?? 'segment')
  const [changes, showChanges] = useState(false)
  const [version, setVersion] = useState<VersionState>({ kind: 'loading' })
  const [searching, setSearching] = useState(false)
  const [wholeColour, setWholeColour] = useState(false)

  // A link inside the page changes only the anchor: what it names opens, also over what the person had open.
  const anchor = new URL(location).hash
  const [followed, setFollowed] = useState(anchor)
  if (anchor !== followed) {
    setFollowed(anchor)
    if (place.tool) { setTool(place.tool); setGroup('speech') }
    if (place.check) setCheck(place.check)
    else if (check === 'context') setCheck('segment')
  }

  const takers = useMemo(() => Object.fromEntries(dockNames.map(name => [name, (element: HTMLElement | null) =>
    setDocks(previous => previous[name] === element ? previous : { ...previous, [name]: element })])) as Record<DockName, (element: HTMLElement | null) => void>, [])
  /** What a region gives itself to, as its `ref`: the same function each time, or it would leave and come back at each drawing. */
  const dockOf = useCallback((name: DockName) => takers[name], [takers])
  const go = useCallback((to: string) => navigate(anchorLink(readLocation(), to)), [])
  const { pause } = player
  // The original is not on screen in the review, and its sound over what is being checked would only confuse.
  useEffect(() => { if (area === 'review') pause() }, [area, pause])

  const openCheck = useCallback((next: ReviewAsked, keepResult = false) => {
    setCheck(next)
    if (!keepResult) go(checkAnchor(next))
  }, [go])
  const wantsFocus = useRef(false)
  const claimFocus = useCallback(() => {
    const wanted = wantsFocus.current
    wantsFocus.current = false
    return wanted
  }, [])
  const openForm = useCallback((opening: FormOpening, tool: string, takesFocus: boolean) => {
    wantsFocus.current = takesFocus
    setForm(previous => ({ ...opening, tool, turn: previous.turn + 1 }))
  }, [])
  const acts = useRef(version)
  useEffect(() => { acts.current = version })
  const gestures = useRef<((act: GestureAct) => void) | null>(null)
  const setGestures = useCallback<Desk['setGestures']>(act => { gestures.current = act }, [])

  const openTool = useCallback((id: string) => {
    const chosen = toolOf(id)
    if (!chosen) return
    const { opens } = chosen
    setSearching('act' in opens && opens.act === 'search')
    if ('act' in opens) {
      if (opens.act === 'undo' || opens.act === 'redo') acts.current[opens.act]?.()
      else if (opens.act === 'search') return
      // Nothing is changed out of sight: from an area without the timeline, the first time only shows it.
      else if (['edit', 'color'].includes(placeOf(readLocation()).area)) gestures.current?.(opens.act)
      else go('editing-sequence')
      return
    }
    if ('cuts' in opens) { go(cutsAnchors[opens.cuts]); return }
    if (id === 'color' || id === 'color-all') setWholeColour(id === 'color-all')
    if ('area' in opens) { go(areas.find(item => item.id === opens.area)!.anchor); return }
    if ('review' in opens) { openCheck(opens.review); return }
    setTool(id)
    if (chosen.group) setGroup(chosen.group)
    if ('form' in opens) openForm(opens.form, id, true)
    if (placeOf(readLocation()).area !== 'edit') go('editing-sequence')
    // The card that was pressed gives its place to the panel, and the keyboard goes with it.
    if ('shelf' in opens) window.setTimeout(() => document.getElementById('editing-transcription')?.focus({ preventScroll: true }))
  }, [go, openCheck, openForm])

  const openGroup = useCallback((id: ToolGroup) => {
    const inside = toolsOf(id)
    setGroup(id)
    if (inside.length === 1 || (opensShelf(inside[0]) && inside.length <= 2)) openTool(inside[0].id)
    else setTool('')
  }, [openTool])

  const select = useCallback<Desk['select']>((next, opening) => {
    setSelection(next)
    if (opening === null) setForm(previous => ({ ...previous, tool: '' }))
    if (!opening) return
    setTool('')
    openForm(opening.form, opening.tool ?? '', false)
  }, [openForm])

  const sourceSeconds = project?.durationSeconds ?? 0
  const sourceSize = useMemo(() => ({ width: project?.width ?? 0, height: project?.height ?? 0 }), [project?.width, project?.height])
  const desk = useMemo<Desk>(() => ({
    area, docks, tool, openTool, form, claimFocus, selection, select, check, openCheck, changes, showChanges, view, showView, wholeColour, setWholeColour, sourceSeconds, sourceSize,
    source: player.clock, inspectSource: player.inspect, setVersion, setGestures,
  }), [area, docks, tool, openTool, form, claimFocus, selection, select, check, openCheck, changes, view, wholeColour, sourceSeconds, sourceSize, player.clock, player.inspect, setGestures])

  /** Why a tool cannot be used now, or nothing. */
  const unavailable = useCallback((asked: Tool) => {
    const { opens, id } = asked
    if (needsSound.includes(id) && project && !project.hasAudio) return 'Este vídeo não tem som.'
    if ('cuts' in opens || 'area' in opens || always.includes(id)) return
    if ('act' in opens && opens.act === 'search') return
    if ('act' in opens && (opens.act === 'undo' || opens.act === 'redo')) return version[opens.act] ? undefined : `Nada para ${opens.act === 'undo' ? 'desfazer' : 'refazer'}.`
    if (version.kind === 'none') return id === 'new-version' ? undefined : 'Comece uma montagem primeiro.'
    if (version.kind === 'loading') return 'Abrindo a montagem…'
    if (version.kind === 'old' && !('review' in opens)) return 'Volte à versão atual para mudar.'
  }, [project, version])

  return { desk, dockOf, place, group, openGroup, version, unavailable, searching, setSearching, setPlayer: player.setPlayer }
}
export type EditorDeskState = ReturnType<typeof useEditorDesk>
