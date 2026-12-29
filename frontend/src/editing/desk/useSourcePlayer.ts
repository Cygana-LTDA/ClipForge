import { useEffect, useMemo, useRef, useState } from 'react'
import type { Place, SourceClock } from '../../sequence/desk/sequenceDesk'

/** The original video on the stage: its clock for the timeline, and playing only a stretch of it. */
export function useSourcePlayer() {
  const [player, setPlayer] = useState<HTMLVideoElement | null>(null)
  const element = useRef<HTMLVideoElement | null>(null)
  const end = useRef<number | null>(null)
  // Kept here, and not read from the element each time: while it plays, two readings of the same drawing would not agree.
  const now = useRef(0)
  const place = useRef<Place | null>(null)
  const listeners = useRef(new Set<() => void>())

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
    const seek = (seconds: number) => {
      if (!element.current || !Number.isFinite(seconds)) return
      end.current = null
      element.current.currentTime = seconds
    }
    const clock: SourceClock = {
      read: () => now.current, seek,
      place: () => place.current,
      goTo: (to, stay) => {
        place.current = to
        if (!stay) seek(to.seconds)
        // The element only says it later, and until then this place would not have the moment that it is about.
        if (!stay && element.current) now.current = to.seconds
        for (const listener of listeners.current) listener()
      },
      subscribe: onChange => { listeners.current.add(onChange); return () => { listeners.current.delete(onChange) } },
    }
    const inspect = (from: number, to: number) => {
      const video = element.current
      if (!video || !Number.isFinite(from) || !Number.isFinite(to) || to <= from) return
      seek(from)
      end.current = to
      void video.play().catch(() => undefined)
      video.focus({ preventScroll: true })
      // Below 900 px the page is one column, and the video may be off the screen.
      video.scrollIntoView({ block: 'nearest' })
    }
    return { clock, inspect, pause: () => element.current?.pause() }
  }, [])
  return { setPlayer, ...actions }
}
