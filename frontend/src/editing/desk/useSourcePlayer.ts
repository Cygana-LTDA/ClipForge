import { useEffect, useMemo, useRef, useState } from 'react'
import type { EditedClock, Place, SourceClock, StageView } from '../../sequence/desk/sequenceDesk'

/**
 * The video on the stage: its clock for the timeline, and playing only a stretch of the original. While the edited video is there it keeps the time
 * (`follow`), and the original waits at the last moment that both had.
 */
export function useSourcePlayer(showView: (view: StageView) => void) {
  const [player, setPlayer] = useState<HTMLVideoElement | null>(null)
  const element = useRef<HTMLVideoElement | null>(null)
  const end = useRef<number | null>(null)
  // Kept here, and not read from the element each time: while it plays, two readings of the same drawing would not agree.
  const now = useRef(0)
  const place = useRef<Place | null>(null)
  const listeners = useRef(new Set<() => void>())
  const edited = useRef<{ clock: EditedClock; stop: () => void } | null>(null)

  useEffect(() => {
    element.current = player
    if (!player) return
    let frame = 0
    const tell = () => {
      if (end.current !== null && player.currentTime >= end.current) {
        player.pause()
        end.current = null
      }
      if (now.current === player.currentTime) return
      now.current = player.currentTime
      for (const listener of listeners.current) listener()
    }
    // The events of the element come four times a second, and the line of the timeline has to walk.
    const follow = () => { tell(); frame = player.paused ? 0 : requestAnimationFrame(follow) }
    const play = () => { cancelAnimationFrame(frame); follow() }
    const signs = ['timeupdate', 'seeking', 'seeked', 'loadedmetadata', 'pause'] as const
    for (const sign of signs) player.addEventListener(sign, tell)
    player.addEventListener('play', play)
    return () => {
      cancelAnimationFrame(frame)
      for (const sign of signs) player.removeEventListener(sign, tell)
      player.removeEventListener('play', play)
    }
  }, [player])

  const actions = useMemo(() => {
    const tell = () => { for (const listener of listeners.current) listener() }
    const seekOriginal = (seconds: number) => {
      if (!element.current || !Number.isFinite(seconds)) return
      end.current = null
      element.current.currentTime = seconds
    }
    const goToOriginal = (to: Place, stay?: boolean) => {
      place.current = to
      if (!stay) seekOriginal(to.seconds)
      // The element only says it later, and until then this place would not have the moment that it is about.
      if (!stay && element.current) now.current = to.seconds
      tell()
    }
    const clock: SourceClock = {
      read: () => edited.current ? edited.current.clock.place()?.seconds ?? 0 : now.current,
      place: () => edited.current ? edited.current.clock.place() : place.current,
      frame: () => edited.current?.clock.frame() ?? null,
      playing: () => edited.current?.clock.playing() ?? false,
      show: (frame, of) => { edited.current?.clock.show(frame, of); return edited.current !== null },
      seek: seconds => {
        const frame = edited.current?.clock.frameOf(seconds)
        if (frame === undefined) seekOriginal(seconds)
        else if (frame !== null) edited.current!.clock.show(frame)
        // What was cut out is only in the recording, and that is where the person asked to go.
        else { showView('original'); requestAnimationFrame(() => seekOriginal(seconds)) }
      },
      goTo: (to, stay) => { if (!edited.current) goToOriginal(to, stay); else if (!stay) edited.current.clock.show(to.frame) },
      subscribe: onChange => { listeners.current.add(onChange); return () => { listeners.current.delete(onChange) } },
      follow: next => {
        const last = edited.current
        if (last) {
          last.stop()
          edited.current = null
          const left = last.clock.place()
          if (left && !next) goToOriginal(left)
        }
        if (next) { element.current?.pause(); edited.current = { clock: next, stop: next.subscribe(tell) } }
        tell()
      },
    }
    const inspect = (from: number, to: number) => {
      const video = element.current
      if (!video || !Number.isFinite(from) || !Number.isFinite(to) || to <= from) return
      const play = () => {
        seekOriginal(from)
        end.current = to
        void video.play().catch(() => undefined)
        video.focus({ preventScroll: true })
        // Below 900 px the page is one column, and the video may be off the screen.
        video.scrollIntoView({ block: 'nearest' })
      }
      showView('original')
      // It is not on the screen before the next drawing, and gives the time back only then.
      if (edited.current) requestAnimationFrame(play); else play()
    }
    return { clock, inspect, pause: () => { element.current?.pause(); edited.current?.clock.pause() } }
  }, [showView])
  return { setPlayer, ...actions }
}
