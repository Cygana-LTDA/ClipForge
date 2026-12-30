import type { RequestError } from '../shared/projectMedia'
import { controlName, curveChoices, effectNames, layerTitle, written } from './sequenceColor.ts'
import type { ColorLayer, EffectName, Grade, MeshPoint } from './sequenceColor'
import { maskControlNames, maskScale, partTitle } from './sequenceColorMask.ts'

/**
 * Why the server refused, in the words of the screen (docs/index.html#cor-recusas). Its message speaks to who writes the document by hand and names fields that
 * nobody finds in the area. Beside it come a code and the data, and the sentence is made here, with the names that the controls have on the screen.
 */
type Refusal = NonNullable<RequestError['refusal']>
/** An error of a request, or the reason that came inside an answer. */
export type Said = { message: string; refusal?: Refusal }
type About = { values: Record<string, string | number | boolean>
  /** A control, a curve or a control of the mask, as the screen calls it. */
  name: (key: string) => string
  /** A number of the document in the scale and with the comma of the screen. */
  number: (key: string) => string }

const untick = 'desmarque «Partir da imagem original», em «Nome, força e jeito de juntar»'
const axis = (control: string, letter: unknown) => (letter ? `, em «${curveChoices[control]?.[letter as 'x' | 'y'] ?? letter}»` : '')
const choices: Record<string, string> = {
  transfer: 'escolha em «Tipo de HDR» como a gravação foi feita.', profile: 'escolha em «Câmera e perfil» como a gravação foi feita.',
  table: 'escolha qual arquivo de cor usar.', role: 'diga em «Para que o arquivo serve» se ele converte a gravação ou dá um estilo.',
}

/** After the name of the layer and of the part of the mask, when there is one. */
const sentences: Record<string, (about: About) => string> = {
  'request-field': ({ values }) => String(values.sentence),
  'out-of-range': ({ values: { control, axis: letter, unit }, name, number }) => (control === 'points' ? 'um canto da janela está longe demais da imagem. Traga-o para perto dela.'
    : `${name(String(control))}${axis(String(control), letter)}: use um valor entre ${number('min')} e ${number('max')}${unit === '%' ? '%' : ''}.`),
  'curve-passes': ({ values, name, number }) => `${name(String(values.control))}: entre dois pontos no tempo, o valor passa do limite, que vai de ${number('min')} a ${number('max')}${values.unit === '%' ? '%' : ''}. Use uma passagem que não passe do ponto, ou afaste os valores do limite.`,
  'still-and-moving': ({ values, name }) => `${name(String(values.control))} está parado e animado ao mesmo tempo. Deixe só um dos dois.`,
  'keys-count': ({ values, name, number }) => `${name(String(values.control))}: use até ${number('max')} pontos no tempo.`,
  'keys-place': ({ values, name }) => `${name(String(values.control))}: os pontos no tempo precisam ficar dentro do trecho, um só em cada quadro.`,
  'too-many-layers': ({ number }) => `uma cor tem até ${number('max')} ajustes. Tire um antes de pôr outro.`,
  'layer-missing': () => 'esse ajuste não está mais nesta cor.',
  'option-missing': ({ values }) => choices[String(values.control)] ?? 'falta escolher uma opção deste ajuste.',
  'conversion-moves': () => 'a conversão da gravação não muda com o tempo. Deixe-a parada e mude um ajuste depois dela.',
  'conversion-on-whole': () => 'converter a gravação é por trecho. Na cor do vídeo inteiro, use só ajustes, estilos e arquivos de cor que dão um estilo.',
  'curve-points': ({ values, name, number }) => `${name(String(values.control))}: use de ${number('min')} a ${number('max')} pontos.`,
  'curve-ends': ({ values, name }) => `${name(String(values.control))}: o começo e o fim são a mesma cor. Ponha o ponto no começo.`,
  'curve-gap': ({ values, name, number }) => `${name(String(values.control))}: os pontos vão da esquerda para a direita, com pelo menos ${number('gap')} entre um e outro${values.around ? ', também na volta do círculo' : ''}.`,
  'hue-folds': ({ values, name }) => `${name(String(values.control))}: a curva desce tão depressa que uma cor passaria por cima da outra. Diminua o deslocamento ou afaste os pontos.`,
  'mesh-folds': () => 'uma cor passaria por cima da outra na malha. Recue o ponto em vermelho, ou leve os vizinhos junto.',
  'classic-sepia': () => 'o tipo «Clássico» não deixa mudar a cor nem a quantidade. Zere «Qual cor» e «Quantidade», ou troque o tipo para «Suave».',
  'log-formula': ({ values }) => `${values.profile} não tem fórmula publicada pelo fabricante. Importe o arquivo de cor (LUT) que ele oferece e escolha «Converte a gravação».`,
  'lut-missing': () => 'o arquivo de cor não está neste computador. Importe o arquivo de novo.',
  'lut-license': () => 'a cor usa um arquivo feito por outra pessoa. Confira se a licença dele deixa repassar e marque a confirmação.',
  'log-under-mask': () => 'a gravação ainda não foi convertida (Log), e o primeiro ajuste vale só numa parte da imagem. Suba a conversão para antes dele.',
  'mask-parts': ({ number }) => `escolha de 1 a ${number('max')} partes da imagem.`,
  'mask-starts': () => 'a primeira parte só pode somar. Para o contrário dela, marque «Só esta parte pelo avesso».',
  'mask-points': ({ number }) => `a janela precisa de ${number('min')} a ${number('max')} pontos.`,
  'mask-order': ({ values, name }) => `${name(String(values.from))} precisa ser menor ou igual a ${name(String(values.to))}.`,
  'mask-hue': ({ name }) => `${name('hueStart')} e ${name('hueEnd')} são a mesma cor. Abra a faixa, ou use de 0 a 360 para aceitar todas.`,
  'mask-on-whole': () => 'mudar só uma parte da imagem é por trecho, porque o lugar é outro em cada um. Na cor do vídeo inteiro, tire a parte escolhida.',
  'mask-moves': ({ number }) => `as janelas em movimento somam até ${number('minutes')} minutos por trecho, e aqui somam ${number('seconds')} s. Divida o trecho.`,
  'person-missing': () => 'um ajuste vale só na pessoa, e ela ainda não foi recortada neste trecho. Use «Recortar a pessoa», em «Só uma parte da imagem», e tente de novo.',
  'old-controls': () => 'este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Escolha o trecho e use «Passar para o ajuste novo».',
  'reference-unconverted': ({ values }) => `${values.reason} Falta converter para cor comum. Abra esse trecho em «Cor», no projeto dele, converta e escolha aqui a versão nova.${values.guess ? ' Se a câmera não gravou assim, marque «Quem gravou disse que não é Log».' : ''}`,
}

