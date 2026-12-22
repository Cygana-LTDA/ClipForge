import type { ValidationIssue } from '@clipforge/animation'

/**
 * Validation and static lint results. Errors block saving and rendering;
 * warnings (`severity: warning`, e.g. reading speed, duration over Reels) are
 * the subjective lint rules and only inform. Clicking an issue focuses the
 * field its JSON Pointer names.
 */

export type ServerCheck = {
  /** The exact text the API validated. */
  text: string
  source: 'validate' | 'save'
  issues: ValidationIssue[]
  valid: boolean
}

const key = (issue: ValidationIssue) => issue.severity + ' ' + issue.code + ' ' + issue.path

/**
 * Validation and layout-lint issues share this list. Lint issues (API
 * `lint.*` codes) also carry `frame`, the frame of the worst occurrence.
 */
export function IssueItems({ issues, onFocus }: { issues: (ValidationIssue & { frame?: number | null })[]; onFocus: (issue: ValidationIssue) => void }) {
  return <ul className="animation-issues">
    {issues.map((issue, index) => <li key={index} data-severity={issue.severity}>
      <button type="button" onClick={() => onFocus(issue)}>
        <span className="animation-issue-head">
          <span className="animation-badge" data-status={issue.severity === 'error' ? 'failed' : 'queued'}>{issue.severity === 'error' ? 'erro' : 'aviso'}</span>
          <code>{issue.code}</code>
          <code className="animation-muted">{issue.path || '(raiz)'}</code>
          {issue.frame != null && <span className="animation-muted">quadro {issue.frame}</span>}
        </span>
        <span>{issue.message}</span>
        {issue.hint && <span className="animation-muted">Dica: {issue.hint}</span>}
        {/* The API serializes absent fields as null; the TS validator omits them. */}
        {(issue.expected != null || issue.actual != null) && <span className="animation-muted">
          {issue.expected != null && <>esperado <code>{JSON.stringify(issue.expected)}</code> </>}
          {issue.actual != null && <>recebido <code>{JSON.stringify(issue.actual)}</code></>}
        </span>}
      </button>
    </li>)}
  </ul>
}

type Props = {
  localIssues: ValidationIssue[] | null
  /** Static checks of the drawing (compositionIssues): shown with the warnings, never compared with the API's validator. */
  drawingIssues: ValidationIssue[]
  serverCheck: ServerCheck | null
  currentText: string
  checking: boolean
  serverError: string
  onServerCheck: () => void
  onFocus: (issue: ValidationIssue) => void
  /** The document uses narration or assets, which only the API can resolve. */
  needsServer: boolean
}

export default function ValidationPanel({ localIssues, drawingIssues, serverCheck, currentText, checking, serverError, onServerCheck, onFocus, needsServer }: Props) {
  const errors = localIssues?.filter(issue => issue.severity === 'error') ?? []
  const warnings = [...(localIssues ?? []), ...drawingIssues].filter(issue => issue.severity === 'warning')
  const serverFresh = serverCheck && serverCheck.text === currentText
  // The TS and C# validators must give the same (severity, code, path) set for
  // the same document; a divergence is a validator bug worth reporting.
  const agree = serverFresh && localIssues
    ? [...new Set(serverCheck.issues.map(key))].sort().join('|') === [...new Set(localIssues.map(key))].sort().join('|')
    : null

  return <section className="animation-panel" aria-labelledby="animation-validation-title">
    <h2 id="animation-validation-title">Validação e lint</h2>
    {localIssues === null
      ? <p role="status" className="animation-muted">Carregando o manifesto para validar…</p>
      : <p role="status" className={errors.length ? 'animation-error' : 'animation-ok'}>
        {errors.length ? errors.length + (errors.length === 1 ? ' erro bloqueia' : ' erros bloqueiam') + ' o documento' : 'Documento válido no validador local'}
        {warnings.length ? ' · ' + warnings.length + (warnings.length === 1 ? ' aviso' : ' avisos') : ''}
      </p>}
    {needsServer && <p className="animation-note">Narração, transcrição, trilhas e assets só existem na API: o validador local não os enxerga. Use "Validar na API" para o resultado definitivo.</p>}
    {errors.length > 0 && <IssueItems issues={errors} onFocus={onFocus} />}
    {warnings.length > 0 && <>
      <h3>Avisos</h3>
      <IssueItems issues={warnings} onFocus={onFocus} />
    </>}
    <div className="animation-row">
      <button type="button" disabled={checking} onClick={onServerCheck}>{checking ? 'Validando na API…' : 'Validar na API'}</button>
      {agree === true && <span className="animation-ok">Validador local e da API concordam.</span>}
      {agree === false && <span className="animation-error">O validador local e o da API divergem neste documento.</span>}
    </div>
    {serverError && <p role="alert" className="animation-error">{serverError}</p>}
    {serverCheck && <div className="animation-server-issues">
      <h3>{serverCheck.source === 'save' ? 'Recusa da API ao salvar (422)' : 'Resultado da API'}{serverFresh ? '' : ' · de uma versão anterior do texto'}</h3>
      {serverCheck.issues.length === 0
        ? <p className="animation-ok">{serverCheck.valid ? 'Válido, sem avisos.' : 'Inválido.'}</p>
        : <IssueItems issues={serverCheck.issues} onFocus={onFocus} />}
    </div>}
    <details className="animation-lint-pending">
      <summary>Lint de layout (§6.10) fica no painel de render</summary>
      <p className="animation-muted">Área segura, tamanho mínimo, contraste, estouro de texto, flash e trecho estático são medidos no navegador sobre a revisão salva: use "Rodar lint" no painel de render. Erros de lint bloqueiam só o render de entrega; o rascunho continua liberado.</p>
    </details>
  </section>
}
