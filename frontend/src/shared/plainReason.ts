import { curveNames } from './sequenceCurves.ts'

/**
 * The words of the screen for what the API says (docs/index.html#mensagens-tela). The API answers programs too, so its messages name the fields of the
 * document, and none of them is changed for the screen: they are changed here, and only here. What names nothing of the program passes as it came.
 * tests/plainReason.test.ts reads the messages of the sequence from the code of the server, so a new one that names a field fails there.
 */
const wrongRequest = 'O ClipForge não entendeu este pedido. Recarregue a página e tente de novo.'
const alreadyAsked = 'Este pedido já tinha sido feito com outros dados. Recarregue a página e tente de novo.'
const recordingChanged = 'A gravação original mudou desde a montagem. O que já foi gerado continua como estava.'

/** The whole message, when changing only the names would still be talk of a program. */
const sentences: [RegExp, string][] = [
  [/^A caixa da palavra exige captionStyle/, 'A caixa em volta da palavra precisa de «Escolher a letra das legendas deste trecho» ligado, sem «Fundo atrás do texto». Escolha uma caixa ou a outra.'],
  [/^Operação não permitida no lote/, 'Esta mudança não pode ser gravada junto com as outras.'],
  [/^Informe índices existentes e o ID e hash/, 'A transcrição mudou desde que a tela abriu. Recarregue a página e escolha as palavras de novo.'],
  [/^Informe um ID e texto válidos para o cue/, 'Escreva o texto da legenda.'],
  [/^O ID de um cue novo/, wrongRequest],
  [/^O segmento (já tem|passaria de) (\S+) cues/, 'Este trecho chegou ao limite de legendas ($2). Divida o trecho para pôr mais.'],
  [/^Informe uma quebra de texto ou posição para o cue/, 'Escolha onde a legenda quebra a linha ou em que lugar da tela ela fica.'],
  [/^Preserve as palavras e a pontuação/, 'Ao quebrar a linha da legenda, mantenha as mesmas palavras e a mesma pontuação.'],
  [/^As novas bordas deixariam palavras deste cue de fora/, 'Assim, a legenda perderia palavras. Troque só o texto ou refaça a legenda pela fala neste pedaço.'],
  [/^O cue .+ atravessa a borda do intervalo/, 'Uma legenda começa antes ou termina depois do pedaço escolhido. Tire essa legenda antes, ou escolha palavras que a cubram inteira.'],
  // The grid of the output goes on for centuries, so what a person passes is the number of pieces.
  [/^A montagem excede os limites de segmentos/, 'Esta mudança passaria de 50 trechos, o máximo de uma montagem. Tire algum trecho antes.'],
  [/^Informe de um a (\S+) segmentos/, 'Uma montagem tem de 1 a $1 trechos. Escolha menos trechos.'],
  // A document that was already in the computer and does not open: asking again, or opening the page again, changes nothing in it.
  [/^(O JSON da transcrição|O hash do JSON|A revisão declara|A revisão de transcrição não contém JSON|Não foi possível ler o JSON da)|^A revisão não informa o caminho|^A duração do JSON|^(Os segmentos|As palavras) da transcrição estão fora de ordem|^A transcrição contém (uma palavra|probabilidade|timestamp)|^Versão de schema de transcrição|^A revisão possui (duração|quantidade)/,
    'A transcrição deste vídeo está danificada e não pode ser lida. Use «Transcrever de novo».'],
  [/fora da grade|na grade de saída|da grade de saída/, 'Este tempo não cabe na montagem. Escolha outro ponto do vídeo.'],
  [/^Escolha um asset autorizado( do projeto|\.)/, 'Escolha um arquivo autorizado deste projeto.'],
  [/^Escolha um asset autorizado e confirme/, 'Escolha um arquivo autorizado e confirme que os créditos foram conferidos.'],
  [/^Informe quantos quadros entram no começo/, 'Diga quanto entra no começo e no fim do trecho: pelo menos um quadro no total.'],
  [/^Use o ajuste de cor \(grade\) ou brilho/, 'Este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Fique com um dos dois.'],
  [/máscara é por trecho, porque/, 'A máscara é de cada trecho, porque o lugar dela é o da gravação de cada um. Na cor do vídeo inteiro, tire a máscara.'],
  [/^Renderize o overlay deste trecho/, 'Esta animação ainda não foi gerada com fundo transparente. Gere antes de pôr no vídeo.'],
  [/^Este zoom afasta a imagem até aparecer a borda dela, no quadro (\S+) deste trecho.*$/s, 'Este zoom afasta a imagem até aparecer a borda dela, no quadro $1 deste trecho. Comece mais de perto, ou escolha o fundo «Desfocado» em «Encaixe, fundo e desfoque».'],
  [/^O tremor mostraria a borda da imagem no quadro (\S+)\. Dê folga com scaleX e scaleY a partir de ([\d.,]*\d).*$/, 'O tremor mostraria a borda da imagem no quadro $1. Aumente «Largura» e «Altura» para pelo menos $2, ou diminua o tremor.'],
  [/^Parte da tela deitada fica sem imagem no quadro (\S+) deste trecho.*$/, 'Parte da tela deitada fica sem imagem no quadro $1 deste trecho. Em «Fundo», escolha o que aparece ali.'],
  [/o trecho («[\s\S]+?»), no quadro (\S+), não tem transcrição vinculada/, 'O trecho $1, no quadro $2, ainda não tem as palavras transcritas, e a música não sabe quando abaixar nele. Faça a legenda pela fala nesse trecho, ou desligue a redução sob a fala: o volume da música continua valendo.'],
  [/não tem transcrição vinculada/, 'Uma parte da fala ainda não tem as palavras transcritas, e a música não sabe quando abaixar. Faça a legenda pela fala nesse trecho, ou desligue a redução sob a fala: o volume da música continua valendo.'],
  [/^(.*?)\.? ?Ajuste ou retire a música antes, no mesmo lote/, '$1. Ajuste ou retire a música antes.'],
  [/^A redução sob a fala segue as palavras/, 'A redução sob a fala segue as palavras: use um vídeo transcrito, ou fique só com o volume da música.'],
  [/^Punch-in muda de uma vez/, 'Este zoom muda de uma vez e não tem curva. Escolha outro zoom ou tire a curva.'],
  [/^Punch-in exige/, 'O zoom de uma vez começa na hora e precisa de quando voltar. Os outros precisam de um tempo para chegar.'],
  [/^Escolha um preset de zoom conhecido/, 'Escolha um dos zooms da lista.'],
  [/^No vídeo deitado|^A legenda deste trecho vem de um corte feito para a tela em pé/, 'A legenda deste trecho vem de um corte feito para a tela em pé. No vídeo deitado ela mantém a letra e as cores do corte, no lugar padrão da tela deitada. Para mudar, use «Letra da legenda».'],
  [/^O destaque não aparece/, 'O destaque não aparece: as legendas deste trecho não têm o tempo de cada palavra. Use «Legendar pela fala».'],
  [/^Os pesos do recorte de pessoa/, 'O recorte de pessoa não está instalado neste computador, e o ClipForge nunca o baixa sozinho. Enquanto isso, tire a pessoa da máscara ou use uma janela.'],
  [/^Eles ficam em .+rvm/, 'O ClipForge nunca baixa o recorte de pessoa sozinho. Enquanto isso, tire a pessoa da máscara ou use uma janela.'],
  [/^(O overlay do gráfico|O registro local do B-roll|O arquivo do B-roll)/, 'Um arquivo que está por cima do vídeo sumiu ou mudou. Ponha esse item de novo na montagem.'],
  [/^O SHA-256 do original|^O arquivo original tem um SHA-256/, recordingChanged],
  [/^O hash ou o ID da transcrição|transcrição ou hash vinculado/, 'A transcrição deste trecho mudou desde a montagem. Vincule de novo pela fala.'],
  [/^Trechos sem transcrição vinculada/, 'Há trechos sem as palavras transcritas.'],
  [/^O resultado desta execução está alterado/, 'Este resultado mudou depois de pronto. Gere de novo.'],
  [/^Seguir o rosto aceita até (.+?) minutos/, 'Seguir o rosto vale para até $1 minutos por vez. Divida o trecho ou escolha um pedaço menor.'],
  [/^Uma região de interesse válida exige/, 'Escolha um trecho de vídeo para marcar a região.'],
  [/^Informe o job de exportação MP4/, 'Exporte o vídeo antes de medir ou ajustar o volume dele.'],
  [/^O modo gain exige/, 'O ajuste de volume vai de −24 a 24 dB.'],
  [/^A exportação deve conter um stream/, 'O vídeo exportado precisa ter imagem e som.'],
  [/hash de stream inválido/, 'Não foi possível conferir o vídeo exportado. Tente de novo.'],
  [/^Confirme a aprovação da revisão|^A aprovação e o SHA-256 da prévia/, 'Assista à prévia e aprove antes de exportar.'],
  [/^Stream ou intervalo PTS|^Diferença de .+ PTS/, 'A imagem e o som deste item não batem no tempo.'],
  [/^Pico de amostra de/, 'O som passa do volume máximo antes de virar o arquivo final.'],
  [/^O lote não tem quadros/, 'Não há imagem para mostrar neste pedaço.'],
  [/^Este ajuste contém uma LUT importada|^O ajuste contém uma LUT importada/, 'O ajuste contém uma LUT importada. Confira se a licença dela deixa repassar e confirme.'],
  [/^Diga em role/, 'Diga se a LUT converte a gravação ou dá um estilo. O arquivo não traz essa informação.'],
  [/^Diga em expects/, 'Diga que cor a LUT espera e que cor ela entrega, ou que você não sabe.'],
  [/^Este trecho usa os controles antigos de brilho/, 'Este trecho usa os controles antigos de brilho, contraste e saturação, que não convivem com o ajuste de cor. Passe esses valores para o ajuste.'],
  [/^Um estilo novo precisa|^Envie name, grade/, 'Um estilo precisa de um nome e de um ajuste de cor.'],
  [/^grade: (a LUT .+)$/s, 'Falta uma LUT neste computador. Importe o arquivo antes de guardar o estilo.'],
  [/ping-pong a volta mostraria/, 'Na ida e volta, a repetição mostraria um salto por um quadro só. Repita do começo, ou use outra curva.'],
  [/as batidas de elastic e bounce/, 'As curvas com elástico e com quique não aceitam mudar a duração de cada repetição.'],
  [/diga repeat ou wobble em live/, 'Escolha se o movimento se repete ou treme.'],
  [/^(\S+: )?repetição e tremor duram até (\S+) minutos/, 'Repetição e tremor duram até $2 minutos por trecho. Divida o trecho e anime cada parte, ou diga quanto duram.'],
  [/requestId já (pertence|foi usado)/, alreadyAsked],
  [/^Afaste o centro da janela/, 'Afaste o centro da janela da câmera, ou diminua o tamanho dela.'],
  // What only a program can get wrong: whoever is at the screen has nothing to correct in it. Each one is known by how the refusal of a request begins,
  // and not by the name of a field anywhere in it, because the name of a file or what FFmpeg says may bring the same word.
  [/^(Informe|Envie) .*\b(UUID|requestId|revisionId|assetId|startSeconds|objeto JSON|SHA-256|word|eventos por lote)\b|^O índice da operação|^A revisão não existe, é de outro vídeo|^O requestId do lote|^A camada .+ (Tire beforeLayer|Use outro (skinLayerId|layerId))|^(skinLayerId|beforeLayer|reference)\b|^Conta-gotas: envie/, wrongRequest],
]

