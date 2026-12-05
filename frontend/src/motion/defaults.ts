import type { Asset, Carousel, Composition, Key, Layer, Scene } from './types'

export function newLayer(kind: Layer['kind'], duration: number, asset?: Asset): Layer {
  return {
    id: crypto.randomUUID(), name: asset?.name.slice(0, 80) ?? (kind === 'text' ? 'Texto' : 'Forma'), kind,
    startFrame: 0, endFrame: kind === 'video' && asset ? Math.min(duration, asset.durationFrames) : duration,
    width: kind === 'text' ? 850 : 600, height: kind === 'text' ? 240 : 640, fill: kind === 'text' ? '#ffffff' : '#2846e8',
    radius: kind === 'text' ? 0 : 42, fontSize: 88, text: kind === 'text' ? 'Edite seu texto' : undefined,
    assetId: asset?.id, sourceStartFrame: 0,
    keys: [{ frame: 0, x: 110, y: 440, scale: 1, opacity: 1, easing: 'linear' }],
  }
}

export type ScenePreset = 'blank' | 'title' | 'highlight'

export function newScene(name: string, durationFrames: number, preset: ScenePreset = 'blank'): Scene {
  const scene: Scene = {
    id: crypto.randomUUID(), name, durationFrames, background: '#11182b', layers: [],
    transition: 'cut', transitionFrames: 0,
  }
  const enter = (layer: Layer, x: number, y: number): Key[] => durationFrames > 1
    ? [{ ...layer.keys[0], x, y: y + 90, opacity: 0 },
      { ...layer.keys[0], frame: Math.min(16, durationFrames - 1), x, y, easing: 'ease-out' }]
    : [{ ...layer.keys[0], x, y }]
  if (preset === 'title') {
    const title = newLayer('text', durationFrames)
    scene.layers = [{ ...title, name: 'Título', text: 'Cada ideia\ntem movimento', fontSize: 104, height: 300, keys: enter(title, 110, 675) }]
  } else if (preset === 'highlight') {
    const shape = newLayer('shape', durationFrames)
    const message = newLayer('text', durationFrames)
    scene.background = '#171229'
    scene.layers = [
      { ...shape, name: 'Cartão', width: 860, height: 460, radius: 64, keys: enter(shape, 110, 690) },
      { ...message, name: 'Texto do cartão', width: 700, height: 250, text: 'Destaque a ideia\nprincipal aqui',
        fontSize: 76, keys: enter(message, 190, 804) },
    ]
  }
  return scene
}

export const blankComposition = (): Carousel => ({
  contract: 'clipforge.motion-document', version: 2, durationFrames: 180, background: '#11182b', layers: [],
  scenes: [newScene('Cena 1', 180)],
})

export function exampleComposition(): Carousel {
  return {
    ...blankComposition(), scenes: [
      newScene('Abertura', 90, 'title'),
      { ...newScene('Destaque', 90, 'highlight'), transition: 'slide', transitionFrames: 14 },
    ],
  }
}

export function upgradeComposition(document: Composition): Carousel {
  if (document.version === 2) return document
  return {
    ...document, version: 2, layers: [],
    scenes: [{ ...newScene('Cena 1', document.durationFrames), background: document.background, layers: document.layers }],
  }
}

export function arrangeScenes(document: Carousel, scenes: Scene[]): Carousel {
  const durationFrames = scenes.reduce((total, scene) => total + scene.durationFrames, 0)
  let audio = document.audio
  // Shrinking the timeline never moves the track earlier than the user's placement.
  if (audio && audio.startFrame >= durationFrames) audio = undefined
  if (audio && audio.endFrame > durationFrames) {
    const length = durationFrames - audio.startFrame
    const fadeInFrames = Math.min(audio.fadeInFrames, length)
    audio = { ...audio, endFrame: durationFrames, fadeInFrames,
      fadeOutFrames: Math.min(audio.fadeOutFrames, length - fadeInFrames) }
  }
  return { ...document, scenes, durationFrames, audio }
}
