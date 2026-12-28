/** How the 16:9 window treats the person in the horizontal (docs/index.html#pessoa-deitada). Distances are fractions of the window. */
export type PersonFraming = {
  size: number; amount?: number; slack?: number; speed?: number; headroom: number; lookRoom: number; facing?: 'left' | 'right'
}

/** Closeness in words. None is marked for the user: it is the look of the shot. */
export const closeness = [
  { size: 1, name: 'Plano mais aberto que cabe' }, { size: .75, name: 'Um pouco mais perto' },
  { size: .5, name: 'Perto' }, { size: .3, name: 'Bem perto' },
]

/** The fields the API has a starting point for. `scale` is how many units of the form make one of the API, and `moving` marks what a
 * still camera does not use. The numbers are the API's: `formats.personFraming` of the capabilities. */
const cameraFields = [
  { name: 'amount', label: 'Quanto seguir a pessoa (%)', says: 'seguir', unit: '%', scale: 100, moving: true },
  { name: 'slack', label: 'Folga antes de a câmera andar (% da tela)', says: 'folga de', unit: '%', scale: 100, moving: true },
  { name: 'speed', label: 'Velocidade máxima (telas por segundo)', says: 'até', unit: ' tela por segundo', scale: 1, moving: true },
  { name: 'headroom', label: 'Espaço acima da cabeça (% da tela)', says: 'espaço acima da cabeça de', unit: '%', scale: 100, moving: false },
  { name: 'lookRoom', label: 'Espaço para onde ela anda ou olha (% da tela)', says: 'espaço para onde ela anda ou olha de', unit: '%', scale: 100, moving: false },
] as const

/** `formats.personFraming` of the capabilities, in the units of the API. The size has no starting point: it is the look of the shot. */
export type PersonFramingLimits = Record<typeof cameraFields[number]['name'], { default: number; min: number; max: number }> &
  { size: { min: number; max: number } }

/** The fields with their numbers, in the units of the form. */
export const personFields = (limits: PersonFramingLimits) => cameraFields.map(field => {
  // 0.29 × 100 is 28.999999999999996, and the form would show it.
  const shown = (value: number) => Number((value * field.scale).toFixed(4))
  const { default: initial, min, max } = limits[field.name]
  return { ...field, initial: shown(initial), min: shown(min), max: shown(max) }
})

const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 })
const sides = { left: 'olhando para a esquerda', right: 'olhando para a direita' }

export function describeCamera(framing: Omit<PersonFraming, 'size'>) {
  const parts = cameraFields.filter(field => !field.moving || framing.amount)
    .map(({ name, says, unit, scale }) => `${says} ${number.format((framing[name] ?? 0) * scale)}${unit}`)
  return [...(framing.amount ? [] : ['câmera parada']), ...parts, ...(framing.facing ? [sides[framing.facing]] : [])].join(' · ')
}

/** What the form asks. Every value on the screen is sent, so what the user reads is what the API uses. */
export function readPersonFraming(data: FormData): PersonFraming {
  const facing = data.get('facing')
  const value = (name: string) => {
    const field = cameraFields.find(item => item.name === name)!
    return Number(data.get(name)) / field.scale
  }
  return {
    // The API takes a camera that moves only together with followPerson.
    size: Number(data.get('personSize')), ...(data.has('followPerson') && { amount: value('amount'), slack: value('slack'), speed: value('speed') }),
    headroom: value('headroom'), lookRoom: value('lookRoom'),
    ...((facing === 'left' || facing === 'right') && { facing }),
  }
}

/** Above this the picture may look soft on the screen it is watched on. */
const soft = 2
export const describeEnlargement = (times: number) => `A imagem é ampliada ${number.format(times)} ${times < 2 ? 'vez' : 'vezes'}.` +
  (times > soft ? ' Confira a nitidez no tamanho em que o vídeo será visto.' : '')