/** The controls as the forms call them. The name between parentheses, after the one of the screen, only goes away. */
const controls: Record<string, string> = {
  scaleX: 'Largura', scaleY: 'Altura', anchorX: 'Eixo do giro na horizontal', anchorY: 'Eixo do giro na vertical', gainDb: 'Volume da música', duckDb: 'Redução sob a fala',
  rotation: 'Giro', opacity: 'Opacidade', brightness: 'Brilho', contrast: 'Contraste', saturation: 'Saturação', gain: 'Volume', pan: 'Lado do som', captionStyle: 'Letra da legenda',
  'finish-video': 'Imagem do trecho', 'finish-text': 'Letra da legenda', 'finish-audio': 'Voz do trecho', 'word-captions': 'Legendar pela fala', 'mix-track': 'Volume da faixa', ...curveNames,
}
const known = new RegExp(`(?<![\\w-])(${Object.keys(controls).sort((a, b) => b.length - a.length).join('|')})(?![\\w-])`, 'g')
const aside = /\s*\((?:gainDb|duckDb|fromSeconds|lowCut|deEss|grade|box|mask|startFrames|endFrames|word-captions)\)/g

const filled = (sentence: string, found: RegExpExecArray) => sentence.replace(/\$(\d)/g, (_, index: string) => found[Number(index)] ?? '')

export function plainReason(message: string): string {
  // Which operation of the request it was stays before the sentence: the sequence reads that number.
  const [, place = '', said] = /^(Operação \d+: )?([\s\S]*)$/.exec(message)!
  for (const [about, sentence] of sentences) {
    const found = about.exec(said)
    if (found) return place + filled(sentence, found)
  }
  return place + said.replace(aside, '').replace(/^([xy])(?=:| )/, (_, axis: string) => axis === 'x' ? '«Lugar na horizontal»' : '«Lugar na vertical»')
    .replace(known, (_, name: string) => `«${controls[name]}»`)
}

/** What is asked from Edição. Elsewhere a message may be about a file that the person brought, and «recarregue a página» would hide what is wrong in it. */
const ofEditing = /^\/(?:clips|color|projects\/[^/]+\/(?:sequence|clips|source-pieces))(?:[/?]|$)/
export const reasonOfAnswer = (url: string, message: string) => ofEditing.test(url) ? plainReason(message) : message
