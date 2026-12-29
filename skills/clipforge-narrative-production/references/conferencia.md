# Conferência de uma mudança na produção narrativa

Conteúdo: [O que precisa continuar verdadeiro](#o-que-precisa-continuar-verdadeiro) · [Smoke da fundação](#smoke-da-fundação) · [Validação no navegador](#validação-no-navegador)

Só para quem muda o código desta área. Os cenários de cada etapa estão no capítulo dela.

## O que precisa continuar verdadeiro

- A produção é uma entidade separada do projeto com mídia, com migrations aditivas e artefatos em armazenamento próprio. O fluxo de cortes não muda por causa dela.
- Bancos de versões anteriores abrem e migram sem perder briefing, documento de edição e MP4. Confira numa cópia, inclusive abrindo-a com o binário anterior.
- Produção vazia pode ser criada, fechada e retomada, também depois de reiniciar a API.
- Revisão aprovada nunca é sobrescrita. Cancelar preserva o histórico, e uma revisão nova pendente conserva a última aprovação.
- Toda mutação entra na auditoria com `requestId` e, quando enviados, `agentRunId`, Skill e versão.
- Uma pauta nasce sem oportunidade, guarda roteiro, materiais e próximos passos e volta inteira depois de reiniciar. Edição concorrente dá conflito, com o rascunho local recuperável. O encaminhamento cria uma única produção, com a revisão usada registrada.
- Tudo o que a tela faz tem rótulo e equivalente pelo teclado, sem depender de arrastar.

## Smoke da fundação

Use uma instância descartável com API em uma porta de teste e um `Storage:DataRoot` novo. Mantenha a referência desta instância durante todo o cenário. O smoke precisa da API no ar, por isso não é uma suíte do `run_tests.py`: nem o `--full` o roda. Em `apply`, o smoke cria um projeto sintético, exerce as duas identidades do protocolo e o cancela ao final.

```powershell
node skills/clipforge-narrative-production/tests/foundation-smoke.mjs --api http://127.0.0.1:5295/api --mode dry-run
node skills/clipforge-narrative-production/tests/foundation-smoke.mjs --api http://127.0.0.1:5295/api --mode apply
```

Num comando só, com banco vazio, porta livre e tudo fechado no fim: `python scripts/dev_server.py api -- node skills/clipforge-narrative-production/tests/foundation-smoke.mjs --api {api} --mode apply` (`{api}` vira o endereço dela).

| Cenário | Evidência esperada |
| --- | --- |
| Início limpo | O título da fixture compatível abre a revisão 1 pendente. A origem do ator, a chave de solicitação e o SHA-256 estão no detalhe. |
| Resposta perdida | O teste descarta o corpo do primeiro POST. A lista revela um ID, o detalhe confirma a auditoria e a repetição da chave devolve o mesmo ID e uma revisão. |
| Contrato incompatível | `create-incompatible.json` retorna 400 sem alterar a lista. `state-incompatible.json` é recusado pelo consumidor de exemplo antes de qualquer mutação. |
| Gate humano | A tentativa de aprovação identificada como agente retorna 403. A projeção mantém a revisão pendente. O relatório parcial indica a decisão humana como próximo passo. |
| Revisão e reaplicação | A decisão humana simulada aponta para a revisão 1 aprovada. Dois POSTs idênticos para a nova revisão geram uma única revisão 2. O briefing e hash aprovados da revisão 1 continuam disponíveis. |
| Concorrência ou chave conflitante | Um briefing alterado com a chave de criação retorna 409. Um comando de revisão com uma base já superada retorna 409. |
| Cancelamento | A confirmação ausente é recusada. A confirmação válida fecha o projeto e a repetição conserva um único evento de auditoria. As capacidades ficam fechadas e a aprovação anterior continua no histórico. |

## Validação no navegador

1. Abra o frontend da instância isolada, com `VITE_CLIPFORGE_API_URL` apontando para a base da API de teste incluindo `/api`. Na tela principal, siga o link **Produção narrativa**. O endereço termina em `/production` e o formulário **Nova produção** fica disponível quando a API responde.
2. Preencha **Título de trabalho**, **Audiência** e **Duração-alvo em segundos**. Acione **Criar produção**. Aguarde a confirmação da API, guarde o endereço `/production/{id}`, feche a aba e abra esse endereço em outra aba. Confira o briefing e a revisão atual.
3. Em **Próximas ações**, abra **Aprovar revisão**. Pressione Escape ou escolha **Voltar** e confirme que a revisão continua pendente. Abra novamente e use **Confirmar aprovação**. Confira a última aprovação no briefing.
4. Use **Criar nova revisão**, modifique o briefing e salve. Confira a revisão atual pendente e a anterior aprovada. Use **Rejeitar revisão** e **Confirmar rejeição** na revisão nova e confira ambos os registros.
5. Acione **Cancelar produção**, confirme e releia o estado. Reabra a URL direta e confirme que o histórico permanece e as ações de alteração deixaram de ser oferecidas.
6. Para testar interrupção, configure uma interceptação de teste que permita a API efetivar o primeiro POST de criação e interrompa a resposta no navegador. Recarregue a mesma aba. **Retomar operação** deve confirmar um único projeto. A chave original fica vinculada à aba e à base da API.
