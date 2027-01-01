import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import { plainReason, reasonOfAnswer } from '../src/shared/plainReason.ts'

test('a message that names a field of the document reaches the person in the words of the form, with the number of the operation', () => {
  assert.equal(plainReason('A caixa da palavra exige captionStyle, sem o fundo da linha (box): escolha uma caixa ou a outra.'),
    'A caixa em volta da palavra precisa de «Escolher a letra das legendas deste trecho» ligado, sem «Fundo atrás do texto». Escolha uma caixa ou a outra.')
  assert.equal(plainReason('Volume da música em dB (gainDb) precisa estar entre -60 e 12.'), 'Volume da música em dB precisa estar entre -60 e 12.')
  assert.equal(plainReason('scaleX não aceita a curva elastic(1,0.08).'), '«Largura» não aceita a curva «Elástico (passa e volta)»(1,0.08).')
  assert.equal(plainReason('O segmento já tem 200 cues.'), 'Este trecho chegou ao limite de legendas (200). Divida o trecho para pôr mais.')
  // The sequence reads the number of the operation.
  assert.equal(plainReason('Operação 3: O segmento passaria de 200 cues.'), 'Operação 3: Este trecho chegou ao limite de legendas (200). Divida o trecho para pôr mais.')
  assert.equal(plainReason('Este requestId já pertence a outro pedido de versão.'), 'Este pedido já tinha sido feito com outros dados. Recarregue a página e tente de novo.')
})

test('what names nothing of the program passes as it came, also with the name of a file of the person', () => {
  for (const said of ['Este trecho é curto demais.', 'Operação 2: Este trecho é curto demais.', 'O FFmpeg não abriu a gravação: MinhaViagem-final.mov', 'Volume: use um valor entre −60 e 12.', '',
    'O FFmpeg não abriu a gravação: entrevista JSON final.mov', 'O FFmpeg não abriu a gravação: JSON da reunião.mov', 'Não foi possível ler «SHA-256 e UUID.mp4».', 'O arquivo «requestId.mov» não tem imagem.', 'Linha um.\nLinha dois.'])
    assert.equal(plainReason(said), said)
})

test('a transcript that is damaged is not said to be a wrong request', () => {
  const source = fileURLToPath(new URL('../../backend/src/', import.meta.url))
  const code = readFileSync(join(source, 'ClipForge.Core/Transcripts/TranscriptSnapshotParser.cs'), 'utf8') + readFileSync(join(source, 'ClipForge.Api/Services/TranscriptSnapshotReader.cs'), 'utf8')
  const said = [...code.matchAll(/TranscriptValidationException\(\$?"([^"]+)"/g)].map(([, message]) => message.replace(/\{[^}]*\}/g, '7'))
  assert.ok(said.length > 12, `só ${said.length} mensagens foram lidas: a forma de recusar mudou, atualize este teste`)
  for (const message of said) assert.equal(plainReason(message), 'A transcrição deste vídeo está danificada e não pode ser lida. Use «Transcrever de novo».', message)
})

test('the piece without a transcript is named, and the limit of pieces is not said to be a matter of time', () => {
  const mute = plainReason('A redução automática da música segue as palavras da transcrição, e o trecho «Trecho 5», no quadro 1830, não tem transcrição vinculada. Crie a legenda por palavras.')
  assert.match(mute, /^O trecho «Trecho 5», no quadro 1830, ainda não tem as palavras transcritas/)
  assert.match(plainReason('Operação 2: A montagem excede os limites de segmentos ou da grade de saída.'), /^Operação 2: .*50 trechos/)
  assert.equal(plainReason('Informe de um a 50 segmentos com IDs válidos e distintos.'), 'Uma montagem tem de 1 a 50 trechos. Escolha menos trechos.')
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
    // What a route says of itself is for agents (docs/index.html#api-descricao): no answer brings it to the screen.
    const code = readFileSync(file, 'utf8').replace(/^\s*\/\/.*$/gm, '').replace(/\.WithSummary\("[^"\n]*"\)/g, '')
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
