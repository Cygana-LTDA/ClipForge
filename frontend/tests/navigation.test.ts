import assert from 'node:assert/strict'
import test from 'node:test'
import { adPath, keepWork, movedAd, resolveRoute, staysOnPage, subscribeLocation, workspacePaths } from '../src/shared/navigation.ts'

const mine = '/editing/11111111-1111-4111-8111-111111111111'

test('an ad opens in Edição, and the addresses of the old screen lead to the same place', () => {
  const ad = { section: 'editing', ad: 'oferta de janeiro' }
  assert.deepEqual([resolveRoute(adPath(ad.ad)), resolveRoute('/vertical-ads/oferta%20de%20janeiro/'), resolveRoute('/vertical-ads')], [ad, ad, { section: 'editing' }])
  assert.deepEqual(resolveRoute('/vertical-ads/%E0%A4%A'), { section: 'missing' })
  assert.equal(movedAd('http://app/vertical-ads/oferta%20de%20janeiro?aba=trilha'), `${adPath(ad.ad)}?aba=trilha`)
  assert.equal(movedAd('http://app/vertical-ads'), '/editing#anuncios')
  for (const other of ['/editing', adPath('x'), '/vertical-adsx']) assert.equal(movedAd(`http://app${other}`), undefined)
  assert.ok(!Object.values<string>(workspacePaths).includes('/vertical-ads'), 'o menu ainda tem os anúncios')
})

/** A window with a history of its own: the page of the other tests is a file, and cannot go to another path. */
class Tab extends EventTarget {
  entries = ['http://app/']
  at = 0
  location = { tab: this as Tab, get href() { return this.tab.entries[this.tab.at] } }
  history = {
    pushState: (_: unknown, __: string, to: string) => { const next = new URL(to, this.location.href).href; this.entries.splice(++this.at, Infinity, next) },
    back: () => { this.at--; this.dispatchEvent(new Event('popstate')) },
  }
  /** As a link of the app does. */
  goTo(to: string) { this.history.pushState(null, '', to); this.dispatchEvent(new Event('clipforge:navigation')) }
}

test('«Voltar» to any other page asks while something waits, and to the same one does not', () => {
  const tab = new Tab()
  Object.assign(globalThis, { window: tab })
  const seen: string[] = []
  const stop = subscribeLocation(() => seen.push(tab.location.href))
  for (const [before, now, asks] of [
    ['/', mine, true], ['/motion', mine, true], ['/editing/22222222-2222-4222-8222-222222222222', mine, true],
    [`${mine}#editing-color`, `${mine}#editing-sequence`, false], ['/', mine.replace('editing', 'projects'), true], [mine, mine.replace('editing', 'projects'), false],
  ] as const) {
    tab.goTo(before)
    tab.goTo(now)
    let asked = 0
    const release = keepWork({ keeps: to => staysOnPage(to, mine), ask: () => { asked++ } })
    seen.length = 0
    tab.history.back()
    const at = new URL(asks ? now : before, 'http://app').href
    assert.deepEqual([asked, tab.location.href, seen], [Number(asks), at, asks ? [] : [at]], `de ${now} para ${before}`)
    release()
  }
  stop()
})
