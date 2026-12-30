import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { layerTypeNames } from '../src/color/sequenceColor.ts'
import type { ColorCapabilities, Grade } from '../src/color/sequenceColor.ts'
import { followProblem } from '../src/color/sequenceColorMask.ts'
import { readyStyles } from '../src/color/sequenceColorStyles.ts'
import { knownRefusals, reasonIn, refusalOf } from '../src/color/sequenceColorWords.ts'
import type { Said } from '../src/color/sequenceColorWords.ts'

const grade: Grade = { version: 1, mathVersion: 1, layers: [{ id: 'correcao', type: 'adjust', mask: { parts: [{ id: 'faixa-de-cor', type: 'range' }, { id: 'faixa-de-cor-2', type: 'range' }] } }, { id: 'malha', type: 'color-warper', name: 'Pele' }, { id: 'gravacao', type: 'log', name: 'Câmera' }] }
type Data = NonNullable<Said['refusal']>
const text = (code: string, values?: Data['values'], place: Partial<Data> = {}) => refusalOf({ message: 'Do servidor.', refusal: { code, values, ...place } }, grade).text

test('a refusal is a sentence with the names, the scale and the comma of the screen', () => {
  const correction = { layer: 'correcao' }
  assert.equal(text('hue-folds', { control: 'hueHue' }, correction), '«Correção»: «Trocar o tom de uma cor»: a curva desce tão depressa que uma cor passaria por cima da outra. Diminua o deslocamento ou afaste os pontos.')
  assert.equal(text('mask-order', { from: 'lumaStart', to: 'lumaEnd' }, { ...correction, part: 'faixa-de-cor-2' }), '«Correção»: na parte da imagem «Faixa de cor 2»: «Brilho: mínimo» precisa ser menor ou igual a «Brilho: máximo».')
  assert.equal(text('lut-missing', undefined, correction), '«Correção»: o arquivo de cor não está neste computador. Importe o arquivo de novo.')
  assert.equal(text('out-of-range', { control: 'strength', min: 0, max: 1, unit: 'factor' }, correction), '«Correção»: «Força»: use um valor entre 0 e 1.')
  // A mask is shown in percentage.
  assert.equal(text('out-of-range', { control: 'feather', min: 0, max: 2, unit: 'side' }, { ...correction, part: 'faixa-de-cor' }), '«Correção»: na parte da imagem «Faixa de cor 1»: «Suavidade da borda»: use um valor entre 0 e 200%.')
  assert.equal(text('out-of-range', { control: 'size', min: .2, max: 3 }, { part: 'halation' }), 'Halo nas luzes: «Largura do halo»: use um valor entre 0,2 e 3.')
  assert.equal(text('out-of-range', { control: 'master', min: 0, max: 1, axis: 'y' }, correction), '«Correção»: «Luz e contraste», em «Depois»: use um valor entre 0 e 1.')
  assert.equal(text('curve-gap', { control: 'master', gap: .04, around: false }, correction), '«Correção»: «Luz e contraste»: os pontos vão da esquerda para a direita, com pelo menos 0,04 entre um e outro.')
  assert.equal(text('conversion-takes', { what: 'mask' }, { layer: 'gravacao' }), '«Câmera» converte a imagem toda, por inteiro. Não aceita parte da imagem.')
  assert.equal(text('request-field', { field: 'frame', sentence: 'Escolha um quadro de 0 a 89, onde este trecho tem imagem.' }), 'Escolha um quadro de 0 a 89, onde este trecho tem imagem.')
  assert.deepEqual(refusalOf({ message: '', refusal: { code: 'mesh-folds', layer: 'malha', values: { row: 2, column: 11 } } }, grade).mesh, { row: 2, column: 11 })
})

