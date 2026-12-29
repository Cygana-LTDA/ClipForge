import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import { plainAdCode, plainAdDocument, plainAdFailure } from '../src/shared/plainAdReason.ts'

/** The words of the programs that make the ads. None of them is on the screen outside «Detalhes técnicos». */
const ofThePrograms = /\b(workspace|stems?|jobs?|edit|render\w*|build|caption|skill|script|json|dropOn|dropAt|trackId|slug)\b|[a-z]+_[a-z]+|\.py\b/i

test('every refusal of the ads in the code of the server has a sentence of its own', () => {
  const folders = ['ClipForge.Api/Services/VerticalAds', 'ClipForge.Core/VerticalAds'].map(folder => fileURLToPath(new URL(`../../backend/src/${folder}`, import.meta.url)))
  const codes = new Set<string>()
  for (const folder of folders) for (const file of readdirSync(folder).filter(name => name.endsWith('.cs'))) {
    const code = readFileSync(join(folder, file), 'utf8')
    // The refusal of a request, and not the list of defects of a document, which goes whole under one of these.
    for (const [, name] of code.matchAll(/(?:StatusCodes\.\w+,|Conflict\(|BadRequest\(|return \()\s*"([a-z]+(?:_[a-z]+)+)"/g)) codes.add(name)
  }
  assert.ok(codes.size > 20, `só ${codes.size} códigos foram lidos: a forma de recusar mudou, atualize este teste`)
  assert.ok(codes.has('invalid_drop_on'), 'os pedidos recusados por BadRequest não foram lidos')
  assert.deepEqual([...codes].filter(code => !plainAdCode(code)), [])
})

test('a file that another program holds is not said to be a decision being saved', () => {
  assert.match(plainAdCode('decisions_busy')!, /outro programa.*não foi gravada/i)
})

test('no sentence of an ad brings a word of the programs', () => {
  const source = readFileSync(fileURLToPath(new URL('../src/shared/plainAdReason.ts', import.meta.url)), 'utf8')
  const codes = [...source.matchAll(/^ {2}([a-z]+(?:_[a-z]+)+):|, ([a-z]+(?:_[a-z]+)+): /gm)].map(([, first, other]) => first ?? other)
  assert.ok(codes.length > 40)
  const failures = ['music.py falhou (código 2): x', 'O workspace mudou desde o pedido (edit). Crie outro job.', 'Outro arquivo ocupou o nome de saída durante o job; nada foi sobrescrito.', 'music.py excedeu o limite de 10 minutos.']
  for (const said of [...codes.map(plainAdCode), ...Object.values(plainAdDocument), ...failures.map(plainAdFailure)]) assert.doesNotMatch(said, ofThePrograms)
  assert.equal(new Set(failures.map(plainAdFailure)).size, failures.length)
})
