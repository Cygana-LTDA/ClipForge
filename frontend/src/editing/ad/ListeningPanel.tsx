import { seconds, listeningKindLabels } from './adApi'
import type { VerticalAdDetail } from './adApi'
import { CAPTION_LIMIT, heardWords, itemStatus, statusLabels } from './adListening'
import { plainAdDocument } from '../../shared/plainAdReason'
import { NoticeLine, Technical, Trouble, Unanswered } from './AdParts'
import AgentCommand from './AgentCommand'
import type { AdPlayer } from './useAdPlayer'
import type { Listening } from './useListening'

const kindHelp = {
  caption: 'O que se ouve está diferente da legenda.',
  elision: 'A fala encurta a palavra, como «pra» no lugar de «para». Veja se a legenda soa natural com a voz.',
  'cut-edge': 'O corte passa perto de uma fala de fora do quadro. Veja se ela não vaza.',
  cover: 'Confira o texto e a imagem da capa.',
}
const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })

export function ListeningShelf({ ad, listening: { items, visible, selected, filter, setFilter, waiting, choose } }: { ad: VerticalAdDetail; listening: Listening }) {
  const broken = ad.listening?.error ? <Trouble said={{ text: plainAdDocument.queue, technical: ad.listening.error }} /> : null
  if (!ad.listening || ad.listening.available === false) return <>
    {broken}
    <p>Este anúncio ainda não tem o que ouvir. Depois de montar o vídeo, peça ao agente: «gere a escuta deste anúncio».</p>
    <AgentCommand ad={ad} of="listening" />
  </>
  if (!items.length) return broken ?? <p>Nada para ouvir: a legenda bate com a fala em todo o vídeo.</p>
  return <>
    {broken}
    <div className="ad-choice" role="group" aria-label="O que a lista mostra">
      <button type="button" aria-pressed={filter === 'pending'} onClick={() => setFilter('pending')}>A decidir ({waiting})</button>
      <button type="button" aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>Todos ({items.length})</button>
    </div>
    {filter === 'pending' && !waiting && <p>Tudo decidido. Em «Todos» você revê cada decisão.</p>}
    {visible.length > 0 && <ol className="ad-list" aria-label="O que ouvir">{visible.map(item => {
        const status = itemStatus(item)
        const current = item.id === selected?.id
        return <li key={item.id}>
          <button type="button" data-listen-item={item.id} data-space={current ? 'plays' : undefined} aria-current={current ? 'true' : undefined} onClick={() => choose(item)}>
            <small><b>{listeningKindLabels[item.kind] ?? item.kind}</b> {item.take ? `trecho ${item.take} · ` : ''}{seconds(item.start)}</small>
            <span>{item.expected ?? item.note ?? item.id}</span>
            <small data-status={status}>{statusLabels[status]}</small>
          </button>
        </li>
      })}</ol>}
  </>
}

