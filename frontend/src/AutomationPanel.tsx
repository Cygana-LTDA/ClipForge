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
      if (!response.ok) throw new Error('Não foi possível carregar propostas editoriais.')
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
        throw new Error(body.error || 'Falha ao preparar lote.')
      }
      const url = URL.createObjectURL(await response.blob())
      const link = window.document.createElement('a'); link.href = url
      link.download = response.headers.get('content-disposition')?.match(/filename="?([^";]+)"?/)?.[1] || 'clipforge-editorial-batch.zip'
      link.click(); URL.revokeObjectURL(url)
      setMessage(`Lote preparado com ${selected.length} projeto(s). Nenhuma análise ou publicação externa foi iniciada.`)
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
      if (!response.ok) throw new Error(body.error || 'Falha ao importar métricas.')
      setMessage(body.alreadyImported ? 'Este arquivo de métricas já estava registrado.' : `${body.observationCount} observação(ões) de desempenho vinculada(s) aos cortes.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  async function loadQualityReport() {
    setBusy(true); setError('')
    try {
      const response = await fetch(`${API}/editorial-quality/cohorts/${encodeURIComponent(cohort)}`)
      const body = await response.json() as QualityReport & { error?: string }
      if (!response.ok) throw new Error(body.error || 'Falha ao carregar métricas editoriais.')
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
      if (!response.ok) throw new Error(body.error || 'Falha ao gerar métricas sandbox.')
      setMessage(body.alreadyImported
        ? 'As métricas sintéticas sandbox deste cenário já estavam registradas.'
        : `${body.observationCount} observação(ões) sintética(s) criadas pelo provedor sandbox-test.`)
    } catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  return <section className="card automation-panel">
    <div><span className="section-kicker">P5 · AUTOMAÇÃO COM APROVAÇÃO</span><h2>Preparação editorial e desempenho</h2><p>Prepare pacotes em lote, importe métricas reais por arquivo ou gere dados sintéticos locais. O ClipForge não publica conteúdo nesta área.</p></div>
    {error && <div className="notice error">{error}</div>}{message && <div className="notice">{message}</div>}
    <div className="quality-report"><div className="quality-report-head"><label>Coorte P3<input value={cohort} onChange={event => setCohort(event.target.value)}/></label><button className="secondary" disabled={busy || !cohort} onClick={loadQualityReport}>Calcular métricas</button></div>{report && <><p>{report.candidateCount} candidatos · {report.projectCount} vídeos · {report.isPairedVersionComparison ? 'comparação pareada' : 'comparação ainda não pareada'}</p><div>{report.versions.map(version => <article key={`${version.skillVersion}-${version.rubricVersion}`}><b>Skill {version.skillVersion}</b><small>{version.candidateCount} candidatos · {version.approvedCount} aprovados · {version.rejectedCount} rejeitados</small><span>Completude {version.meanCompleteness.toFixed(2)} · Gancho {version.meanHookStrength.toFixed(2)} · Payoff {version.meanPayoff.toFixed(2)} · Bordas {version.meanBoundaryQuality.toFixed(2)}</span><span>Redundância {version.redundancyRate == null ? 'n/d' : `${(version.redundancyRate * 100).toFixed(1)}%`} · Ajustes início/fim {version.meanAbsoluteStartAdjustmentSeconds?.toFixed(2) ?? 'n/d'}s / {version.meanAbsoluteEndAdjustmentSeconds?.toFixed(2) ?? 'n/d'}s</span></article>)}</div>{report.warnings.map(warning => <small className="quality-warning" key={warning}>{warning}</small>)}</>}</div>
    <div className="automation-grid"><div><h3>Projetos elegíveis</h3><div className="proposal-list">{proposals.map(item => <label className={!item.eligible ? 'disabled' : ''} key={item.projectId}><input type="checkbox" disabled={!item.eligible || busy} checked={selected.includes(item.projectId)} onChange={event => setSelected(current => event.target.checked ? [...current, item.projectId] : current.filter(id => id !== item.projectId))}/><span><b>{item.projectName}</b><small>{item.reason}{item.lastExternalBatchAt ? ` Último lote: ${new Date(item.lastExternalBatchAt).toLocaleDateString('pt-BR')}.` : ''}</small></span></label>)}</div></div><div className="automation-actions"><label>Objetivo do lote<textarea maxLength={500} value={purpose} onChange={event => setPurpose(event.target.value)} placeholder="Ex.: comparar Skill 1.1.0 na coorte p3-pilot-v1"/></label><label className="check"><input type="checkbox" checked={approved} onChange={event => setApproved(event.target.checked)}/><span>Aprovo preparar estes pacotes</span></label><button className="primary" disabled={busy || !approved || selected.length === 0} onClick={prepare}>Baixar lote aprovado</button><label className="secondary performance-upload">Importar métricas reais<input type="file" accept="application/json,.json" disabled={busy} onChange={event => { const file = event.target.files?.[0]; event.target.value = ''; if (file) void importPerformance(file) }}/></label><label className="check"><input type="checkbox" checked={sandboxConfirmed} onChange={event => setSandboxConfirmed(event.target.checked)}/><span>Confirmo que o provedor sandbox-test gera métricas sintéticas</span></label><button className="secondary" disabled={busy || !sandboxConfirmed || clipIds.length === 0} onClick={generateSandboxPerformance}>Gerar métricas sandbox ({clipIds.length})</button></div></div>
  </section>
}
