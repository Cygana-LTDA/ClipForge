import assert from 'node:assert/strict'
import test from 'node:test'
import { problemMessage } from '../src/verticalad/verticalAdProblem.ts'

test('the first contract error, already in the main text, is not repeated', () => {
  const first = { path: '$.phrases[0].start', message: 'Deve ser um número.' }
  const second = { path: '$.phrases[1].start', message: 'Deve ser um número.' }
  const error = 'speakers.json inválido: $.phrases[0].start Deve ser um número.'
  assert.equal(problemMessage(422, { error, errors: [first] }), error)
  // Same words in another place of the file are another error.
  assert.equal(problemMessage(422, { error: `${error} (+1 erro(s))`, errors: [first, second] }),
    `${error} (+1 erro(s)) $.phrases[1].start: Deve ser um número.`)
})

test('field maps, plain texts and answers without a body stay readable', () => {
  assert.equal(problemMessage(400, { title: 'Pedido inválido.', errors: { nome: ['Informe o nome.'] } }), 'Pedido inválido. Informe o nome.')
  assert.equal(problemMessage(400, { error: 'Informe o nome.', errors: ['Informe o nome.'] }), 'Informe o nome.')
  assert.equal(problemMessage(503, {}), 'A API local retornou 503.')
})