export function ListeningOptions({ listening, player }: { listening: Listening; player: AdPlayer }) {
  const { selected, pending, busy, notice, locked, canReplace, replacing } = listening
  const [ready, playing] = [player.state === 'ready', player.stretch?.id === selected?.id && player.playing]
  const hasWords = selected?.expected != null || selected?.heard != null
  return <>
    {pending && !busy && <Unanswered disabled={busy} onAgain={listening.sendAgain} onDrop={listening.drop}>
      A decisão «{pending.decision === 'confirmed' ? 'Confere' : 'Trocar legenda'}» ainda não foi confirmada.</Unanswered>}
    {!selected ? <p>Quando houver um ponto para ouvir, a decisão aparece aqui.</p> : <article className="ad-item" aria-labelledby="ad-item-title">
      <h3 id="ad-item-title">{listeningKindLabels[selected.kind] ?? selected.kind}{selected.take && `, trecho ${selected.take}`}</h3>
      <p>{kindHelp[selected.kind] ?? ''}</p>
      <div className="ad-actions">
        <button type="button" className="secondary" disabled={!ready} onClick={listening.toggle} aria-keyshortcuts="Space">{playing ? 'Parar' : 'Tocar trecho'}</button>
        <button type="button" className="secondary" disabled={!ready} onClick={listening.repeat} aria-keyshortcuts="R">Repetir</button>
      </div>
      <p className="ad-muted">{playing ? `Tocando até ${seconds(player.stretch!.end)}` : `De ${seconds(selected.start)} a ${seconds(selected.end)}`}</p>
      {player.refused && <p role="alert">O navegador não deixou o vídeo tocar. Clique em «Tocar», embaixo do vídeo, e tente de novo.</p>}
      <dl className="ad-compare">
        {(hasWords || !selected.note) && <><div><dt>Na legenda</dt><dd>{selected.expected ?? '—'}</dd></div>
        <div><dt>O que se ouve</dt><dd>{selected.heard == null ? '—' : selected.expected
          ? heardWords(selected.expected, selected.heard).map(({ word, differs }, index) => <span key={index}>{index > 0 && ' '}{differs ? <mark>{word}</mark> : word}</span>) : selected.heard}</dd></div></>}
        {selected.note && <div><dt>Nota</dt><dd>{selected.note}</dd></div>}
      </dl>
      <div className="ad-actions ad-decide">
        <button type="button" className="primary" aria-disabled={locked || undefined} onClick={() => listening.decide('confirmed')} aria-keyshortcuts="C">Confere</button>
        {canReplace && <button type="button" className="secondary" aria-disabled={locked || undefined} onClick={listening.openReplace} aria-keyshortcuts="T" aria-expanded={replacing}>Trocar legenda</button>}
        <button type="button" className="secondary" onClick={() => listening.step(1)} aria-keyshortcuts="J">Próximo</button>
      </div>
      {!canReplace && <p className="ad-muted">{selected.kind === 'cut-edge' ? 'Aqui a legenda não resolve: se a outra voz vazar, peça ao agente para mudar o corte.' : 'Este ponto não tem legenda para trocar.'}</p>}
      {replacing && <form className="ad-form" noValidate onSubmit={event => { event.preventDefault(); listening.submitReplace() }}>
        <label>Nova legenda
          <input autoFocus value={listening.caption} readOnly={busy} maxLength={CAPTION_LIMIT + 20} aria-describedby="ad-caption-help ad-caption-error" aria-invalid={!!listening.captionError}
            onChange={event => listening.write(event.target.value)} />
        </label>
        <small id="ad-caption-help">{listening.caption.trim().length} de {CAPTION_LIMIT} letras</small>
        {listening.captionError && <p id="ad-caption-error" role="alert">{listening.captionError}</p>}
        <div className="ad-actions">
          <button type="submit" className="primary" aria-disabled={locked || undefined}>Gravar troca</button>
          <button type="button" className="secondary" onClick={listening.cancelReplace}>Cancelar</button>
        </div>
      </form>}
      {busy && <p role="status">Gravando…</p>}
      <NoticeLine notice={notice} />
      {selected.decision ? <div className="ad-decision">
        <p><b>{selected.decision.decision === 'confirmed' ? 'Você decidiu: confere' : <>Você pediu a legenda «{selected.decision.caption}»</>}</b> em {dateFormat.format(new Date(selected.decision.decidedAt))}.</p>
        {selected.decision.stale ? <p role="note">O texto mudou depois desta decisão. Ouça e decida de novo.</p>
          : selected.resolved ? <p>Resolvido.</p>
            : selected.decision.decision === 'replace-caption' && <p>A troca espera o vídeo ser montado de novo pelo agente.</p>}
      </div> : selected.resolved && <p className="ad-decision">Resolvido sem precisar de decisão.</p>}
      <label className="check"><input type="checkbox" checked={listening.preroll} onChange={event => listening.setPreroll(event.target.checked)} /> Começar um pouco antes</label>
      <label className="check"><input type="checkbox" checked={listening.advance} onChange={event => listening.setAdvance(event.target.checked)} /> Ir ao próximo depois de decidir</label>
      <p className="ad-keys" aria-label="Teclas da escuta"><kbd>Espaço</kbd> tocar <kbd>R</kbd> repetir <kbd>C</kbd> confere <kbd>T</kbd> trocar <kbd>J</kbd> próximo <kbd>K</kbd> anterior</p>
      <Technical><p>Item <code>{selected.id}</code></p><p>As decisões ficam em <code>review/listen-decisions.json</code>. O plano do anúncio e o vídeo não mudam aqui.</p></Technical>
    </article>}
  </>
}
