# Planejamento pela API e pelo navegador

A API padrão está em `http://127.0.0.1:5187/api`. Nas rotas abaixo, `P` é `/video-plans`.

| Método e rota relativa | Uso |
| --- | --- |
| GET `/health` | Confirma a instância. |
| GET `P` | Lista pautas com `q`, `status`, `series`, `targetFrom` e `targetTo` opcionais. Datas usam `YYYY-MM-DD`. |
| GET `P/{id}` | Detalhe com `currentRevision`, `revisions`, `audit`, `link`, `pendingChecklist`, `capabilities` e `handoffBlockers`. |
| GET `P/{id}/revisions/{revisionId}` | Documento de uma revisão, recuperável por ID estável. |
| GET `P/{id}/context` | Contexto Markdown da pauta. |
| GET `P/{id}/package` | `clipforge.video-plan-package` v1 em JSON. |
| POST `P` | Cria com `{document, actor}`. `title` e `theme` iniciam uma ideia. |
| POST `P/{id}/revisions` | Salva uma nova revisão com `{expectedRevisionId, document, actor}`. |
| POST `P/{id}/package/preview` | Valida `{package, actor?}`, lista mudanças e emite `previewToken`. |
| POST `P/{id}/package/apply` | Aplica `{package, previewToken, actor}`. |
| POST `P/{id}/theme-review` | Decisão humana com `{expectedRevisionId, decision, confirmed, reason?, actor?}`. |
| POST `P/{id}/handoff` | Encaminhamento humano com `{expectedRevisionId, confirmed, actor?}`. |
| GET `/production-projects/{id}/video-plan` | Pauta e revisão usadas no encaminhamento. |

Nas mutações, `Idempotency-Key` identifica a intenção. O replay bem-sucedido devolve o detalhe da pauta. Ações de auditoria incluem `create_plan`, `revise_plan`, `apply_package`, `approve_theme`, `reject_theme`, `handoff` e `recover_handoff`. A mesma revisão encaminhada recupera o vínculo existente. Uma revisão posterior da pauta mantém o vínculo com a revisão já encaminhada. A intenção original continua reexecutável pela chave original.

O documento de planejamento aceita os estados `idea`, `planning`, `ready_for_review` e `archived`. A presença de vínculo de produção projeta `in_production` enquanto a pauta estiver aberta. Cada material e pendência precisa de um UUID estável ao longo das revisões. Para um link, `reference` é uma URL HTTP(S). Para arquivo local, é o caminho referencial. O briefing criado no encaminhamento requer público e duração em segundos e usa o formato `16:9` e o idioma `en`. Pauta e rascunho aceitam outros idiomas durante o planejamento.

O pacote tem `contract`, `version`, `planId`, `expectedRevisionId` e `document`. Use a exportação como envelope e mantenha ID e revisão intocados ao preparar alterações. Cópias de campo omitidas em um documento completo podem desaparecer na nova revisão. Confira a prévia e o documento atual antes de aplicar. A API valida propriedades, tipo dos dados e identidade da pauta. Se houver perda de resposta, tente o replay do corpo exato antes de gerar um novo token. Em caso de versão incompatível, pare e peça um pacote compatível.

## PowerShell

Resolva a instância autorizada. O primeiro exemplo só consulta. Grave saídas em caminhos escolhidos pelo usuário quando a tarefa pedir arquivos locais.

```powershell
$plannerApi = 'http://127.0.0.1:5187/api'
$plans = "$plannerApi/video-plans"
Invoke-RestMethod "$plannerApi/health"
$search = [uri]::EscapeDataString('tema da pauta')
Invoke-RestMethod "${plans}?q=$search"
$planId = '<id confirmado da pauta>'
$detail = Invoke-RestMethod "$plans/$planId"
$detail | Select-Object id, currentRevisionId, status, capabilities, pendingChecklist, handoffBlockers
$package = Invoke-RestMethod "$plans/$planId/package"
if ($package.contract -ne 'clipforge.video-plan-package' -or $package.version -ne 1) {
    throw 'Versão de pacote incompatível.'
}
$markdown = (Invoke-WebRequest "$plans/$planId/context").Content
```

O exemplo a seguir mostra uma alteração autorizada de notas. Use o texto da tarefa. Mantenha `$body`, `$key`, o método e a rota no registro da execução antes do apply. O `dry-run` termina após a consulta de prévia.

