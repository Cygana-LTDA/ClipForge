import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { timelineTime } from './productionTimelineApi'
import type { TimelineCrop, TimelineDocument, TimelineKeyframe, TimelineMusic, TimelineScene, TimelineSpan } from './productionTimelineApi'

const fps = 30

function percentage(frame: number, total: number) { return `${100 * frame / total}%` }

function TimelineTracks({ sceneSpans, hasMusic, frame, onSeek }: {
  sceneSpans: TimelineSpan[]; hasMusic: boolean; frame: number; onSeek: (frame: number) => void;
}) {
  const [zoom, setZoom] = useState(1)
  const [viewport, setViewport] = useState({ left: 0, width: 0 })
  const scroller = useRef<HTMLDivElement>(null)
  const ending = sceneSpans.at(-1)
  const total = ending ? ending.startFrame + ending.frameCount : 1
  const visibleStart = viewport.left / (viewport.width * zoom || 1) * total
  const visibleEnd = visibleStart + total / zoom
  const visible = sceneSpans.filter(span => span.startFrame <= visibleEnd + fps
    && span.startFrame + span.frameCount >= visibleStart - fps)

  useEffect(() => {
    const element = scroller.current
    if (!element) return
    const resize = new ResizeObserver(() => setViewport({ left: element.scrollLeft, width: element.clientWidth }))
    resize.observe(element)
    return () => resize.disconnect()
  }, [])

  useEffect(() => {
    const element = scroller.current
    if (!element) return
    const x = frame / total * element.scrollWidth
    if (x < element.scrollLeft || x >= element.scrollLeft + element.clientWidth) element.scrollLeft = x - element.clientWidth / 2
  }, [frame, total, zoom])

  function handleKeys(event: KeyboardEvent<HTMLElement>) {
    const jump = event.key === 'Home' ? 0 : event.key === 'End' ? total - 1
      : event.key === 'ArrowLeft' ? Math.max(0, frame - fps) : event.key === 'ArrowRight' ? Math.min(total - 1, frame + fps) : null
    if (jump !== null) { event.preventDefault(); onSeek(jump) }
  }

  return <div className="timeline-tracks">
    <div className="production-media-heading">
      <label>Zoom temporal<select value={zoom} onChange={event => setZoom(Number(event.target.value))}>
        <option value={1}>Ajustar</option><option value={2}>2×</option><option value={4}>4×</option><option value={8}>8×</option>
      </select></label>
      <span className="timeline-clock" aria-label="Tempo no formato minutos segundos e frames">{timelineTime(frame)} / {timelineTime(total)}</span>
    </div>
    <div className="timeline-track-lanes">
      <ul className="timeline-track-labels"><li>Vídeo</li><li>Narração</li><li>Música</li><li>Legendas</li></ul>
      <div aria-label="Janela de trilhas. Use as setas, Home ou End" className="timeline-scroll" tabIndex={0} ref={scroller}
        onScroll={event => setViewport({ left: event.currentTarget.scrollLeft, width: event.currentTarget.clientWidth })} onKeyDown={handleKeys}>
        <div className="timeline-rails" style={{ width: `${zoom * 100}%` }}>
          <div className="timeline-lane" aria-label="Trilha de vídeo">
            {visible.map(span => <button type="button" key={span.paragraphId} className="timeline-block timeline-block-video"
              style={{ left: percentage(span.startFrame, total), width: percentage(span.frameCount, total) }}
              aria-label={`Ir para ${span.visualTitle} em ${timelineTime(span.startFrame)}`} title={span.visualTitle}
              aria-current={frame >= span.startFrame && frame < span.startFrame + span.frameCount ? 'true' : undefined}
              onClick={() => onSeek(span.startFrame)}>{span.visualTitle}</button>)}
          </div>
          <div className="timeline-lane" aria-label="Trilha de narração">
            {visible.map(span => <span key={span.paragraphId} className="timeline-block timeline-block-voice" aria-hidden="true"
              style={{ left: percentage(span.startFrame, total), width: percentage(span.speechFrameCount, total) }} />)}
          </div>
          <div className="timeline-lane" aria-label="Trilha de música">{hasMusic && <span className="timeline-block timeline-block-music" />}</div>
          <div className="timeline-lane" aria-label="Trilha de legendas">
            {visible.map(span => <span key={span.paragraphId} className="timeline-block timeline-block-caption" aria-hidden="true"
              style={{ left: percentage(span.startFrame, total), width: percentage(span.speechFrameCount, total) }} />)}
          </div>
          <div className="timeline-playhead" style={{ left: percentage(frame, total) }} aria-hidden="true" />
        </div>
      </div>
    </div>
    <label className="timeline-scrub">Posição do cursor
      <input type="range" min={0} max={Math.max(0, total - 1)} value={frame} onChange={event => onSeek(Number(event.target.value))}
        aria-valuetext={timelineTime(frame)} />
    </label>
  </div>
}

