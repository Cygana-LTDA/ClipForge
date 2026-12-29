# Montagem: a timeline das cenas

Conteúdo: [Preparar e editar](#preparar-e-editar) · [Rotas](#rotas) · [Exemplo comentado](#exemplo-comentado)

## Preparar e editar

1. Leia a timeline. Se houver bloqueio, falta a narração aprovada ou a escolha de uma cena: entregue isso à pessoa. Na tela, use **Atualizar timeline** depois de uma mudança em narração ou materiais.
2. **Preparar timeline** ou **Carregar seleções atuais** monta o documento. A voz aprovada define texto, ordem, duração e pausas, e cada cena guarda a escolha humana do material. **Revisão da timeline** compara versões.
3. Enquadramento, recorte, movimento, ponto de entrada do vídeo e transição são escolhas suas com o usuário. Na tela, **Roteiro e cenas** ou **Trilhas e tempo** abrem o inspetor; **Posição do cursor**, os botões e as teclas esquerda, direita, Home e End movem o cursor. Nada depende de arrastar.
4. Grave com o documento inteiro e confira a revisão, o hash e a auditoria ([operar pela API](operacao.md)). Em conflito, guarde o rascunho e reconcilie com o operador.
5. Para ver em movimento, gere uma [prévia](render.md) dessa revisão. Prévia não muda a decisão pendente.

O tempo e as intervenções da pessoa saem de `GET /editor-activity/report?surface=timeline&projectId=<id>&format=text` ([regras](../../../docs/index.html#atividade-editor)). Sem `actor.agentRunId`, a revisão conta como feita pela pessoa. Ao operar o navegador dela, desligue antes **Registrar a minha atividade neste editor**, no painel **Tempo de edição**, e religue no fim.

## Rotas

`T` é `/production-projects/{id}/timeline`. Teste em sandbox.

| Método e rota | Operação |
| --- | --- |
| GET `T` | Lê a revisão vigente, as saídas, as faixas históricas, a auditoria e os bloqueios. |
| GET `T/template` | Deriva um documento inicial a partir da narração e das escolhas visuais vigentes. |
| GET `T/revisions/{id}` | Lê documento e intervalos em frames daquela revisão. |
| GET `T/revisions/{id}/document` | Exporta o contrato `clipforge.timeline-document` versão 1. |
| POST `T/revisions` | Salva `{ expectedRevisionId, document, actor }` com `Idempotency-Key`. Use `null` apenas quando ainda não existe revisão. |
| POST `T/music` | Rota descontinuada. Responde HTTP 410 sem gravar dados. |

O novo documento preserva `narrationRevisionId`, ordem e `paragraphId`, além da seleção humana de asset. Recortes usam `{ x, y, width, height }` normalizados na origem. Para imagem, use `imageMotion` entre `none`, `zoom-in`, `zoom-out`, `pan-left` e `pan-right`. Para vídeo, use `imageMotion: "none"` e ajuste `sourceInMilliseconds`, o ponto do arquivo em que a cena começa; o mesmo asset pode servir a várias cenas. O som do vídeo é ignorado, e um vídeo mais curto que a cena segura o último quadro. Keyframes com `frame`, `x`, `y` e `scale` começam no frame zero, substituem o movimento da imagem e são interpolados. Uma transição `cut` exige zero frames. `dip` reduz a imagem para preto nas bordas da cena e preserva a duração. Execute os testes de contrato do Core para exemplos e limites.

**Música não entra em revisão nova:** envie `music: null`. Uma revisão antiga com faixa mantém o áudio e os créditos dela. O renderer deriva a duração real da narração e insere os intervalos de silêncio aprovados. A UI e o renderer ancoram as legendas no intervalo da fala de cada parágrafo.

## Exemplo comentado

Com as variáveis de [operar pela API](operacao.md#identidade-do-agente). O zoom de 1,1 é só exemplo de sintaxe.

```powershell
$timeline = "$api/production-projects/<id da produção local>/timeline"
$state = Invoke-RestMethod $timeline
$template = Invoke-RestMethod "$timeline/template"
$document = if ($state.currentRevision -and $state.blockers.Count -eq 0) { $state.currentRevision.document } else { $template.document }
$document.scenes[0].keyframes = @(@{ frame = 0; x = 0.5; y = 0.5; scale = 1.1 })
$command = @{
  expectedRevisionId = $state.currentRevisionId
  document = $document
  actor = $actor
} | ConvertTo-Json -Depth 12 -Compress
```

Em `dry-run`, confira o objeto e os bloqueios e encerre. Se houver autorização para gravar, envie o comando a `"$timeline/revisions"` com `Invoke-RestMethod -Method Post -ContentType 'application/json' -Headers $headers -Body $command`. Consulte `$timeline` e confirme `currentRevisionId` e a operação `create_timeline_revision` no histórico antes de avançar.
