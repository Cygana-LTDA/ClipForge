import assert from 'node:assert/strict'
import test from 'node:test'
import { describeCamera, describeEnlargement, personFields, readPersonFraming } from '../src/sequence/framing/sequencePerson.ts'

const limits = {
  size: { min: .1, max: 1 }, amount: { default: 1, min: 0, max: 1 }, slack: { default: .08, min: 0, max: .3 },
  speed: { default: .4, min: .05, max: 2 }, headroom: { default: .1, min: 0, max: .4 }, lookRoom: { default: .08, min: 0, max: .29 },
}

test('the starting points and the limits are the ones of the API, in the units of the form', () => {
  assert.deepEqual(personFields(limits).map(({ name, initial, min, max }) => [name, initial, min, max]),
    [['amount', 100, 0, 100], ['slack', 8, 0, 30], ['speed', .4, .05, 2], ['headroom', 10, 0, 40], ['lookRoom', 8, 0, 29]])
})

function form(fields: Record<string, string>) {
  const data = new FormData()
  for (const [name, value] of Object.entries({ ...Object.fromEntries(personFields(limits).map(field => [field.name, String(field.initial)])), ...fields }))
    data.set(name, value)
  return data
}

test('what the form shows is what the API receives, in fractions of the window', () => {
  assert.deepEqual(readPersonFraming(form({ personSize: '0.6', followPerson: 'on' })),
    { size: .6, amount: 1, slack: .08, speed: .4, headroom: .1, lookRoom: .08 })
  assert.deepEqual(readPersonFraming(form({ personSize: '1', followPerson: 'on', amount: '55', slack: '29', facing: 'left' })),
    { size: 1, amount: .55, slack: .29, speed: .4, headroom: .1, lookRoom: .08, facing: 'left' })
})

test('without following, the amount is left out: the API refuses a moving camera there', () => {
  assert.deepEqual(readPersonFraming(form({ personSize: '0.5', facing: '' })), { size: .5, headroom: .1, lookRoom: .08 })
})

test('the choices and the enlargement are said in words', () => {
  const camera = { slack: .08, speed: .4, headroom: .1, lookRoom: .08 }
  assert.equal(describeCamera({ ...camera, amount: 0 }),
    'câmera parada · espaço acima da cabeça de 10% · espaço para onde ela anda ou olha de 8%')
  assert.match(describeCamera({ ...camera, amount: 1, facing: 'right' }), /^seguir 100% · folga de 8% · até 0,4 tela por segundo · .* · olhando para a direita$/)
  assert.equal(describeEnlargement(2), 'A imagem é ampliada 2 vezes.')
  assert.match(describeEnlargement(2.5), /^A imagem é ampliada 2,5 vezes\. Confira a nitidez/)
})
