import { useState } from 'react'
import { FPS } from '../../../carousel/canvas.mjs'
import NumberField from './NumberField'
import { newScene } from './defaults'
import type { ScenePreset } from './defaults'
import type { Carousel, Scene, Transition } from './types'

const transitions: Record<Transition, string> = { cut: 'Corte direto', fade: 'Dissolver', slide: 'Deslizar' }

export default function MotionScenes({ document, scene, select, onChange }: {
  document: Carousel; scene: Scene; select: (id: string) => void; onChange: (scenes: Scene[], selectedId: string) => void
}) {
  const [preset, setPreset] = useState<ScenePreset>('title')
  const { scenes, durationFrames } = document
  const index = scenes.findIndex(item => item.id === scene.id)
  const remaining = 900 - durationFrames
  const minDuration = Math.max(1, ...scene.layers.map(layer => layer.startFrame + (layer.keys.at(-1)?.frame ?? 0) + 1))

  function edit(fields: Partial<Scene>) {
    onChange(scenes.map(item => item.id === scene.id ? { ...item, ...fields } : item), scene.id)
  }

  function move(offset: number) {
    if (!scenes[index + offset]) return
    const next = [...scenes]
    next.splice(index, 1)
    next.splice(index + offset, 0, scene)
    onChange(next, scene.id)
  }

  function append(created: Scene) {
    if (scenes.length >= 12 || created.durationFrames > remaining) return
    onChange([...scenes.slice(0, index + 1), created, ...scenes.slice(index + 1)], created.id)
  }

  return <section className="motion-scenes" aria-labelledby="motion-scenes-title">
    <h2 id="motion-scenes-title">Cenas</h2>
    <ol className="motion-scenes-list">
      {scenes.map(item => <li key={item.id}><button type="button" aria-pressed={item.id === scene.id} onClick={() => select(item.id)}>
        <span>{item.name}</span><small>{(item.durationFrames / FPS).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} s</small>
      </button></li>)}
    </ol>
    <div className="motion-actions">
      <button type="button" disabled={index <= 0} onClick={() => move(-1)}>Mover antes</button>
      <button type="button" disabled={index >= scenes.length - 1} onClick={() => move(1)}>Mover depois</button>
      <button type="button" disabled={scenes.length >= 12 || remaining < scene.durationFrames} onClick={() => append({
        ...scene, id: crypto.randomUUID(), name: scene.name.slice(0, 74) + ' cópia',
        layers: scene.layers.map(layer => ({ ...layer, id: crypto.randomUUID() })),
      })}>Duplicar cena</button>
      <button type="button" disabled={scenes.length <= 1} onClick={() => onChange(
        scenes.filter(item => item.id !== scene.id), scenes[index - 1]?.id ?? scenes[index + 1].id,
      )}>Excluir cena</button>
    </div>
    <div className="motion-scene-settings">
      <label>Nome da cena<input value={scene.name} maxLength={80} onChange={event => edit({ name: event.target.value })} /></label>
      <NumberField label="Duração da cena (quadros)" value={scene.durationFrames} min={minDuration} max={scene.durationFrames + remaining} onChange={value => edit({
        durationFrames: value,
        layers: scene.layers.map(layer => ({ ...layer, endFrame: Math.min(layer.endFrame, value) })),
        transition: value === 1 ? 'cut' : scene.transition,
        transitionFrames: value === 1 ? 0 : Math.min(scene.transitionFrames, value),
      })} />
      <label>Fundo da cena<input type="color" value={scene.background} onChange={event => edit({ background: event.target.value })} /></label>
      <label>Transição de entrada<select value={scene.transition} onChange={event => {
        const transition = event.target.value as Transition
        edit({ transition, transitionFrames: transition === 'cut' ? 0 : Math.min(12, scene.durationFrames) })
      }}>
        <option value="cut">{transitions.cut}</option>
        <option value="fade" disabled={scene.durationFrames < 2}>{transitions.fade}</option>
        <option value="slide" disabled={scene.durationFrames < 2}>{transitions.slide}</option>
      </select></label>
      {scene.transition !== 'cut' && <NumberField label="Duração da transição (quadros)" value={scene.transitionFrames} min={2}
        max={Math.min(30, scene.durationFrames)} onChange={transitionFrames => edit({ transitionFrames })} />}
    </div>
    <div className="motion-scene-create">
      <label>Modelo para nova cena<select value={preset} onChange={event => setPreset(event.target.value as ScenePreset)}>
        <option value="blank">Vazia</option><option value="title">Título animado</option><option value="highlight">Cartão de destaque</option>
      </select></label>
      <button type="button" className="motion-primary" disabled={scenes.length >= 12 || remaining < 1}
        onClick={() => append(newScene('Cena ' + (scenes.length + 1), Math.min(90, remaining), preset, document.height ?? 1920))}>Adicionar cena</button>
    </div>
  </section>
}