test('the colour of another project is said to be of it, and its layers are not taken for these', () => {
  const answer = refusalOf({ message: '', refusal: { code: 'reference-unconverted', layer: 'correcao', away: true, values: { reason: 'A câmera é ARRI.', guess: true } } }, grade)
  assert.equal(answer.text, 'No projeto da referência: A câmera é ARRI. Falta converter para cor comum. Abra esse trecho em «Cor», no projeto dele, converta e escolha aqui a versão nova. Se a câmera não gravou assim, marque «Quem gravou disse que não é Log».')
  assert.equal(answer.layer, undefined)
})

test('what the server did not explain with a code, or with one from a newer version, keeps its text', () => {
  assert.equal(reasonIn(new Error('O FFmpeg não abriu a gravação: iPhone 12.mov'), null, grade), 'O FFmpeg não abriu a gravação: iPhone 12.mov')
  assert.equal(text('from-tomorrow'), 'Do servidor.')
  assert.equal(reasonIn(Object.assign(new Error('Do servidor.'), { refusal: { code: 'mask-parts', layer: 'correcao', values: { max: 8 } } }), null, grade), '«Correção»: escolha de 1 a 8 partes da imagem.')
})

test('every code of the server has a sentence, and every kind of layer a name and a sentence', () => {
  const source = readFileSync(new URL('../../backend/src/ClipForge.Core/Editing/EditRefusal.cs', import.meta.url), 'utf8')
  const codes = [...source.matchAll(/public const string \w+ = "([a-z-]+)";/g)].map(([, code]) => code)
  assert.ok(codes.length > 20, 'a lista de códigos mudou de lugar: atualize este teste')
  assert.deepEqual([...knownRefusals].sort(), codes.sort())

  const folder = new URL('../../backend/src/ClipForge.Core/Color/', import.meta.url)
  const types = readdirSync(folder).flatMap(name => [...readFileSync(new URL(name, folder), 'utf8').matchAll(/override string Name => "([a-z-]+)";/g)].map(([, type]) => type))
  assert.deepEqual(Object.keys(layerTypeNames).sort(), types.sort())
  for (const [type, { name, about }] of Object.entries(layerTypeNames)) assert.ok(name && about, type)
  // Each one is a card of the area Cor, unless it is one of these, which are not a look that one click gives.
  const styles = readyStyles({ types: Object.fromEntries(types.map(type => [type, {}])) } as unknown as ColorCapabilities)
  assert.deepEqual([...styles, 'adjust', 'color-warper', 'hdr', 'log', 'lut'].sort(), types)
})

test('the data that the server really sends make the sentence of each case, with no gap and no name of the document', () => {
  // The tests of the server produce the same data from the same colours (backend/tests/Shared/RefusalCases.cs).
  const { cases } = JSON.parse(readFileSync(new URL('../../backend/tests/Shared/edit-refusals.json', import.meta.url), 'utf8')) as { cases: { name: string; grade?: Grade; refusal: Data; says: string }[] }
  assert.deepEqual([...new Set(cases.map(({ refusal }) => refusal.code))].sort(), [...knownRefusals].sort())
  for (const { name, grade: colours, refusal, says } of cases) {
    const said = refusalOf({ message: 'Do servidor.', refusal }, colours ?? { version: 1, mathVersion: 1, layers: [] })
    assert.equal(said.text, says, `${refusal.code}: ${name}`)
    assert.doesNotMatch(said.text, /\b(blend|input|strength|grade|mask|person|undefined|null|NaN)\b|[a-z][A-Z]/, name)
    if (said.mesh) assert.ok(Number.isInteger(said.mesh.row) && Number.isInteger(said.mesh.column), name)
  }
})

test('a face that comes and goes too many times is explained, also from the form of the skin', () => {
  const report = { startFrame: 0, endFrame: 90, observations: 30, seen: 12, cuts: [], reason: 'too-many-losses', message: 'Do servidor.' }
  assert.match(followProblem(report), /some e volta .* Divida o trecho e siga/)
  assert.match(followProblem(report, true), /«Na pessoa inteira»/)
})
