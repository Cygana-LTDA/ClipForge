import { useId, useState } from 'react'
import { describeVoice, voiceChoice, voiceIsOn, voiceParts, voicePresets, withPart } from './sequenceVoice'
import type { VoiceCapabilities, VoiceChoice, VoiceFinish } from './sequenceVoice'

/** The field `voice` of the form carries the whole treatment; without it, nothing is written about the voice. */
const VoiceValue = ({ voice }: { voice: VoiceFinish }) => <input type="hidden" name="voice" value={JSON.stringify(voice)} />

/** `own` is what the segment itself says; `track` is what it follows when it says nothing. */
export function SegmentVoiceFields({ own, track, trackLabel, capabilities }: {
  own?: VoiceFinish; track?: VoiceFinish; trackLabel?: string; capabilities: VoiceCapabilities
}) {
  const [choice, setChoice] = useState<VoiceChoice>(voiceChoice(own))
  // A treatment of its own starts as a copy of what is heard today, so that choosing it changes nothing by itself.
  const [voice, setVoice] = useState<VoiceFinish>(voiceIsOn(own) ? own : track ?? {})
  const followed = trackLabel ? `faixa «${trackLabel}»` : 'faixa'
  return <details className="finish-details" open>
    <summary>Tratamento de voz</summary>
    <label>Neste trecho<select value={choice} onChange={event => setChoice(event.target.value as VoiceChoice)}>
      <option value="track">Seguir a faixa</option>
      <option value="own">Ajuste próprio deste trecho</option>
      <option value="off">Sem tratamento, mesmo que a faixa tenha</option>
    </select></label>
    {choice === 'track' && <p role="status">Este trecho segue a {followed}: {describeVoice(track, capabilities.parts)}.</p>}
    {choice === 'off' && <><VoiceValue voice={{}} />
      <p role="status">A voz deste trecho sai como foi gravada{voiceIsOn(track) ? `. O tratamento da ${followed} fica desligado só aqui` : ''}.</p></>}
    {choice === 'own' && <>
      <p role="status">{voiceIsOn(voice) ? `Vale só o que está aqui. O tratamento da ${followed} não se soma.`
        : 'Nenhum ajuste ligado: a voz deste trecho sai como foi gravada, mesmo que a faixa tenha tratamento.'}</p>
      <VoiceParts voice={voice} onChange={setVoice} capabilities={capabilities} />
    </>}
  </details>
}

/** `own` and `off` count the segments of the track that do not follow it. */
export function TrackVoiceFields({ initial, own, off, capabilities }: {
  initial?: VoiceFinish; own: number; off: number; capabilities: VoiceCapabilities
}) {
  const [voice, setVoice] = useState<VoiceFinish>(initial ?? {})
  return <details className="finish-details" open>
    <summary>Tratamento de voz da faixa</summary>
    <p role="status">{voiceIsOn(voice) ? 'Vale para todos os trechos da faixa que não têm ajuste próprio.'
      : 'Desligado: a voz da faixa sai como foi gravada.'}
      {own > 0 && ` Com ajuste próprio: ${own} trecho(s).`}{off > 0 && ` Com o tratamento desligado: ${off} trecho(s).`}</p>
    <VoiceParts voice={voice} onChange={setVoice} capabilities={capabilities} />
  </details>
}

function VoiceParts({ voice, onChange, capabilities }: {
  voice: VoiceFinish; onChange: (voice: VoiceFinish) => void; capabilities: VoiceCapabilities
}) {
  const id = useId()
  const { parts, minStrength, maxStrength, presets, cleaner } = capabilities
  // Turning a part off and on again brings its strength back.
  const [last, setLast] = useState<VoiceFinish>(voice)
  function set(part: string, strength: number | undefined) {
    if (strength !== undefined) setLast({ ...last, [part]: strength })
    onChange(withPart(voice, part, strength, cleaner))
  }
  return <div className="voice-parts">
    <VoiceValue voice={voice} />
    <div className="voice-presets" role="group" aria-labelledby={`${id}-presets`}>
      <span id={`${id}-presets`}>Começar de um ponto de partida</span>
      <div className="assembly-actions">{Object.entries(presets).map(([name, preset]) =>
        <button key={name} type="button" className="mini-button" onClick={() => { setLast({ ...last, ...preset }); onChange({ ...preset }) }}>
          {voicePresets[name] ?? name}</button>)}</div>
      <small>O botão só preenche os ajustes abaixo. Mude o que quiser antes de adicionar ao lote. Depois de aplicar, compare antes e depois em «Prévia e QC», modo «Tratamento de voz (A/B)».</small>
    </div>
    {parts.filter(slot => slot !== cleaner?.part).map(slot => {
      // The cleaner has no line of its own: it is another way of doing what this one does.
      const choice = cleaner?.replaces === slot ? cleaner : undefined
      const cleaning = choice !== undefined && voice[choice.part] !== undefined
      const part = cleaning ? choice.part : slot
      const strength = voice[part]
      const name = voiceParts[slot]?.name ?? slot
      const { hears, tooMuch } = voiceParts[part] ?? { hears: '', tooMuch: '' }
      const strengthOf = (wanted: string) => last[wanted] ?? Math.floor((minStrength + maxStrength) / 2)
      return <div className="voice-part" key={slot} data-on={strength !== undefined}>
        <label className="assembly-check"><input type="checkbox" checked={strength !== undefined} aria-describedby={`${id}-${slot}`}
          onChange={event => set(part, event.target.checked ? strengthOf(part) : undefined)} /> {name}</label>
        <small id={`${id}-${slot}`}>{hears}{strength !== undefined && tooMuch && ` Forte demais, ${tooMuch}.`}</small>
        {choice && strength !== undefined && <div className="voice-way">
          <label>Como baixar<select value={part} onChange={event => set(event.target.value, strengthOf(event.target.value))}>
            <option value={slot}>Redução simples</option>
            <option value={choice.part} disabled={!choice.installed && !cleaning}>Limpador de voz{choice.installed ? '' : ' (não está nesta máquina)'}</option>
          </select></label>
          {cleaning && choice.installed && <small>Com muita gente falando em volta, ele pode comer palavras: ouça o trecho inteiro. A primeira vez demora uns segundos por minuto de som; depois fica guardado.</small>}
          {cleaning && !choice.installed && <small role="alert">O limpador de voz não está nesta máquina: a prévia e o vídeo com este ajuste serão recusados. Instale-o ou escolha «Redução simples».</small>}
        </div>}
        {strength !== undefined && <div className="voice-strength">
          <input type="range" min={minStrength} max={maxStrength} step={1} value={strength} aria-label={`Força de «${name}»`}
            onChange={event => set(part, Number(event.target.value))} />
          <output>{strength}</output>
        </div>}
      </div>
    })}
  </div>
}
