import type { RequestError } from '../shared/projectMedia'
import { controlName, curveChoices, effectNames, layerTitle, written } from './sequenceColor.ts'
import type { ColorLayer, EffectName, Grade, MeshPoint } from './sequenceColor'
import { maskControlNames, maskScale, partTitle } from './sequenceColorMask.ts'

/**
 * Why the server refused, in the words of the screen (docs/index.html#cor-recusas). Its message speaks to who writes the document by hand and names fields that
 * nobody finds in the panel. Beside it come a code and the data, and the sentence is made here, with the names that the controls have on the screen.
 */
type Refusal = NonNullable<RequestError['refusal']>
/** An error of a request, or the reason that came inside an answer. */
export type Said = { message: string; refusal?: Refusal }
type About = { values: Record<string, string | number | boolean>
  /** A control, a curve or a control of the mask, as the screen calls it. */
  name: (key: string) => string
  /** A number of the document in the scale and with the comma of the screen. */
  number: (key: string) => string }

const untick = 'desmarque «Ler a imagem original», em «Nome, força e mistura»'
const axis = (control: string, letter: unknown) => (letter ? `, em «${curveChoices[control]?.[letter as 'x' | 'y'] ?? letter}»` : '')
const choices: Record<string, string> = {
  transfer: 'escolha em «Tipo de HDR» como a gravação foi feita.', profile: 'escolha em «Perfil da câmera» em qual Log a gravação foi feita.',
  table: 'escolha qual LUT importada usar.', role: 'diga em «Uso da LUT» se ela converte a gravação ou dá um estilo.',
}

/** After the name of the layer and of the part of the mask, when there is one. */
const sentences: Record<string, (about: About) => string> = {
  'request-field': ({ values }) => String(values.sentence),
  'out-of-range': ({ values: { control, axis: letter, unit }, name, number }) => (control === 'points' ? 'um canto da janela está longe demais da imagem. Traga-o para perto dela.'
    : `${name(String(control))}${axis(String(control), letter)}: use um valor entre ${number('min')} e ${number('max')}${unit === '%' ? '%' : ''}.`),
  'curve-passes': ({ values, name, number }) => `${name(String(values.control))}: entre dois quadros-chave, o valor passa do limite, que vai de ${number('min')} a ${number('max')}${values.unit === '%' ? '%' : ''}. Use uma passagem que não passe do ponto, ou afaste os valores do limite.`,
  'still-and-moving': ({ values, name }) => `${name(String(values.control))} está parado e animado ao mesmo tempo. Deixe só um dos dois.`,
  'keys-count': ({ values, name, number }) => `${name(String(values.control))}: use até ${number('max')} quadros-chave.`,
  'keys-place': ({ values, name }) => `${name(String(values.control))}: os quadros-chave precisam ficar dentro do trecho, um só em cada quadro.`,
  'too-many-layers': ({ number }) => `a lista vai até ${number('max')} camadas. Apague uma antes de pôr outra.`,
  'layer-missing': () => 'essa camada não está mais neste ajuste de cor.',
  'option-missing': ({ values }) => choices[String(values.control)] ?? 'falta escolher uma opção desta camada.',
  'conversion-moves': () => 'a conversão da gravação não pode ser animada. Deixe-a parada e anime um ajuste depois dela.',
  'conversion-on-whole': () => 'converter a gravação é por trecho. Na cor da sequência inteira, use só ajustes, estilos e LUT criativa.',
  'curve-points': ({ values, name, number }) => `${name(String(values.control))}: use de ${number('min')} a ${number('max')} pontos.`,
  'curve-ends': ({ values, name }) => `${name(String(values.control))}: o começo e o fim são a mesma cor. Ponha o ponto no começo.`,
  'curve-gap': ({ values, name, number }) => `${name(String(values.control))}: os pontos vão da esquerda para a direita, com pelo menos ${number('gap')} entre um e outro${values.around ? ', também na volta do círculo' : ''}.`,
  'hue-folds': ({ values, name }) => `${name(String(values.control))}: a curva desce tão depressa que um matiz passaria por cima do outro. Diminua o deslocamento ou afaste os pontos.`,
  'mesh-folds': () => 'uma cor passaria por cima da outra na malha. Recue o ponto em vermelho, ou leve os vizinhos junto.',
  'classic-sepia': () => 'a sépia clássica não deixa mudar a cor nem a quantidade. Zere «Cor» e «Quantidade», ou troque o tipo para «Suave».',
  'log-formula': ({ values }) => `${values.profile} não tem fórmula publicada pelo fabricante. Importe a LUT que ele oferece e escolha «Técnica: converte a gravação» no uso dela.`,
  'lut-missing': () => 'a LUT importada não está neste computador. Importe o arquivo de novo.',
  'lut-license': () => 'o ajuste contém uma LUT importada. Confira se a licença dela deixa repassar e marque a confirmação.',
  'log-under-mask': () => 'a gravação está em Log, e a primeira camada tem máscara. Suba a conversão para antes dela.',
  'mask-parts': ({ number }) => `a máscara tem de 1 a ${number('max')} partes.`,
  'mask-starts': () => 'a primeira parte começa a máscara e só pode somar. Para o contrário dela, marque «Só esta parte pelo avesso».',
  'mask-points': ({ number }) => `a janela precisa de ${number('min')} a ${number('max')} pontos.`,
  'mask-order': ({ values, name }) => `${name(String(values.from))} precisa ser menor ou igual a ${name(String(values.to))}.`,
  'mask-hue': ({ name }) => `${name('hueStart')} e ${name('hueEnd')} são a mesma cor. Abra a faixa, ou use de 0 a 360 para aceitar todas.`,
  'mask-on-whole': () => 'a máscara é por trecho, porque o lugar dela é o da gravação de cada um. Na cor da sequência inteira, tire a máscara.',
  'mask-moves': ({ number }) => `as janelas em movimento somam até ${number('minutes')} minutos por trecho, e aqui somam ${number('seconds')} s. Divida o trecho.`,
  'person-missing': () => 'a máscara usa a pessoa, e ela ainda não foi recortada neste trecho. Use «Recortar a pessoa», na máscara da camada, e tente de novo.',
  'old-controls': () => 'este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Abra a cor dele e passe-os para o ajuste.',
  'reference-unconverted': ({ values }) => `${values.reason} Falta converter para cor comum. Abra a cor desse trecho no projeto dele, converta, grave e escolha a versão nova.${values.guess ? ' Se não for Log, marque «Quem gravou disse que não é Log».' : ''}`,
}

