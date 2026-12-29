import { useCallback, useState } from 'react'
import { activityEnabled, setActivityEnabled, useActivityReport } from './editorActivity'
import type { ActivityReport, ActivitySurface } from './editorActivity'
import './EditorActivityStatus.css'

function clock(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  return minutes < 60 ? `${minutes} min ${Math.floor(seconds % 60)} s` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

export default function EditorActivityStatus({ surface, projectId, open }: {
  surface: ActivitySurface; projectId: string
  /** Starts open, where it is the only thing on the panel. */
  open?: boolean
}) {
  const source = useActivityReport(surface, projectId)
  const [report, setReport] = useState<ActivityReport>()
  const [error, setError] = useState('')
  const [enabled, setEnabled] = useState(activityEnabled)

  const load = useCallback(async () => {
    try { setReport(await source.read()); setError('') }
    catch (reason) { setError((reason as Error).message) }
  }, [source])

  return <details className="editor-activity" open={open} onToggle={event => { if (event.currentTarget.open) void load() }}>
    <summary>Tempo de edição</summary>
    {error && <p role="alert">{error}</p>}
    {!report && !error && <p role="status">Consultando a atividade registrada…</p>}
    {report && <dl>
      <div><dt>Tempo ativo</dt><dd>{clock(report.totals.activeSeconds)}</dd></div>
      <div><dt>Ocioso (pausas acima de {report.idleLimitSeconds} s)</dt><dd>{clock(report.totals.idleSeconds)}</dd></div>
      <div><dt>Comandos</dt><dd>{report.totals.commands}</dd></div>
      <div><dt>Intervenções em revisão de agente</dt><dd>{report.totals.interventions}</dd></div>
      <div><dt>Desfazer</dt><dd>{report.totals.undos}</dd></div>
      <div><dt>Recusas</dt><dd>{report.totals.refusals}</dd></div>
    </dl>}
    <div className="editor-activity-actions">
      <button type="button" onClick={() => void load()}>Atualizar tempo</button>
      <a href={source.textUrl} target="_blank" rel="noreferrer">Relatório em texto</a>
      <a href={source.jsonUrl} target="_blank" rel="noreferrer">Relatório em JSON</a>
    </div>
    <label><input type="checkbox" checked={enabled} onChange={event => {
      setActivityEnabled(event.target.checked)
      setEnabled(event.target.checked)
    }} /> Registrar a minha atividade neste editor</label>
    <small>Só horários e nomes de comandos, guardados neste computador. Desligue quando um agente operar o navegador.</small>
  </details>
}
