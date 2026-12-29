import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import { plainReason, reasonOfAnswer } from '../src/shared/plainReason.ts'

test('a message that names a field of the document reaches the person in the words of the form', () => {
  assert.equal(plainReason('A caixa da palavra exige captionStyle, sem o fundo da linha (box): escolha uma caixa ou a outra.'),
    'A caixa em volta da palavra precisa de «Escolher a letra das legendas deste trecho» ligado, sem «Fundo atrás do texto». Escolha uma caixa ou a outra.')
  assert.equal(plainReason('Volume da música em dB (gainDb) precisa estar entre -60 e 12.'), 'Volume da música em dB precisa estar entre -60 e 12.')
  assert.equal(plainReason('scaleX não aceita a curva elastic(1,0.08).'), '«Largura» não aceita a curva «Elástico (passa e volta)»(1,0.08).')
  assert.equal(plainReason('O segmento já tem 200 cues.'), 'Este trecho chegou ao limite de legendas (200). Divida o trecho para pôr mais.')
  assert.equal(plainReason('Este requestId já pertence a outro pedido de versão.'), 'Este pedido já tinha sido feito com outros dados. Recarregue a página e tente de novo.')
})

test('the number of the operation stays, because the sequence reads it', () => {
  assert.equal(plainReason('Operação 3: O segmento passaria de 200 cues.'), 'Operação 3: Este trecho chegou ao limite de legendas (200). Divida o trecho para pôr mais.')
  assert.equal(plainReason('Operação 2: Este trecho é curto demais.'), 'Operação 2: Este trecho é curto demais.')
})

test('what names nothing of the program passes as it came, also with the name of a file of the person', () => {
  for (const said of ['Este trecho é curto demais.', 'O FFmpeg não abriu a gravação: MinhaViagem-final.mov', 'Volume: use um valor entre −60 e 12.', '', 'Linha um.\nLinha dois.'])
    assert.equal(plainReason(said), said)
})

test('only the answers to Edição change, because elsewhere the message is about a file the person brought', () => {
  const broken = 'O arquivo não contém um único JSON válido: falta uma chave na linha 3.'
  for (const url of ['/projects/a1/analyses/import', '/projects', '/downloads/dependencies', '/library']) assert.equal(reasonOfAnswer(url, broken), broken)
  for (const url of ['/projects/a1/sequence/operations/apply', '/projects/a1/clips', '/clips/b2/edit', '/color/luts']) assert.notEqual(reasonOfAnswer(url, 'O requestId já pertence a outro pedido.'), 'O requestId já pertence a outro pedido.')
})

const operations = ['add-track', 'put-caption', 'layout-caption', 'delete-caption', 'word-captions', 'finish-video', 'finish-audio', 'finish-text', 'mix-track', 'put-broll', 'delete-broll', 'put-graphics',
  'delete-graphics', 'put-title', 'delete-title', 'put-music', 'delete-music', 'fast-fade', 'grade-sequence', 'same-person', 'mask-follow']
/** A name of a field or of an operation, or a word of the program that no part of Edição shows. The units (dB, dBTP, dBFS) are of the sound. */
const ofTheProgram = new RegExp(`\\b(?!dB)[a-z]+[A-Z]\\w*|\\b(?:${operations.join('|')})\\b|\\b(?:cues?|assets?|overlay|hash|SHA-256|UUID|JSON|PTS|job|lotes?|stream|captionStyle|grade|mask|repeat|wobble|elastic|role|expects|words)\\b`)

test('no message of the sequence in the code of the server brings the name of a field to the screen', () => {
  const source = fileURLToPath(new URL('../../backend/src/', import.meta.url))
  const files = ['ClipForge.Core/Editing', 'ClipForge.Api/Services/Editing'].flatMap(folder => readdirSync(join(source, folder), { recursive: true, encoding: 'utf8' }).filter(name => name.endsWith('.cs')).map(name => join(source, folder, name)))
  let read = 0
  const said: string[] = []
  for (const file of files) {
    const code = readFileSync(file, 'utf8').replace(/^\s*\/\/.*$/gm, '')
    // The pieces of one message are written one after the other, joined by «+». What is between braces is a value of the moment.
    for (const [whole] of code.matchAll(/\$?"(?:[^"\\\n]|\\.)*"(?:\s*\+\s*\$?"(?:[^"\\\n]|\\.)*")*/g)) {
      const message = [...whole.matchAll(/"((?:[^"\\\n]|\\.)*)"/g)].map(([, part]) => part.replace(/\{(?:[^{}]|\{[^{}]*\})*\}/g, '7')).join('')
      if (!/^[A-ZÀ-Ú][^=\\[\]]* [^=\\[\]]*[.:]$/.test(message)) continue
      read++
      const shown = plainReason(message)
      if (ofTheProgram.test(shown)) said.push(`${message}\n    → ${shown}`)
    }
  }
  assert.ok(read > 300, `só ${read} mensagens foram lidas: o lugar delas mudou, atualize este teste`)
  assert.deepEqual(said, [], said.join('\n'))
})
