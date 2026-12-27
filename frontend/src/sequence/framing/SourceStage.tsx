import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent, ReactNode, RefObject } from 'react'
import { API } from '../../shared/projectMedia'
import type { PicturePoint } from './sequenceFraming'

export type Picture = { width: number; height: number }
/** What is on screen: the video or, when the browser cannot open the file, the still made by the server. */
export type StageMedia = HTMLVideoElement | HTMLImageElement

const between = (value: number) => Math.min(1, Math.max(0, value))

/**
 * One frame of the original with a gesture over it (docs/index.html#seguir-pessoa). Positions are fractions of the picture, so
 * the size on screen never matters. Everything a gesture does is also in number fields next to it.
 */
export default function SourceStage({ projectId, seconds, label, video, playing = false, onPicture, onShown, onPlaying, onFrame, onDrag, onNudge, children }: {
  projectId: string; seconds: number; label: string
  video?: RefObject<HTMLVideoElement | null>
  playing?: boolean
  onPicture?: (picture: Picture | null) => void; onShown?: (media: StageMedia) => void; onPlaying?: (playing: boolean) => void
  /** Whether the still of the server replaced the video: it cannot play. */
  onFrame?: (still: boolean) => void
  /** `first` is where the gesture began. It is called on press, on every move and on release. */
  onDrag: (phase: 'start' | 'move' | 'end', at: PicturePoint, first: PicturePoint) => void
  onNudge?: (x: number, y: number) => void
  children?: ReactNode
}) {
  const own = useRef<HTMLVideoElement>(null)
  const player = video ?? own
  const first = useRef<{ pointer: number; at: PicturePoint } | null>(null)
  const [still, setStill] = useState(false)
  const [failed, setFailed] = useState(false)
  const [address, setAddress] = useState('')

  useEffect(() => {
    if (playing || still || !player.current) return
    // Half a millisecond past the boundary, so rounding never shows the previous frame.
    player.current.currentTime = seconds + .0005
  }, [player, playing, seconds, still])
  useEffect(() => {
    if (!still) return
    // Each still is a decode on the server: wait for the slider to rest.
    const timer = window.setTimeout(() => setAddress(`${API}/projects/${projectId}/source-frame?seconds=${seconds.toFixed(4)}`), address ? 200 : 0)
    return () => window.clearTimeout(timer)
  }, [address, projectId, seconds, still])

  function at(event: PointerEvent<HTMLElement>): PicturePoint {
    const area = event.currentTarget.getBoundingClientRect()
    return { x: between((event.clientX - area.left) / area.width), y: between((event.clientY - area.top) / area.height) }
  }
  function press(event: PointerEvent<HTMLElement>) {
    if (event.button !== 0 || first.current) return
    event.currentTarget.setPointerCapture(event.pointerId)
    first.current = { pointer: event.pointerId, at: at(event) }
    onDrag('start', first.current.at, first.current.at)
  }
  function follow(event: PointerEvent<HTMLElement>, phase: 'move' | 'end') {
    if (first.current?.pointer !== event.pointerId) return
    onDrag(phase, at(event), first.current.at)
    if (phase === 'end') first.current = null
  }
  function nudge(event: KeyboardEvent) {
    const step = event.shiftKey ? .05 : .01
    const move = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key]
    if (!move || !onNudge) return
    event.preventDefault()
    onNudge(move[0], move[1])
  }

  return <>
    <div className="source-stage" role="group" aria-label={label} tabIndex={onNudge ? 0 : undefined} onKeyDown={nudge}
      onPointerDown={press} onPointerMove={event => follow(event, 'move')} onPointerUp={event => follow(event, 'end')}
      onPointerCancel={() => { first.current = null }}>
      {still ? address && <img src={address} alt="" draggable={false} onError={() => { setFailed(true); onPicture?.(null) }} onLoad={event => {
        const image = event.currentTarget
        setFailed(false)
        onPicture?.({ width: image.naturalWidth, height: image.naturalHeight })
        onShown?.(image)
      }} /> : <video ref={player} src={`${API}/projects/${projectId}/video`} preload="auto" playsInline muted
        onLoadedMetadata={event => {
          const media = event.currentTarget
          // A file whose picture this browser cannot decode still loads its sound, with no size.
          if (!media.videoWidth) { setStill(true); onFrame?.(true); return }
          media.currentTime = seconds + .0005
          onPicture?.({ width: media.videoWidth, height: media.videoHeight })
        }}
        onSeeked={event => onShown?.(event.currentTarget)} onLoadedData={event => onShown?.(event.currentTarget)}
        onPlay={() => onPlaying?.(true)} onPause={() => onPlaying?.(false)} onError={() => { setStill(true); onFrame?.(true) }} />}
      {children}
    </div>
    {failed && <p role="alert">Não foi possível mostrar o vídeo original neste ponto. Preencha os campos e confira na prévia da revisão.</p>}
  </>
}
