import type { Asset, Carousel, Composition, Key, Layer, Scene } from './types'

export type FrameFormat = '9:16' | '4:5' | '1:1'
export const FRAME_FORMATS: { value: FrameFormat; label: string; width: number; height: number }[] = [
  { value: '9:16', label: 'Vertical 9:16 (1080 × 1920)', width: 1080, height: 1920 },
  { value: '4:5', label: 'Feed 4:5 (1080 × 1350)', width: 1080, height: 1350 },
  { value: '1:1', label: 'Quadrado 1:1 (1080 × 1080)', width: 1080, height: 1080 },
]

export function formatOf(document: Composition): FrameFormat {
  return FRAME_FORMATS.find(item => item.width === (document.width ?? 1080) && item.height === (document.height ?? 1920))?.value ?? '9:16'
}

// 9:16 is written without width/height, exactly like documents saved before the field existed.
export function withFormat<T extends Composition>(document: T, format: FrameFormat): T {
  const rest = { ...document }
  delete rest.width
  delete rest.height
  const size = FRAME_FORMATS.find(item => item.value === format)!
  return format === '9:16' ? rest : { ...rest, width: size.width, height: size.height }
}

const LAYER_NAMES: Record<Layer['kind'], string> = { text: 'Texto', pill: 'Pílula', shape: 'Forma', image: 'Imagem', video: 'Vídeo' }

export function newLayer(kind: Layer['kind'], duration: number, asset?: Asset): Layer {
  const typed = kind === 'text' || kind === 'pill'
  const layer: Layer = {
    id: crypto.randomUUID(), name: asset?.name.slice(0, 80) ?? LAYER_NAMES[kind], kind,
    startFrame: 0, endFrame: kind === 'video' && asset ? Math.min(duration, asset.durationFrames) : duration,
    width: typed ? 850 : 600, height: kind === 'text' ? 240 : kind === 'pill' ? 200 : 640,
    fill: kind === 'text' ? '#ffffff' : '#2846e8',
    radius: kind === 'text' ? 0 : kind === 'pill' ? 540 : 42, fontSize: 88,
    text: kind === 'text' ? 'Edite seu texto' : kind === 'pill' ? 'DESTAQUE' : undefined,
    assetId: asset?.id, sourceStartFrame: 0,
    keys: [{ frame: 0, x: 110, y: 440, scale: 1, opacity: 1, easing: 'linear' }],
  }
  // A pill starts centered on its own box, so a scale entrance pops from the middle.
  return kind === 'pill' ? { ...layer, align: 'center', color: '#ffffff', anchorX: 0.5, anchorY: 0.5 } : layer
}

export type ScenePreset = 'blank' | 'title' | 'highlight'

export function newScene(name: string, durationFrames: number, preset: ScenePreset = 'blank', frameHeight = 1920): Scene {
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
    scene.layers = [{ ...title, name: 'Título', text: 'Cada ideia\ntem movimento', fontSize: 104, height: 300,
      keys: enter(title, 110, Math.round((frameHeight - 570) / 2)) }]
  } else if (preset === 'highlight') {
    const shape = newLayer('shape', durationFrames)
    const message = newLayer('text', durationFrames)
    scene.background = '#171229'
    const top = Math.round((frameHeight - 540) / 2)
    scene.layers = [
      { ...shape, name: 'Cartão', width: 860, height: 460, radius: 64, keys: enter(shape, 110, top) },
      { ...message, name: 'Texto do cartão', width: 700, height: 250, text: 'Destaque a ideia\nprincipal aqui',
        fontSize: 76, keys: enter(message, 190, top + 114) },
    ]
  }
  return scene
}

// Every new document asks for faithful colors in the MP4. An opened one keeps what it has: the editor never adds the field.
export const blankComposition = (format: FrameFormat = '9:16'): Carousel => withFormat({
  contract: 'clipforge.motion-document', version: 2, durationFrames: 180, background: '#11182b', layers: [],
  color: 'bt709', scenes: [newScene('Cena 1', 180)],
}, format)

export function exampleComposition(format: FrameFormat = '9:16'): Carousel {
  const height = FRAME_FORMATS.find(item => item.value === format)!.height
  return {
    ...blankComposition(format), scenes: [
      newScene('Abertura', 90, 'title', height),
      { ...newScene('Destaque', 90, 'highlight', height), transition: 'slide', transitionFrames: 14 },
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
