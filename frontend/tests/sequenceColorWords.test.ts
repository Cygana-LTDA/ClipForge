import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Grade } from '../src/color/sequenceColor.ts'
import { followProblem } from '../src/color/sequenceColorMask.ts'
import { inWords, reasonIn } from '../src/color/sequenceColorWords.ts'

const grade: Grade = { version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', mask: { parts: [{ id: 'faixa-de-cor', type: 'range' }, { id: 'faixa-de-cor-2', type: 'range' }] } }] }
const said = (message: string) => reasonIn(new Error(message), null, grade)

test('what the server says by the names of the document is read by the names of the screen', () => {
  // As the server wrote them on 26/12/2026: none may show a field, an id or the name of a review.
  assert.equal(said('Cor, camada correcao: hueHue: a curva desce tão depressa que um matiz passaria por cima do outro.'), '«Correção»: «Mudar o tom de uma cor (Hue vs. Hue)»: a curva desce tão depressa que um matiz passaria por cima do outro.')
  assert.equal(said('Cor, camada correcao: máscara, parte faixa-de-cor-2: lumaStart precisa ser menor ou igual a lumaEnd.'), '«Correção»: na máscara, «Faixa de cor 2»: «Brilho: mínimo» precisa ser menor ou igual a «Brilho: máximo».')
  assert.equal(said('Cor, camada correcao: a LUT 0123456789ab… não está neste computador. Importe o arquivo de novo.'), '«Correção»: a LUT importada não está neste computador. Importe o arquivo de novo.')
  assert.equal(said('frame: escolha um quadro de 0 a 89, onde este trecho tem imagem.'), 'Escolha um quadro de 0 a 89, onde este trecho tem imagem.')
  assert.equal(inWords('O ajuste de pele muda só as cores da pele. Peça a revisão person-mask do trecho antes de ver o quadro, e confira.'), 'O ajuste de pele muda só as cores da pele. Recorte a pessoa antes de ver a imagem, e confira.')
  assert.equal(said('O FFmpeg não abriu a gravação: iPhone 12.mov'), 'O FFmpeg não abriu a gravação: iPhone 12.mov')
})

test('a face that comes and goes too many times is explained, also from the form of the skin', () => {
  const report = { startFrame: 0, endFrame: 90, observations: 30, seen: 12, cuts: [], reason: 'too-many-losses', message: 'Do servidor (reframeRegion).' }
  assert.match(followProblem(report), /some e volta .* Divida o trecho e siga/)
  assert.match(followProblem(report, true), /«Na pessoa inteira»/)
  assert.equal(inWords('Marque o rosto a seguir no primeiro quadro (reframeRegion).'), 'Marque o rosto a seguir no primeiro quadro.')
})
