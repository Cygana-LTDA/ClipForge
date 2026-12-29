import { useEffect, useState } from 'react'

const API = (import.meta.env.VITE_CLIPFORGE_API_URL || 'http://127.0.0.1:5187/api').replace(/\/$/, '')

type Proposal = {
  projectId: string; projectName: string; transcriptRevisionId?: string; eligible: boolean; reason: string; lastExternalBatchAt?: string
}
type VersionMetrics = {
  skillVersion: string; rubricVersion: string; candidateCount: number; approvedCount: number; rejectedCount: number
  meanCompleteness: number; meanHookStrength: number; meanPayoff: number; meanBoundaryQuality: number
  redundancyRate?: number; meanAbsoluteStartAdjustmentSeconds?: number; meanAbsoluteEndAdjustmentSeconds?: number
}
type QualityReport = { cohort: string; candidateCount: number; projectCount: number; isPairedVersionComparison: boolean; versions: VersionMetrics[]; warnings: string[] }

export default function AutomationPanel({ clipIds }: { clipIds: string[] }) {
  const [proposals, setProposals] = useState<Proposal[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [approved, setApproved] = useState(false)
  const [purpose, setPurpose] = useState('')
  const [cohort, setCohort] = useState('p3-pilot-v1')
  const [report, setReport] = useState<QualityReport | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [sandboxConfirmed, setSandboxConfirmed] = useState(false)

  useEffect(() => {
    void fetch(`${API}/editorial-preparation/proposals`).then(async response => {
      if (!response.ok) throw new Error('Não foi possível carregar a lista de projetos.')
      setProposals(await response.json() as Proposal[])
    }).catch(reason => setError((reason as Error).message))
  }, [])

  async function prepare() {
    setBusy(true); setError(''); setMessage('')
    try {
      const response = await fetch(`${API}/editorial-preparation/batches`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ projectIds: selected, approvedByUser: approved, purpose: purpose || null })
      })
      if (!response.ok) {
        const body = await response.json().catch(() => ({})) as { error?: string }
        throw new Error(body.error || 'Não foi possível preparar os arquivos.')
      }
      const url = URL.createObjectURL(await response.blob())
      const link = window.document.createElement('a'); link.href = url
      link.download = response.headers.get('content-disposition')?.match(/filename="?([^";]+)"?/)?.[1] || 'clipforge-editorial-batch.zip'
      link.click(); URL.revokeObjectURL(url)
      setMessage(`Arquivo pronto com ${selected.length === 1 ? '1 projeto' : `${selected.length} projetos`}. Nada foi publicado nem enviado.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function importPerformance(file: File) {
    setBusy(true); setError(''); setMessage('')
    try {
      const response = await fetch(`${API}/performance-imports`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: await file.text()
      })
      const body = await response.json() as { error?: string; observationCount?: number; alreadyImported?: boolean }
      if (!response.ok) throw new Error(body.error || 'Não foi possível ler os resultados.')
      setMessage(body.alreadyImported ? 'Este arquivo já tinha sido trazido.' : `${body.observationCount === 1 ? '1 resultado ligado ao seu corte' : `${body.observationCount} resultados ligados aos cortes`}.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function loadQualityReport() {
    setBusy(true); setError('')
    try {
      const response = await fetch(`${API}/editorial-quality/cohorts/${encodeURIComponent(cohort)}`)
      const body = await response.json() as QualityReport & { error?: string }
      if (!response.ok) throw new Error(body.error || 'Não foi possível fazer a conta.')
      setReport(body)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function generateSandboxPerformance() {
    setBusy(true); setError(''); setMessage('')
    try {
      const response = await fetch(`${API}/test-providers/sandbox/performance-imports`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ clipIds, testModeConfirmed: sandboxConfirmed, scenario: 'baseline' })
      })
      const body = await response.json() as { error?: string; observationCount?: number; alreadyImported?: boolean; provider?: string; synthetic?: boolean }
      if (!response.ok) throw new Error(body.error || 'Não foi possível gerar os números de teste.')
      setMessage(body.alreadyImported
        ? 'Os números de teste já estavam aqui.'
        : `${body.observationCount === 1 ? '1 número de teste criado' : `${body.observationCount} números de teste criados`}. Não são reais.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  return <section className="card automation-panel">
    <div><h2>Resultados</h2><p>Traga os números dos cortes que você publicou. Nada é publicado daqui.</p></div>
    {error && <div className="notice error" role="alert">{error}</div>}{message && <div className="notice" role="status">{message}</div>}
    <div className="automation-actions">
      <label className="primary performance-upload">Trazer os números<input type="file" accept="application/json,.json" disabled={busy} onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; if (file) void importPerformance(file) }}/></label>
    </div>
    <section className="automation-part"><h3>Baixar a fala de vários projetos</h3>
      <div className="proposal-list">{proposals.map(item => <label className={!item.eligible ? 'disabled' : ''} key={item.projectId}><input type="checkbox" disabled={!item.eligible || busy} checked={selected.includes(item.projectId)} onChange={event => setSelected(current => event.target.checked ? [...current, item.projectId] : current.filter(id => id !== item.projectId))}/><span><b>{item.projectName}</b><small>{item.reason}{item.lastExternalBatchAt ? ` Última vez: ${new Date(item.lastExternalBatchAt).toLocaleDateString('pt-BR')}.` : ''}</small></span></label>)}{!proposals.length && <p>Nenhum projeto para baixar.</p>}</div>
      <label>Para quê<textarea maxLength={500} value={purpose} onChange={event => setPurpose(event.target.value)} placeholder="Se quiser, escreva o objetivo"/></label>
      <label className="check"><input type="checkbox" checked={approved} onChange={event => setApproved(event.target.checked)}/><span>Pode preparar estes arquivos</span></label>
      <button className="secondary" type="button" disabled={busy || !approved || selected.length === 0} onClick={prepare}>Baixar os escolhidos</button>
    </section>
    <section className="automation-part quality-report"><h3>Como foram as suas avaliações</h3>
      <div className="quality-report-head"><label>Grupo de comparação<input value={cohort} onChange={event => setCohort(event.target.value)}/></label><button className="secondary" type="button" disabled={busy || !cohort} onClick={loadQualityReport}>Fazer a conta</button></div>
      {report && <><p>{report.candidateCount === 1 ? '1 sugestão' : `${report.candidateCount} sugestões`} · {report.projectCount === 1 ? '1 vídeo' : `${report.projectCount} vídeos`} · {report.isPairedVersionComparison ? 'os mesmos vídeos em cada versão' : 'cada versão com vídeos diferentes'}</p>
        <div>{report.versions.map(version => <article key={`${version.skillVersion}-${version.rubricVersion}`}><b>Instruções {version.skillVersion}</b><small>{version.candidateCount} sugestões · {version.approvedCount} aprovadas · {version.rejectedCount} recusadas</small><span>Completo {version.meanCompleteness.toFixed(2)} · Começo {version.meanHookStrength.toFixed(2)} · Conclusão {version.meanPayoff.toFixed(2)} · Pontas {version.meanBoundaryQuality.toFixed(2)}</span><span>Repetidas {version.redundancyRate == null ? 'sem conta' : `${(version.redundancyRate * 100).toFixed(1)}%`} · Ajuste no início e no fim {version.meanAbsoluteStartAdjustmentSeconds?.toFixed(2) ?? '–'} s / {version.meanAbsoluteEndAdjustmentSeconds?.toFixed(2) ?? '–'} s</span></article>)}</div>
        {report.warnings.map(warning => <small className="quality-warning" key={warning}>{warning}</small>)}</>}
    </section>
    <details className="technical"><summary>Detalhes técnicos</summary>
      <p>Números inventados, só para testar o programa. Ficam marcados como teste.</p>
      <label className="check"><input type="checkbox" checked={sandboxConfirmed} onChange={event => setSandboxConfirmed(event.target.checked)}/><span>Sei que não são reais</span></label>
      <button className="secondary" type="button" disabled={busy || !sandboxConfirmed || clipIds.length === 0} onClick={generateSandboxPerformance}>Criar números de teste ({clipIds.length})</button>
    </details>
  </section>
}
