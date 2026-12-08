import { useEffect, useMemo, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import { API } from './api'
import { AUDIO_RATE, FPS, activeSceneAt, audioPlan, audioVolumeAt, frameSize, loadFonts, loadMedia, paintFrame, transformAt, usedFonts } from './canvas.mjs'
import type { Asset, Composition, Layer, Transform } from './types'

type Props = {
  projectId: string; composition: Composition; assets: Asset[]; frame: number
  selected?: Layer; sceneId?: string; onMove: (value: Partial<Transform>) => void; playing: boolean
}

export default function MotionPreview({ projectId, composition, assets, frame, selected, sceneId, onMove, playing }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const audioElement = useRef<HTMLAudioElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const chain = useRef(Promise.resolve())
  const drag = useRef<{ pointerId: number; x: number; y: number; from: Transform; mode: 'move' | 'resize' } | null>(null)
  const [media, setMedia] = useState(new Map<string, HTMLImageElement | HTMLVideoElement>())
  const [fontsReady, setFontsReady] = useState(0)
  const [error, setError] = useState('')
  const { width: WIDTH, height: HEIGHT } = frameSize(composition)
  // The preview canvas keeps the document proportion at a third of its export width.
  const previewWidth = 360
  const previewHeight = Math.round(previewWidth * HEIGHT / WIDTH)
  const fontKey = usedFonts(composition).join('|')
  const [audioError, setAudioError] = useState('')
  const audioId = composition.audio?.assetId
  const mediaPath = API + '/motion/projects/' + projectId + '/assets/'
  const assetKey = assets.filter(asset => asset.kind !== 'audio').map(asset => asset.id + '/' + asset.kind).join(',')
  const sources = useMemo(() => assetKey ? assetKey.split(',').map(source => source.split('/')) : [], [assetKey])

  useEffect(() => {
    let active = true
    void Promise.allSettled(sources.map(async ([id, kind]) =>
      [id, await loadMedia(kind, API + '/motion/projects/' + projectId + '/assets/' + id)] as const,
    )).then(results => {
      if (!active) return
      const loaded = results.flatMap(result => result.status === 'fulfilled' ? [result.value] : [])
      setMedia(new Map(loaded))
      setError(loaded.length < results.length ? 'Um ou mais arquivos visuais não abriram na prévia.' : '')
    })
    return () => { active = false }
  }, [projectId, sources])

  useEffect(() => {
    if (!fontKey) return
    let active = true
    // Brand fonts come from the local API (the same files the export embeds). Repaint once they load.
    void loadFonts(fontKey.split('|').map(family => ({ family, source: API + '/motion/fonts/' + encodeURIComponent(family) })))
      .then(() => { if (active) setFontsReady(value => value + 1) })
      .catch(() => { if (active) setError('Uma fonte do kit não abriu na prévia.') })
    return () => { active = false }
  }, [fontKey])

  useEffect(() => {
    let active = true
    // Seeking an HTML video is asynchronous. Serialize paints and skip outdated requests.
    chain.current = chain.current.then(async () => {
      if (!active || !canvas.current) return
      await paintFrame(canvas.current, composition, frame, media)
    }).catch(() => { if (active) setError('Não foi possível mostrar o quadro.') })
    return () => { active = false }
  }, [composition, frame, media, fontsReady, previewHeight])

  const track = useMemo(() => audioPlan(composition), [composition])
  useEffect(() => {
    const media = audioElement.current
    if (!media || !track) return
    const sample = frame * AUDIO_RATE / FPS
    if (!playing || sample < track.start || sample >= track.start + track.length) {
      if (!media.paused) media.pause()
      return
    }
    const time = (track.source + sample - track.start) / AUDIO_RATE
    media.volume = audioVolumeAt(track, sample)
    if (media.paused || Math.abs(media.currentTime - time) > 0.12) media.currentTime = time
    if (media.paused) void media.play().catch(error => {
      if (error.name !== 'AbortError') setAudioError('Não foi possível reproduzir a trilha na prévia.')
    })
  }, [audioId, frame, playing, track])

  const active = activeSceneAt(composition, frame)
  const relative = active ? active.relative : frame
  const visibleScene = !active || (active.scene.id === sceneId && active.relative >= active.scene.transitionFrames)
  const position = selected && !playing && visibleScene && relative >= selected.startFrame && relative < selected.endFrame
    ? transformAt(selected.keys, relative - selected.startFrame) : undefined
  // Scaled box on the frame. The anchor is the fixed point of the scale, as in the painter.
  const box = position && selected && {
    left: position.x + (selected.anchorX ?? 0) * selected.width * (1 - position.scale),
    top: position.y + (selected.anchorY ?? 0) * selected.height * (1 - position.scale),
    width: selected.width * position.scale,
    height: selected.height * position.scale,
  }

  function begin(event: PointerEvent<HTMLButtonElement>, mode: 'move' | 'resize') {
    if (!position) return
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, from: position, mode }
  }

  function move(event: PointerEvent<HTMLButtonElement>) {
    const gesture = drag.current
    const bounds = stage.current?.getBoundingClientRect()
    if (!gesture || gesture.pointerId !== event.pointerId || !bounds || !selected) return
    const dx = (event.clientX - gesture.x) * WIDTH / bounds.width
    const dy = (event.clientY - gesture.y) * HEIGHT / bounds.height
    if (gesture.mode === 'resize') {
      // The handle moves (1 - anchor) of the size change; a centered anchor grows both ways.
      const horizontal = dx / (selected.width * Math.max(0.5, 1 - (selected.anchorX ?? 0)))
      const vertical = dy / (selected.height * Math.max(0.5, 1 - (selected.anchorY ?? 0)))
      const delta = Math.abs(horizontal) >= Math.abs(vertical) ? horizontal : vertical
      onMove({ scale: Number(Math.max(0.05, Math.min(4, gesture.from.scale + delta)).toFixed(2)) })
      return
    }
    onMove({
      x: Math.round(Math.max(-2160, Math.min(3240, gesture.from.x + dx))),
      y: Math.round(Math.max(-3840, Math.min(5760, gesture.from.y + dy))),
    })
  }

  return <div className="motion-preview">
    {audioId && <audio key={audioId} ref={audioElement} preload="auto" src={mediaPath + audioId}
      onCanPlay={() => setAudioError('')} onError={() => setAudioError('A trilha não abriu na prévia.')} />}
    <div className="motion-stage" ref={stage} style={{ aspectRatio: WIDTH + ' / ' + HEIGHT }}>
      <canvas aria-label={'Prévia da composição em ' + WIDTH + ' × ' + HEIGHT} width={previewWidth} height={previewHeight} ref={canvas} />
      {box && selected && <>
        <button type="button" className="motion-selection" aria-label={'Arrastar ' + selected.name}
          style={{ left: box.left / WIDTH * 100 + '%', top: box.top / HEIGHT * 100 + '%',
            width: box.width / WIDTH * 100 + '%', height: box.height / HEIGHT * 100 + '%' }}
          onPointerDown={event => begin(event, 'move')} onPointerMove={move} onLostPointerCapture={() => { drag.current = null }} />
        <button type="button" className="motion-resize" aria-label={'Redimensionar ' + selected.name}
          style={{ left: (box.left + box.width) / WIDTH * 100 + '%', top: (box.top + box.height) / HEIGHT * 100 + '%' }}
          onPointerDown={event => begin(event, 'resize')} onPointerMove={move} onLostPointerCapture={() => { drag.current = null }} />
      </>}
    </div>
    {(error || audioError) && <p role="alert" className="motion-error">{error || audioError}</p>}
  </div>
}
