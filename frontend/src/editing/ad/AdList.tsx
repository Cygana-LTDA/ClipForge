import { useEffect, useRef } from 'react'
import { plainAdDocument } from '../../shared/plainAdReason'
import { adPath, adsAnchor } from '../../shared/navigation'
import type { VerticalAdSummary } from './adApi'
import { Technical, Trouble } from './AdParts'
import type { Ads } from './useAds'
import './ad.css'

/** What there is to hear in an ad, in one line. */
function listeningText({ listening }: VerticalAdSummary) {
  if (listening?.error) return { text: 'A escuta não abriu', bad: true }
  if (!listening?.total) return { text: 'Nada para ouvir' }
  return listening.pending > 0 ? { text: `${listening.pending} de ${listening.total} a decidir`, warn: true } : { text: 'Escuta decidida' }
}

/** The vertical ads, on the entry of Edição. One whose plan does not open stays in the list, so it can be corrected. */
export default function AdList({ ads, problem, reading, readAgain }: Ads) {
  const section = useRef<HTMLElement>(null)
  useEffect(() => { if (ads && window.location.hash === `#${adsAnchor}`) section.current?.scrollIntoView({ block: 'start' }) }, [ads])
  return <section className="editing-sources" id={adsAnchor} ref={section} aria-labelledby="editing-ads-title">
    <header><h2 id="editing-ads-title">Anúncios verticais</h2><button type="button" className="mini-button" aria-disabled={reading || undefined} onClick={() => { if (!reading) readAgain() }}>{reading ? 'Lendo…' : 'Atualizar'}</button></header>
    {!ads && !problem && <p className="workspace-loading" role="status">Carregando anúncios…</p>}
    {problem && <Trouble said={problem} onAgain={readAgain} />}
    {ads?.length === 0 && <><p>Nenhum anúncio ainda. Peça ao agente: «monte um anúncio vertical».</p>
      <Technical><p>Cada anúncio é uma pasta com <code>edit.json</code> em <code>artifacts/vertical-ad</code> (<code>VerticalAds:WorkspaceRoot</code>). Pastas que começam com <code>_</code> ficam de fora.</p></Technical></>}
    {!!ads?.length && <ul>{ads.map(ad => {
      const listening = listeningText(ad)
      const has = [ad.hasSpeakerMap && 'Mapa de vozes', ad.hasPreview && 'Folha de quadros', ad.hasStems && 'Dá para trocar só a música'].filter(Boolean)
      const technical = ad.error ?? ad.listening?.error
      return <li key={ad.slug}>
        <a href={adPath(ad.slug)}>
          <span><strong>{ad.title ?? ad.slug}</strong><small>{ad.error ? plainAdDocument.plan : [ad.brand, ...has].filter(Boolean).join(' · ')}</small></span>
          {ad.error ? <small data-bad>Não pode ser lido</small> : <small>{ad.outputExists ? 'Vídeo pronto' : 'Sem vídeo ainda'}<br /><span data-bad={listening.bad} data-warn={listening.warn}>{listening.text}</span></small>}
          <span aria-hidden="true">→</span>
        </a>
        {technical && <Technical><p>{ad.slug}: {technical}</p></Technical>}
      </li>
    })}</ul>}
  </section>
}