/** The name of the layer goes inside these. Without the layer they still read well. */
const aboutLayer: Record<string, (title: string, about: About, grade: Grade, layer?: ColorLayer) => string> = {
  'conversion-late': title => `${title} converte a gravação e precisa vir antes dos outros ajustes. Suba esse ajuste.`,
  'conversion-takes': (title, { values }, _, layer) => (layer?.type === 'lut' ? `${title} é um arquivo que converte a gravação: vale na imagem toda, por inteiro. Não aceita outro jeito de juntar, «Partir da imagem original», parte da imagem nem força.`
    : `${title} converte a imagem toda, por inteiro. Não aceita ${{ mask: 'parte da imagem', strength: 'força' }[String(values.what)] ?? 'outro jeito de juntar nem «Partir da imagem original»'}.`),
  'base-under-halation': title => `Com o halo ligado, ${title} não pode partir da imagem original depois de uma correção, porque a imagem original não tem o halo. Nesse ajuste, ${untick}, ou desligue o halo.`,
  'base-after-mask': title => `Depois de um ajuste que vale só numa parte da imagem, ${title} só pode partir da imagem original no jeito de juntar comum e com a força parada. Suba esse ajuste para antes do outro, ou ${untick}.`,
  'two-bases': (title, { values }, grade) => {
    const table = grade.layers.find(({ id }) => id === values.table)
    return `${title} e um ajuste mais acima partem de imagens originais diferentes, porque o arquivo que converte a gravação ${table ? `(«${layerTitle(table)}») ` : ''}fica entre os dois. Suba o arquivo para antes deles, ou ${untick}, em um dos dois.`
  },
}
/** For the test that asks every code of the server for a sentence. */
export const knownRefusals = [...Object.keys(sentences), ...Object.keys(aboutLayer)]

const upper = (text: string) => text.replace(/^./, first => first.toUpperCase())

/** `layer`: the one it is about. `mesh`: the point of the colour mesh to move back. A refusal that this screen does not know keeps the text of the server. */
export function refusalOf({ message, refusal }: Said, grade: Grade): { layer?: ColorLayer; halation?: boolean; mesh?: MeshPoint; text: string } {
  if (!refusal) return { text: message }
  const { code, part, away, values = {} } = refusal
  // The layers of the other project are not these.
  const layer = away ? undefined : grade.layers.find(({ id }) => id === refusal.layer)
  const found = layer && { layer }
  const mask = refusal.layer ? part : undefined
  const effect = part && !mask ? effectNames[part as EffectName] : undefined
  const scale = mask && typeof values.unit === 'string' ? maskScale({ unit: values.unit, default: 0, min: 0, max: 0 }) : 1
  const about: About = {
    values: { ...values, unit: scale === 100 ? '%' : '' },
    name: key => `«${effect?.controls[key] ?? (mask && maskControlNames[key]) ?? curveChoices[key]?.name ?? controlName(key)}»`,
    number: key => (typeof values[key] === 'number' ? written(values[key] * (key === 'min' || key === 'max' ? scale : 1)) : String(values[key])),
  }
  const title = layer ? `«${layerTitle(layer)}»` : ''
  const from = away ? 'No projeto da referência: ' : ''
  if (aboutLayer[code]) return { ...found, ...(code === 'base-under-halation' && { halation: true }), text: from + aboutLayer[code](title || 'esse ajuste', about, grade, layer).replace(/^esse/, 'Esse') }
  if (!sentences[code]) return { ...found, text: message }
  const inside = mask && layer?.mask?.parts.find(({ id }) => id === mask)
  const place = `${title ? `${title}: ` : effect ? `${effect.title}: ` : ''}${mask ? `na parte da imagem${inside ? ` «${partTitle(layer!.mask!, inside)}»` : ''}: ` : ''}`
  const text = place + sentences[code](about)
  return { ...found, ...(code === 'mesh-folds' && { mesh: { row: Number(values.row), column: Number(values.column) } }), text: from ? from + text : upper(text) }
}

const plain: Grade = { version: 1, mathVersion: 1, layers: [] }
/** Why a request about these colours failed. */
export const reasonIn = (error: unknown, ...grades: (Grade | null | undefined)[]): string => {
  const said: Said = error instanceof Error ? error : { message: String(error) }
  const all = [...grades.flatMap(grade => (grade ? [refusalOf(said, grade)] : [])), refusalOf(said, plain)]
  return (all.find(({ layer }) => layer) ?? all[0]).text
}
