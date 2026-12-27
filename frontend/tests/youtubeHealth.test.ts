import assert from 'node:assert/strict'
import test from 'node:test'
import { ffmpegNotice, youtubeNotice } from '../src/projects/youtubeHealth.ts'
import type { YoutubeHealth } from '../src/projects/youtubeHealth.ts'

const at = '2026-12-25T13:00:00+00:00'
const seen = (health?: YoutubeHealth | null, installed = true, note?: string) =>
  youtubeNotice([{ name: 'FFmpeg', installed: true }, { name: 'yt-dlp', installed, note, health }])

test('YouTube working is one quiet line with the date, without the version', () => {
  assert.deepEqual(seen({ status: 'working', message: 'O YouTube respondeu.', statusAt: at, versionMessage: 'Já existe outra.' }),
    { tone: 'quiet', text: 'YouTube funcionando', at })
})

test('an outdated downloader warns with both sentences of the API', () => {
  assert.deepEqual(seen({ status: 'outdated', message: 'O YouTube mudou.', statusAt: at, versionMessage: 'Atualize.' }),
    { tone: 'warning', text: 'O YouTube mudou.', more: 'Atualize.', at })
  assert.equal(seen({ status: 'outdated', message: 'O YouTube mudou.', versionMessage: null })?.more, undefined)
})

test('a refusal, no internet, the unknown and a status this screen does not know are neutral', () => {
  for (const status of ['refused', 'offline', 'unknown', 'another'])
    assert.deepEqual(seen({ status, message: 'Frase da API.', statusAt: null }), { tone: 'neutral', text: 'Frase da API.', at: undefined })
})

test('never checked says so, and a missing downloader warns', () => {
  assert.deepEqual(seen(null, true, 'O YouTube ainda não foi verificado.'), { tone: 'neutral', text: 'O YouTube ainda não foi verificado.' })
  assert.equal(seen(null), null)
  assert.equal(seen(null, false)?.tone, 'warning')
  assert.equal(youtubeNotice([]), null)
})

test('another FFmpeg shows the sentence of the API, and the tested one shows nothing', () => {
  assert.equal(ffmpegNotice([{ name: 'FFmpeg', installed: true, note: 'Outra versão.' }]), 'Outra versão.')
  assert.equal(ffmpegNotice([{ name: 'FFmpeg', installed: true, note: null }, { name: 'ffprobe', installed: true, note: 'Outra versão.' }]), null)
  assert.equal(ffmpegNotice([]), null)
})
