import { controlName, curveChoices, layerTitle, typeName } from './sequenceColor.ts'
import type { ColorLayer, Grade } from './sequenceColor'
import { maskControlNames, partTitle } from './sequenceColorMask.ts'

/**
 * What the server says, in the words of the screen (docs/index.html#cor-tela). The server also speaks to who writes the document by hand, so its messages name
 * fields, ids and reviews that nobody finds in the panel.
 */
const phrases: [RegExp, string][] = [
  [/Peça a revisão person-mask do trecho antes de ver o quadro/g, 'Recorte a pessoa antes de ver a imagem'],
  [/Peça a revisão person-mask( do trecho)?/g, 'Use «Recortar a pessoa», na máscara da camada,'],
  [/ \(reframeRegion\)/g, ''],
  [/\bcom o halo ligado, input base\b/g, 'com o halo ligado, «Ler a imagem original»'], [/\binput base\b/g, '«Ler a imagem original»'], [/,? ou use input previous\b/g, ', ou desmarque «Ler a imagem original»'],
  [/\bblend normal\b/g, 'o modo de mistura normal'], [/\bblend\b/g, 'modo de mistura'], [/\bTire mask\b/g, 'Tire a máscara'], [/\bTire strength\b/g, 'Tire a força'], [/\bstrength\b/g, 'força'],
  [/\ba LUT [0-9a-f]{12}…/g, 'a LUT importada'],
  // Where the document was wrong, for who wrote it.
  [/^(frame|clock|final|size|skin|reference|regions|segments|name)(\.\w+)?: /, ''],
]
/** A field of the document inside a sentence: two words joined, as `lumaStart`, or the one that opens the sentence. */
const fields = (text: string, inMask: boolean) => {
  const called = (name: string) => (inMask && maskControlNames[name]) || curveChoices[name]?.name || controlName(name)
  return text.replace(/\b[a-z]+[A-Z][A-Za-z]*\b/g, name => (called(name) === name ? name : `«${called(name)}»`))
    .replace(/^([a-z][a-z-]*): /, (all, name: string) => (called(name) === name ? all : `«${called(name)}»: `))
    .replace(/^([a-z][a-z-]*)(?= (converte|é uma conversão)\b)/, name => (typeName(name) === name ? name : `«${typeName(name)}»`))
}
export function inWords(said: string, layer?: ColorLayer): string {
  const [, id, rest] = /^máscara, parte ([^:]+): ([^]*)$/.exec(said) ?? []
  const part = layer?.mask?.parts.find(item => item.id === id)
  const text = phrases.reduce((now, [from, to]) => now.replace(from, to), fields(rest ?? said, rest !== undefined))
  if (rest !== undefined) return `na máscara${part ? `, «${partTitle(layer!.mask!, part)}»` : ''}: ${text}`
  // After the title of the layer it goes on with the sentence.
  return layer || text === said ? text : text.replace(/^./, first => first.toUpperCase())
}

/** A refusal of the server in the words of the panel, with the layer that it is about. The server calls a layer by its name or by its id, and speaks of the fields of the document. */
export function refusalOf(refusal: string, grade: Grade): { layer?: ColorLayer; halation?: boolean; text: string } {
  const start = (word?: string) => `Cor, camada ${word}: `
  const layer = grade.layers.find(({ id, name }) => refusal.startsWith(start(id)) || (name && refusal.startsWith(start(name))))
  if (!layer) return { text: inWords(refusal) }
  const title = `«${layerTitle(layer)}»`
  const said = refusal.slice(start(refusal.startsWith(start(layer.id)) ? layer.id : layer.name).length)
  const untick = 'desmarque «Ler a imagem original», em «Nome, força e mistura»'
  if (said.startsWith('com o halo ligado')) return { layer, halation: true, text: `Com o halo ligado, ${title} não pode ler a imagem original depois de uma correção, porque a imagem original não tem o halo. Nessa camada, ${untick}, ou desligue o halo.` }
  if (/^(LUT técnica é uma conversão|uma LUT técnica converte)/.test(said)) return { layer, text: `${title} é uma LUT técnica: converte a imagem toda, por inteiro. Não aceita modo de mistura, «Ler a imagem original», máscara nem força.` }
  const table = /só cabe uma imagem de base, e a LUT técnica (\S+) faz outra/.exec(said)?.[1]
  if (table) {
    const lut = grade.layers.find(({ id }) => id === table)
    return { layer, text: `${title} e uma camada mais acima leem imagens originais diferentes, porque a LUT técnica ${lut ? `«${layerTitle(lut)}»` : ''} fica entre as duas. Com máscara, só cabe uma. Suba a LUT para antes delas, ou ${untick}, em uma das duas.` }
  }
  if (/^depois de uma camada com máscara, input base/.test(said)) return { layer, text: `Depois de uma camada com máscara, ${title} só pode ler a imagem original com o modo de mistura normal e a força parada. Suba essa camada para antes da que tem máscara, ou ${untick}.` }
  return { layer, text: `${title}: ${inWords(said, layer)}` }
}

/** Why a request about these colours failed. */
export const reasonIn = (error: unknown, ...grades: (Grade | null | undefined)[]): string => {
  const said = error instanceof Error ? error.message : String(error)
  const all = grades.flatMap(grade => (grade ? [refusalOf(said, grade)] : []))
  return (all.find(({ layer }) => layer) ?? all[0])?.text ?? inWords(said)
}
