import { useEffect, useState } from 'react'
import type { ManifestBrand } from '@clipforge/animation'
import { animationApi, errorText, isAbort } from './animationApi'
import { isHexColor, motionValueLabel, parseBrandGuide } from './animationExchange'
import type { BrandGuide } from './animationExchange'
import { loadBrandFonts } from './brandFonts'

/**
 * Read-only panel of the brand and motion guide of a kit (`GET /brands/{brand}/guide`,
 * `clipforge.animation-brand-guide` v1): tone, do and don't, pacing, color and font tokens with a swatch or a sample
 * in the kit's own font, motion tokens and when to use each template. The values come from the brand code through
 * the API; this panel never edits them. Fonts are the kit files checked by SHA-256 (as in the Player): a font that
 * does not load shows its error instead of a stand-in family.
 */

function List({ title, items }: { title: string; items: string[] }) {
  return <section className="animation-guide-block">
    <h3>{title}</h3>
    <ul>{items.map((item, index) => <li key={index}>{item}</li>)}</ul>
  </section>
}

function Fonts({ guide, brand }: { guide: BrandGuide; brand: ManifestBrand | undefined }) {
  const [state, setState] = useState<{ brand: string; families?: Record<string, string>; error?: string } | null>(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (!brand) return
    let cancelled = false
    loadBrandFonts(brand)
      .then(families => { if (!cancelled) setState({ brand: brand.id, families }) })
      .catch(err => { if (!cancelled) setState({ brand: brand.id, error: errorText(err) }) })
    return () => { cancelled = true }
  }, [brand, attempt])
  const mine = state && brand && state.brand === brand.id ? state : null

  return <section className="animation-guide-block">
    <h3>Fontes</h3>
    {!brand && <p className="animation-muted">A marca não está no catálogo do Studio: sem amostra das fontes.</p>}
    {brand && !mine && <p role="status" className="animation-muted">Carregando as fontes da marca…</p>}
    {mine?.error && <p role="alert" className="animation-error">{mine.error} <button type="button" onClick={() => setAttempt(n => n + 1)}>Tentar de novo</button></p>}
    <ul className="animation-guide-tokens">
      {guide.fonts.map(font => <li key={font.token}>
        <div className="animation-font-sample" style={mine?.families ? { fontFamily: '"' + font.family + '"' } : undefined} aria-label={'Amostra da fonte ' + font.token}>
          {mine?.families ? 'Aa — Texto de exemplo 0123456789' : '—'}
        </div>
        <div><code>{font.token}</code> <strong>{font.family}</strong> <span className="animation-muted">peso {font.weight.min}–{font.weight.max}</span></div>
        <div className="animation-muted">{font.use}</div>
      </li>)}
    </ul>
  </section>
}

export default function BrandGuidePanel({ brands, initialBrand }: { brands: ManifestBrand[]; initialBrand: string | undefined }) {
  const [chosen, setChosen] = useState<string | null>(null)
  const brandId = chosen ?? (initialBrand && brands.some(item => item.id === initialBrand) ? initialBrand : brands[0]?.id)
  const [result, setResult] = useState<{ brand: string; guide?: BrandGuide; error?: string } | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!brandId) return
    const controller = new AbortController()
    animationApi.brandGuide(brandId, controller.signal)
      .then(raw => setResult({ brand: brandId, guide: parseBrandGuide(raw) }))
      .catch(err => { if (!isAbort(err)) setResult({ brand: brandId, error: errorText(err) }) })
    return () => controller.abort()
  }, [brandId, attempt])

  const mine = result && result.brand === brandId ? result : null
  const guide = mine?.guide
  const manifestBrand = brands.find(item => item.id === brandId)

  return <div className="animation-props animation-guide">
    <label className="animation-field">
      <span className="animation-field-label">Guia da marca</span>
      <select value={brandId ?? ''} onChange={event => setChosen(event.target.value)} disabled={brands.length === 0}>
        {brands.map(item => <option key={item.id} value={item.id}>{item.name} ({item.id})</option>)}
      </select>
      <span className="animation-muted">Leia antes de animar: tom, ritmo, quando usar cada token e cada template. Os valores vêm do código da marca; o guia não é editável aqui.</span>
    </label>
    {brands.length === 0 && <p className="animation-muted">O catálogo de marcas ainda não carregou.</p>}
    {brandId && !mine && <p role="status" className="animation-muted">Carregando o guia da marca…</p>}
    {mine?.error && <p role="alert" className="animation-error">{mine.error} <button type="button" onClick={() => { setResult(null); setAttempt(n => n + 1) }}>Tentar de novo</button></p>}
    {guide && <>
      <section className="animation-guide-block">
        <h3>{guide.name}</h3>
        <p>{guide.summary}</p>
      </section>
      <List title="Tom" items={guide.tone} />
      <div className="animation-guide-pair">
        <List title="Faça" items={guide.do} />
        <List title="Não faça" items={guide.dont} />
      </div>
      <List title="Ritmo" items={guide.pacing} />
      <section className="animation-guide-block">
        <h3>Cores</h3>
        <ul className="animation-guide-tokens">
          {guide.colors.map(color => <li key={color.token}>
            <div className="animation-swatch" style={isHexColor(color.value) ? { background: color.value } : undefined} role="img" aria-label={'Amostra da cor ' + color.token + ' ' + color.value} />
            <div><code>{color.token}</code> <span className="animation-muted">{color.value}</span></div>
            <div className="animation-muted">{color.use}</div>
          </li>)}
        </ul>
      </section>
      <Fonts guide={guide} brand={manifestBrand} />
      <section className="animation-guide-block">
        <h3>Movimento</h3>
        <ul className="animation-guide-tokens">
          {guide.motion.map(item => <li key={item.token}>
            <div><code>{item.token}</code> <span className="animation-muted">{motionValueLabel(item.token, item.value)}</span></div>
            <div className="animation-muted">{item.use}</div>
          </li>)}
        </ul>
      </section>
      <section className="animation-guide-block">
        <h3>Templates: quando usar</h3>
        <ul className="animation-guide-tokens">
          {guide.templates.map(template => <li key={template.id}>
            <div><strong>{template.name}</strong> <code>{template.id}</code> <span className="animation-muted">v{template.versions.join(', v')}</span></div>
            <div className="animation-muted">{template.use}</div>
          </li>)}
        </ul>
      </section>
      <details>
        <summary>Fontes do guia ({guide.sources.length})</summary>
        <ul>{guide.sources.map(source => <li key={source}><code>{source}</code></li>)}</ul>
      </details>
    </>}
  </div>
}
