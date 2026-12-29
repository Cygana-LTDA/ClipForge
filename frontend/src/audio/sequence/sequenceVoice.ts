import { currentFinish } from '../../sequence/base/sequenceFinishForm.ts'
import type { FinishKeys, Operation, SequenceDocument, TrackMix } from '../../sequence/base/sequenceAssembly'

/** Treatment of a recorded voice: each part with its own strength, and a missing part is off (docs/index.html#producao). */
export type VoiceFinish = Partial<Record<string, number>>
export type AudioFinish = { keys?: FinishKeys; voice?: VoiceFinish }
/** `cleaner` is another way of doing what the part it replaces does, so the two are never on together. */
export type VoiceCapabilities = { parts: string[]; minStrength: number; maxStrength: number; presets: Record<string, VoiceFinish>
  cleaner?: { part: string; replaces: string; installed: boolean } }
/** The segment follows its track, has a treatment of its own, or goes without any even if the track has one. */
export type VoiceChoice = 'track' | 'own' | 'off'

export const voiceParts: Record<string, { name: string; hears: string; tooMuch: string }> = {
  lowCut: { name: 'Tirar ronco e batida do vento', hears: 'Tira o grave que fica abaixo da voz: vento no microfone, motor, mão no celular.', tooMuch: 'a voz fica fina' },
  noise: { name: 'Baixar o barulho de fundo', hears: 'Reduz o ruído contínuo atrás da fala, como trânsito distante e chiado.', tooMuch: 'a voz fica metálica' },
  body: { name: 'Encorpar a voz', hears: 'Devolve calor a uma voz fina ou gravada de longe.', tooMuch: 'a voz fica abafada' },
  clarity: { name: 'Deixar as palavras mais claras', hears: 'Menos som de caixa e mais presença: as palavras vêm para a frente.', tooMuch: 'a voz fica áspera' },
  deEss: { name: 'Suavizar o «s»', hears: 'Segura o «s» e o «x» que apitam no fone.', tooMuch: 'parece língua presa' },
  clean: { name: 'Baixar o barulho de fundo com o limpador de voz', hears: 'Separa a voz do resto. Em 50 deixa um pouco do ambiente; em 100 tira quase tudo.', tooMuch: 'o fim das palavras some' },
  compress: { name: 'Igualar fala baixa e fala alta', hears: 'As palavras ditas baixinho chegam mais perto das ditas alto.', tooMuch: 'o fundo sobe junto nas pausas' },
}
export const voicePresets: Record<string, string> = { street: 'Rua', wind: 'Vento', crowd: 'Multidão' }

export const voiceIsOn = (voice?: VoiceFinish | null): voice is VoiceFinish => Boolean(voice && Object.keys(voice).length)
export const voiceChoice = (voice?: VoiceFinish): VoiceChoice => !voice ? 'track' : voiceIsOn(voice) ? 'own' : 'off'
export const describeVoice = (voice: VoiceFinish | undefined, parts: string[]) => voiceIsOn(voice)
  ? parts.filter(part => voice[part] !== undefined).map(part => `${voiceParts[part]?.name ?? part} (${voice[part]})`).join(' · ') : 'sem tratamento'

/** Changes the strength of a part, or turns it off. Turning the cleaner on takes the reduction out, and the other way round. */
export function withPart(voice: VoiceFinish, part: string, strength: number | undefined, cleaner?: VoiceCapabilities['cleaner']): VoiceFinish {
  const next = { ...voice }
  const pair = cleaner ? [cleaner.part, cleaner.replaces] : []
  for (const name of pair.includes(part) ? pair : [part]) delete next[name]
  return strength === undefined ? next : { ...next, [part]: strength }
}

/** The mix the next operation of this track starts from, counting the batch, as `currentFinish` does for a segment. */
export function currentMix(document: SequenceDocument, trackId: string | undefined, batch: Operation[]): TrackMix | undefined {
  const saved = document.assembly?.tracks.find(track => track.id === trackId)?.mix
  return batch.reduce<TrackMix | undefined>((mix, operation) =>
    operation.op === 'mix-track' && operation.trackId === trackId ? operation.settings ?? undefined : mix, saved)
}

/** The audio track a segment is heard in; undefined when it was silenced. A document without an assembly has only the first one. */
export const soundTrackOf = (document: SequenceDocument, segmentId: string | undefined) => {
  const entry = document.assembly?.segments.find(candidate => candidate.input.id === segmentId)
  return entry ? entry.audio?.trackId : document.tracks.find(track => track.kind === 'audio')?.id
}

/** Whether an operation changes how the voice is treated, which only the render does, or just the volume and the side of the sound. */
export function changesVoice(operation: Operation, document: SequenceDocument, batch: Operation[]) {
  const now = operation.op === 'finish-audio' ? currentFinish('finish-audio', document, operation.segmentId, batch)?.settings.voice
    : operation.op === 'mix-track' ? currentMix(document, operation.trackId, batch)?.voice : null
  if (now === null) return false
  const next = 'settings' in operation && operation.settings && 'voice' in operation.settings ? operation.settings.voice : undefined
  const told = (voice?: VoiceFinish) => voice && JSON.stringify(Object.entries(voice).sort(([a], [b]) => a.localeCompare(b)))
  return told(now) !== told(next)
}

/** What an operation does to the voice, for the list of the batch. */
export function voiceNote(operation: Operation): string {
  if ((operation.op !== 'finish-audio' && operation.op !== 'mix-track') || !operation.settings) return ''
  const { voice } = operation.settings
  if (!voice) return ''
  const count = Object.keys(voice).length
  return count ? ` · voz tratada (${count} ${count === 1 ? 'ajuste' : 'ajustes'})` : ' · sem tratamento de voz'
}