type ChangeScene = (settings: TimelineScene) => void
const defaultCrop = { x: 0, y: 0, width: 1, height: 1 }
const cropFields = [['x', 'Posição X do recorte'], ['y', 'Posição Y do recorte'], ['width', 'Largura do recorte'], ['height', 'Altura do recorte']] as const
const keyframeFields = [['frame', 'Frame local', 0, 0, 1], ['x', 'Centro X', 0, 1, .01], ['y', 'Centro Y', 0, 1, .01], ['scale', 'Escala', 1, 3, .01]] as const

function SceneInspector({ scene, span, index, disabled, onChange }: {
  scene: TimelineScene; span: TimelineSpan; index: number; disabled: boolean; onChange: ChangeScene;
}) {
  const crop = scene.crop
  const keyframes = scene.keyframes
  const maximumTransition = Math.min(15, Math.floor((span.frameCount - 1) / 2))

  function updateCrop(field: keyof TimelineCrop, value: number) {
    if (crop) onChange({ ...scene, crop: { ...crop, [field]: value } })
  }
  function updateKeyframe(index: number, field: keyof TimelineKeyframe, value: number) {
    onChange({ ...scene, keyframes: keyframes.map((key, position) => position === index ? { ...key, [field]: value } : key) })
  }
  function addKeyframe() {
    const last = keyframes.at(-1)
    const next = last ? { ...last, frame: Math.min(span.frameCount - 1, last.frame + 30) } : { frame: 0, x: .5, y: .5, scale: 1 }
    onChange({ ...scene, keyframes: [...keyframes, next] })
  }

  return <section className="timeline-inspector" aria-label={`Inspetor da cena ${index + 1}`}>
    <h3>Inspetor · Cena {index + 1}</h3>
    <p className="timeline-selection">{span.visualTitle} · {timelineTime(span.startFrame)} → {timelineTime(span.startFrame + span.frameCount)}</p>
    <a href="#production-assets">Consultar a seleção visual aprovada</a>
    <p lang="en">{span.text}</p>
    <div className="production-form">
      <fieldset disabled={disabled} className="production-media-fields">
        {span.visualKind === 'video' ? <label>Entrada do clipe (ms)<input type="number" step={1} min={0} max={86400000} value={scene.sourceInMilliseconds}
          onChange={event => onChange({ ...scene, sourceInMilliseconds: Number(event.target.value) })} /></label>
          : <label>Movimento da imagem<select value={scene.imageMotion} onChange={event => onChange({ ...scene, imageMotion: event.target.value as TimelineScene['imageMotion'] })}>
            <option value="none">Estático</option><option value="zoom-in">Aproximar</option><option value="zoom-out">Afastar</option>
            <option value="pan-left">Pan para a esquerda</option><option value="pan-right">Pan para a direita</option>
          </select></label>}
        <label>Transição<select value={scene.transition} onChange={event => {
          const dip = event.target.value === 'dip'
          onChange({ ...scene, transition: dip ? 'dip' : 'cut', transitionFrames: dip ? Math.min(5, maximumTransition) : 0 })
        }}><option value="cut">Corte</option><option value="dip" disabled={maximumTransition < 2}>Passagem pelo preto</option></select></label>
        {scene.transition === 'dip' && <label>Duração da transição (frames)<input type="number" min={2} max={maximumTransition} step={1}
          value={scene.transitionFrames} onChange={event => onChange({ ...scene, transitionFrames: Number(event.target.value) })} /></label>}
      </fieldset>
      <details className="production-media-collapse" open={!!crop}>
        <summary>Recorte da origem</summary>
        <fieldset disabled={disabled}>
          <label className="production-media-checkbox"><input type="checkbox" checked={!!crop} onChange={event => onChange({ ...scene, crop: event.target.checked ? defaultCrop : null })} /> Aplicar recorte</label>
          {crop && <div className="timeline-number-grid">{cropFields.map(([field, label]) => <label key={field}>{label}<input type="number"
            min={field === 'width' || field === 'height' ? .05 : 0} max={1} step={.01} value={crop[field]}
            onChange={event => updateCrop(field, Number(event.target.value))} /></label>)}</div>}
        </fieldset>
      </details>
      <details className="production-media-collapse" open={keyframes.length > 0}>
        <summary>Keyframes de enquadramento ({keyframes.length})</summary>
        {keyframes.length > 0 && <p>Os keyframes definem o enquadramento a partir do frame zero. Os centros X e Y vão de 0 a 1.</p>}
        <fieldset disabled={disabled}>
          {keyframes.map((key, position) => <div className="timeline-keyframe" key={position}>
            <strong>Keyframe {position + 1}</strong>
            <div className="timeline-number-grid">{keyframeFields.map(([field, label, minimum, maximum, step]) => <label key={field}>
              {label} · {position + 1}<input type="number" step={step} min={field === 'frame' && position > 0 ? keyframes[position - 1].frame + 1 : minimum}
                max={field === 'frame' ? (keyframes[position + 1]?.frame ?? span.frameCount) - 1 : maximum} value={key[field]}
                readOnly={field === 'frame' && position === 0} onChange={event => updateKeyframe(position, field, Number(event.target.value))} />
            </label>)}</div>
            <button type="button" className="production-button" disabled={position === 0 && keyframes.length > 1}
              onClick={() => onChange({ ...scene, keyframes: keyframes.filter((_, entry) => position !== entry) })}>Remover keyframe {position + 1}</button>
          </div>)}
          <button type="button" className="production-button production-media-fit" disabled={keyframes.length >= 12 || (keyframes.at(-1)?.frame ?? -1) >= span.frameCount - 1}
            onClick={addKeyframe}>Adicionar keyframe</button>
        </fieldset>
      </details>
    </div>
  </section>
}

