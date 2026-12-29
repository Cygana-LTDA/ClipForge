import { curveNames } from '../../shared/sequenceCurves'

const names: Record<string, string> = {
  x: 'Lugar na horizontal', y: 'Lugar na vertical', scaleX: 'Largura', scaleY: 'Altura', anchorX: 'Eixo do giro na horizontal', anchorY: 'Eixo do giro na vertical',
  rotation: 'Giro', opacity: 'Opacidade', brightness: 'Brilho', contrast: 'Contraste', saturation: 'Saturação', gain: 'Volume', pan: 'Lado do som', ...curveNames,
  sans: 'Sem serifa', serif: 'Serifada', mono: 'Largura fixa', dialogue: 'Fala: volume normal', background: 'Fundo: bem mais baixo (−18 dB)',
}
export const units: Record<string, string> = { factor: '1 é o normal', deg: 'graus', offset: '0 é o normal', balance: '−1 é a esquerda, 1 é a direita', px: 'pontos da tela' }
export const nameOf = (value: string) => names[value] ?? value
export const namedOptions = (values: string[]) => values.map(value => <option key={value} value={value}>{nameOf(value)}</option>)