```powershell
$key = [guid]::NewGuid().ToString()
$actor = @{
    requestId = $key
    agentRunId = [guid]::NewGuid().ToString()
    skill = 'clipforge-video-planner'
    skillVersion = '1.0.0'
}
$package.document.notes = 'Nota autorizada para esta pauta.'
$previewBody = @{ package = $package; actor = $actor } | ConvertTo-Json -Depth 20 -Compress
$preview = Invoke-RestMethod "$plans/$planId/package/preview" -Method Post -ContentType 'application/json' -Body $previewBody
$preview.changes
```

Após autorização para a escrita:

```powershell
$applyRoute = "$plans/$planId/package/apply"
$body = @{ package = $package; previewToken = $preview.previewToken; actor = $actor } | ConvertTo-Json -Depth 20 -Compress
$headers = @{ 'Idempotency-Key' = $key }
$receipt = Invoke-RestMethod $applyRoute -Method Post -ContentType 'application/json' -Body $body -Headers $headers
$readback = Invoke-RestMethod "$plans/$($receipt.id)"
$entry = $readback.audit | Where-Object { $_.requestId -eq $key -and $_.action -eq 'apply_package' }
if (-not $entry) { throw 'A auditoria ainda não confirmou o pedido.' }
Invoke-RestMethod "$plans/$planId/revisions/$($entry.revisionId)"
```

Para iniciar uma pauta, use a mesma construção de chave/ator com `POST P`, enviando `{document:{title,theme},actor}`. Em `dry-run`, use `POST P?dryRun=true`. Para edição direta, use o documento lido, altere os campos autorizados, envie `{expectedRevisionId,document,actor}` em `/revisions` e verifique `revise_plan` no readback. Uma transição de coluna do quadro cria uma revisão. Uma nova revisão requer sua própria decisão sobre o tema antes do encaminhamento.

## Navegador

1. Abra `/production/planning`. Use **Buscar pautas**, **Estado**, **Série** e as datas-alvo para filtrar o quadro. Em **Nova pauta**, preencha **Título**, **Tema** e selecione **Criar pauta**. A ficha tem link direto.
2. No quadro, abra **Mover pauta** no cartão, selecione **Nova coluna** e confirme. Uma pauta entra em **Em produção** após o encaminhamento no detalhe.
3. Na ficha, use **Roteiro de trabalho**, **Notas**, **Adicionar material** e **Adicionar pendência**. Use **Subir pendência** ou **Descer pendência** para ordenar por teclado. **Salvar nova revisão** confirma pela API e mantém versões anteriores em **Histórico**.
4. Em conflito, abra **Comparar versões**. A revisão atual permanece disponível, e o rascunho local pode ser usado como base para revisão manual. Leia novamente o documento antes de enviar uma substituição.
5. Em **Contexto e intercâmbio**, use **Exportar Markdown** ou **Exportar pacote JSON**. Envie o arquivo em **Importar atualização**, use **Validar e pré-visualizar** e confira os campos antes de **Aplicar atualização**.
6. Entregue **Tema e produção** à pessoa para **Aprovar tema** ou **Rejeitar tema**. Após aprovação da revisão atual e preenchimento dos requisitos apontados, ela pode confirmar **Encaminhar à produção**. **Abrir produção vinculada** retoma o briefing e sua referência de pauta.

## Cenários de validação em sandbox

Use os exemplos de [pacote v1 válido](../fixtures/video-plan-package.valid.json) e [versão incompatível](../fixtures/video-plan-package.invalid-version.json) com uma pauta descartável. Substitua os UUIDs de exemplo pelos valores `id` e `currentRevisionId` do sandbox. Preserve o envelope exportado de uma pauta real quando preparar uma atualização de trabalho.

- Comece com um banco isolado. Crie uma pauta manual, mova o cartão pelo seletor, preencha roteiro, material e duas pendências, altere a ordem pelo teclado e salve. Reinicie o backend e reabra pelo ID. Confira roteiro, material e ordem pela API e no navegador.
- Guarde o corpo e a chave de uma atualização. Execute prévia, confirme o `requestId` após apply e repita o POST original. Verifique uma única revisão para a intenção e o mesmo ID de pauta. Simule a perda da resposta com replay da mesma criação.
- Duplique uma edição a partir da mesma base. Salve primeiro pela API e tente salvar o formulário aberto. Confira conflito, revisão anterior acessível e comparação do rascunho que sobrevive ao recarregamento.
- Altere `version` para `99` em uma cópia do pacote exportado. Envie à prévia e confira rejeição sem nova auditoria ou revisão. Repita com `expectedRevisionId` de uma revisão ultrapassada.
- Em uma pauta em revisão, tente registrar aprovação com um ator de agente no sandbox. Confira recusa e faça a transição pelo diálogo humano. Encaminhe pelo diálogo, repita o pedido com sua chave original e confirme a mesma produção e revisão no vínculo de volta.