export default function ProductionTimelineEditor({ document, sceneSpans, musicAssets, frame, onSeek, onEdit, editable }: {
  document: TimelineDocument; sceneSpans: TimelineSpan[]; musicAssets: TimelineMusic[]; frame: number; onSeek: (frame: number) => void;
  onEdit: (document: TimelineDocument) => void; editable: boolean;
}) {
  const [view, setView] = useState<'story' | 'tracks'>('story')
  const selected = Math.max(0, sceneSpans.findIndex(span => frame >= span.startFrame && frame < span.startFrame + span.frameCount))
  const span = sceneSpans[selected]
  const scene = document.scenes[selected]
  if (!span || !scene) return null
  const music = document.music
  const asset = musicAssets.find(entry => entry.id === music?.assetId)

  return <div className="timeline-editor">
    <div className="timeline-sequence">
      <div className="production-actions" role="group" aria-label="Visualização da sequência">
        <button type="button" className="production-button" aria-pressed={view === 'story'} onClick={() => setView('story')}>Roteiro e cenas</button>
        <button type="button" className="production-button" aria-pressed={view === 'tracks'} onClick={() => setView('tracks')}>Trilhas e tempo</button>
      </div>
      {view === 'story' ? <ol className="timeline-story" aria-label="Cenas do roteiro">
        {sceneSpans.map((item, index) => <li key={item.paragraphId}><button type="button" aria-current={selected === index ? 'true' : undefined}
          className="timeline-scene-button" onClick={() => onSeek(item.startFrame)}>
          <span className="timeline-scene-marker">{timelineTime(item.startFrame)}</span>
          <span><strong>Cena {index + 1} · {item.visualTitle}</strong><span lang="en">{item.text}</span></span>
        </button></li>)}
      </ol> : <TimelineTracks sceneSpans={sceneSpans} hasMusic={!!music} frame={frame} onSeek={onSeek} />}
      <div className="production-actions timeline-step">
        <button type="button" className="production-button" disabled={selected === 0} onClick={() => onSeek(sceneSpans[selected - 1].startFrame)}>Cena anterior</button>
        <button type="button" className="production-button" disabled={selected === sceneSpans.length - 1} onClick={() => onSeek(sceneSpans[selected + 1].startFrame)}>Próxima cena</button>
      </div>
    </div>
    <div>
      <SceneInspector key={scene.paragraphId} scene={scene} span={span} index={selected} disabled={!editable} onChange={settings => onEdit({ ...document,
        scenes: document.scenes.map(item => item.paragraphId === settings.paragraphId ? settings : item),
      })} />
      <div className="production-form timeline-score">
        <fieldset disabled={!editable} className="production-media-fields">
          <label>Música da timeline<select value={music?.assetId ?? ''} onChange={event => onEdit({ ...document,
            music: event.target.value ? { assetId: event.target.value, volume: music?.volume ?? .15 } : null,
          })}><option value="">Sem música</option>{musicAssets.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
          {music && <label>Ganho da música<input type="number" step={.01} min={.01} max={.35} value={music.volume}
            onChange={event => onEdit({ ...document, music: { ...music, volume: Number(event.target.value) } })} /></label>}
        </fieldset>
        {asset && <p className="production-media-metadata">{asset.creator} · {asset.license}</p>}
      </div>
    </div>
  </div>
}
