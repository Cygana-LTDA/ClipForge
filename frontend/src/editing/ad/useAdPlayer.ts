import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { ReactEventHandler } from 'react'

type Stretch = { id: string; end: number }

/** The moment of the video, in seconds, for the ones who follow it: only they draw again at each frame. */
class Clock {
  private seconds = 0
  private readonly heard = new Set<() => void>()
  read = () => this.seconds
  follow = (listener: () => void) => { this.heard.add(listener); return () => { this.heard.delete(listener) } }
  tell(seconds: number) {
    if (seconds === this.seconds) return
    this.seconds = seconds
    for (const listener of this.heard) listener()
  }
}
export const useClock = (player: AdPlayer) => useSyncExternalStore(player.clock.follow, player.clock.read)

export type AdPlayer = ReturnType<typeof useAdPlayer>

/** The one video of the stage. `source`: its address, which may become another version of the same ad: the moment stays. `start`: where it opens. */
export function useAdPlayer(source: string | null, start: number) {
  const video = useRef<HTMLVideoElement>(null)
  const [clock] = useState(() => new Clock())
  const [loaded, setLoaded] = useState<{ source: string; state: 'ready' | 'error'; length: number }>()
  const [playing, setPlaying] = useState(false)
  const [stretch, setStretch] = useState<Stretch | null>(null)
  /** Whether the browser refused to play. */
  const [refused, setRefused] = useState(false)
  const end = useRef<number | null>(null)
  const drawn = useRef(0)
  const state = !source ? 'none' as const : loaded?.source === source ? loaded.state : 'loading' as const

  const forget = useCallback(() => { end.current = null; setStretch(null) }, [])
  // `timeupdate` comes some 4 times a second, so the point where a stretch stops is watched at every frame.
  const follow = useCallback(() => {
    cancelAnimationFrame(drawn.current)
    const tick = () => {
      const element = video.current
      if (!element) return
      const to = end.current
      if (to !== null && element.currentTime >= to) {
        element.pause()
        element.currentTime = to
        forget()
      }
      clock.tell(element.currentTime)
      if (!element.paused) drawn.current = requestAnimationFrame(tick)
    }
    drawn.current = requestAnimationFrame(tick)
  }, [clock, forget])
  useEffect(() => () => cancelAnimationFrame(drawn.current), [])

  const goTo = useCallback((seconds: number) => {
    forget()
    const element = video.current
    const to = Math.max(0, seconds)
    clock.tell(to)
    if (element && element.readyState > 0) element.currentTime = to
  }, [clock, forget])
  const pause = useCallback(() => { forget(); video.current?.pause() }, [forget])
  const begin = useCallback(async () => {
    setRefused(false)
    // Changing the address or asking for another stretch interrupts the one before, which is no refusal.
    try { await video.current?.play() }
    catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) { forget(); setRefused(true) } }
  }, [forget])
  const play = useCallback(() => { forget(); return begin() }, [forget, begin])
  const playStretch = useCallback((id: string, from: number, to: number) => {
    const element = video.current
    if (!element || element.readyState === 0) return
    element.currentTime = Math.max(0, from)
    end.current = to
    setStretch({ id, end: to })
    void begin()
  }, [begin])
  const again = useCallback(() => { setLoaded(undefined); video.current?.load() }, [])

  const opened = useRef(false)
  const props = useMemo(() => {
    const said: ReactEventHandler<HTMLVideoElement> = event => clock.tell(event.currentTarget.currentTime)
    return {
      ref: video,
      onLoadedMetadata: (event => {
        const element = event.currentTarget
        element.currentTime = Math.min(opened.current ? clock.read() : start, element.duration || 0)
        opened.current = true
        clock.tell(element.currentTime)
        setLoaded({ source: element.getAttribute('src') ?? '', state: 'ready', length: element.duration || 0 })
      }) as ReactEventHandler<HTMLVideoElement>,
      onError: (event => setLoaded({ source: event.currentTarget.getAttribute('src') ?? '', state: 'error', length: 0 })) as ReactEventHandler<HTMLVideoElement>,
      onSeeked: said, onTimeUpdate: said,
      onPlay: () => { setPlaying(true); follow() },
      onPause: () => { setPlaying(false); forget() },
    }
  }, [clock, follow, forget, start])
  return { props, clock, state, playing, stretch, refused, length: state === 'ready' ? loaded!.length : 0, goTo, pause, play, playStretch, again }
}