/** The name of the layer goes inside these. Without the layer they still read well. */
const aboutLayer: Record<string, (title: string, about: About, grade: Grade, layer?: ColorLayer) => string> = {
  'conversion-late': title => `${title} converte a gravação e precisa vir antes das outras camadas. Suba essa camada.`,
  'conversion-takes': (title, { values }, _, layer) => (layer?.type === 'lut' ? `${title} é uma LUT técnica: converte a imagem toda, por inteiro. Não aceita modo de mistura, «Ler a imagem original», máscara nem força.`
    : `${title} converte a imagem toda, por inteiro. Não aceita ${{ mask: 'máscara', strength: 'força' }[String(values.what)] ?? 'modo de mistura nem «Ler a imagem original»'}.`),
  'base-under-halation': title => `Com o halo ligado, ${title} não pode ler a imagem original depois de uma correção, porque a imagem original não tem o halo. Nessa camada, ${untick}, ou desligue o halo.`,
  'base-after-mask': title => `Depois de uma camada com máscara, ${title} só pode ler a imagem original com o modo de mistura normal e a força parada. Suba essa camada para antes da que tem máscara, ou ${untick}.`,
  'two-bases': (title, { values }, grade) => {
    const table = grade.layers.find(({ id }) => id === values.table)
    return `${title} e uma camada mais acima leem imagens originais diferentes, porque a LUT técnica ${table ? `«${layerTitle(table)}» ` : ''}fica entre as duas. Com máscara, só cabe uma. Suba a LUT para antes delas, ou ${untick}, em uma das duas.`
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
  if (aboutLayer[code]) return { ...found, ...(code === 'base-under-halation' && { halation: true }), text: from + aboutLayer[code](title || 'essa camada', about, grade, layer).replace(/^essa/, 'Essa') }
  if (!sentences[code]) return { ...found, text: message }
  const inside = mask && layer?.mask?.parts.find(({ id }) => id === mask)
  const place = `${title ? `${title}: ` : effect ? `${effect.title}: ` : ''}${mask ? `na máscara${inside ? `, «${partTitle(layer!.mask!, inside)}»` : ''}: ` : ''}`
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
