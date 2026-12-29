import { decibels, seconds } from './adApi'
import type { SpeakerMap, VerticalAdDetail } from './adApi'
import { Technical, Trouble } from './AdParts'
import AgentCommand from './AgentCommand'
import type { Voices } from './useVoices'
import { isLegacy, speakerNames } from './adSpeakers'

const methods: Record<string, string> = { manual: 'marcado à mão', edit: 'do plano do anúncio', auto: 'automático', none: 'sem rosto' }

/** Every phrase, with who says it. The map under the video shows the same in time. */
export function VoicesShelf({ ad, voices: { map, problem, reading, readAgain } }: { ad: VerticalAdDetail; voices: Voices }) {
  if (problem) return <Trouble said={problem} onAgain={readAgain} />
  if (reading && !map) return <p role="status">Lendo o mapa de vozes…</p>
  if (!map) return <>
    <p>Este anúncio não tem mapa de vozes. Quando a gravação tem alguém falando fora do quadro, ele separa as duas vozes. Peça ao agente: «faça o mapa de vozes deste anúncio».</p>
    <AgentCommand ad={ad} of="voices" />
  </>
  return <>
    <button type="button" className="mini-button ad-again" aria-disabled={reading || undefined} onClick={() => { if (!reading) readAgain() }}>Atualizar mapa</button>
    {!map.phrases.length ? <p>O mapa não tem frases.</p> : <ol className="ad-list" aria-label="Frases">{map.phrases.map((phrase, index) => <li key={index} className="ad-phrase">
      <small><b data-speaker={phrase.speaker}>{speakerNames[phrase.speaker]}</b> {seconds(phrase.start)} a {seconds(phrase.end)} · {decibels(phrase.db)}</small>
      <span>{phrase.text}</span>
      {phrase.gazeStripUrl ? <a href={phrase.gazeStripUrl} target="_blank" rel="noopener" aria-label={`Abrir em tamanho real as fotos do olhar de ${seconds(phrase.start)} a ${seconds(phrase.end)}`}>
        <img src={phrase.gazeStripUrl} loading="lazy" decoding="async" alt={`Para onde a pessoa olha enquanto diz «${phrase.text}»`} /></a>
        : phrase.gazeStrip && <small title={phrase.gazeStrip}>As fotos do olhar não estão mais na pasta.</small>}
    </li>)}</ol>}
  </>
}

export function VoicesOptions({ voices: { map } }: { voices: Voices }) {
  if (!map) return <p>O mapa mostra quem fala em cada momento da gravação original.</p>
  const presenter = map.words.filter(word => word.speaker === 'presenter').length
  return <>
    <h3>Vozes da gravação</h3>
    <dl className="ad-facts">
      <div><dt>Palavras de quem apresenta</dt><dd>{presenter}</dd></div>
      <div><dt>Palavras de fora do quadro</dt><dd>{map.words.length - presenter}</dd></div>
    </dl>
    <Legend map={map} />
    {isLegacy(map) && <p role="note">Este mapa é antigo e não mostra para onde a pessoa olha. Peça ao agente para fazer de novo.</p>}
    {map.split === false && <p>Só uma voz apareceu, então todas as palavras ficaram com quem apresenta.</p>}
    {map.words.some(word => word.gaze) && !seen(map, 'camera') && !seen(map, 'away')
      && <p>Não deu para saber sozinho para onde a pessoa olha. Confira{map.phrases.some(phrase => phrase.gazeStrip || phrase.gazeStripUrl) ? ' as fotos em cada frase' : ' no vídeo'}.</p>}
    <Technical><dl>
      <div><dt>Gravação analisada</dt><dd>{map.source ?? '—'}</dd></div>
      {map.path && <div><dt>Arquivo do mapa</dt><dd>{map.path}</dd></div>}
      <div><dt>Limite entre as vozes</dt><dd>{decibels(map.threshold)}</dd></div>
      <div><dt>Piso</dt><dd>{decibels(map.floorDb)}</dd></div>
      <div><dt>Duas vozes separadas</dt><dd>{map.split == null ? '—' : map.split ? 'Sim' : 'Não'}</dd></div>
      <div><dt>Rosto</dt><dd>{map.face ? `${map.face.x != null && map.face.y != null ? `${map.face.x}, ${map.face.y} · ` : ''}${methods[map.face.method] ?? map.face.method}` : '—'}</dd></div>
      {map.language && <div><dt>Idioma</dt><dd>{map.language}</dd></div>}
      {isLegacy(map) && <div><dt>Formato</dt><dd>v0: gere de novo com speakers.py para ter o v1</dd></div>}
    </dl></Technical>
  </>
}

const seen = (map: SpeakerMap, gaze: string) => map.words.some(word => word.gaze === gaze)

/** Only the colours that the map has. */
function Legend({ map }: { map: SpeakerMap }) {
  if (!map.words.length) return null
  const gaze = seen(map, 'camera') || seen(map, 'away')
  return <ul className="ad-legend" aria-label="Cores do mapa">
    <li><i data-speaker="presenter" />{speakerNames.presenter}</li><li><i data-speaker="offscreen" />{speakerNames.offscreen}</li>
    {map.threshold != null && <li><i data-line="threshold" />Limite entre as vozes</li>}{map.floorDb != null && <li><i data-line="floor" />Piso do volume</li>}
    {seen(map, 'camera') && <li><i data-gaze="camera" />Olha para a câmera</li>}{seen(map, 'away') && <li><i data-gaze="away" />Olha para o lado</li>}
    {gaze && seen(map, 'unknown') && <li><i data-gaze="unknown" />Não deu para saber</li>}
  </ul>
}
