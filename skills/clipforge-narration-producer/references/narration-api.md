# Narração pela API local

Base padrão `http://127.0.0.1:5187/api`. Use `GET /narration-models` para IDs, versões, hashes e vozes disponíveis. As rotas abaixo estão sob `/production-projects/{productionProjectId}/narration`.

| Método | Recurso | Uso |
| --- | --- | --- |
| GET | base da narração | Roteiro efetivo, perfis, jobs, histórico, revisões, capacidades e bloqueios |
| POST | `/profiles` | Novo perfil a partir de um modelo instalado |
| POST | `/jobs?dryRun=true` | Validação e estimativa de reuso sem gravação |
| POST | `/jobs` | Agendar geração e receber o ID persistido do job |
| GET | `/revisions/{revisionId}` | Master, trechos, medições e decisões |
| GET | `/revisions/{revisionId}/audio` | WAV combinado com suporte a range |
| GET | `/revisions/{revisionId}/segments/{segmentId}/audio` | WAV individual |
| POST | `/revisions/{revisionId}/segments/{segmentId}/review` | Decisão humana por trecho |
| POST | `/revisions/{revisionId}/review` | Decisão humana do WAV combinado |

O perfil recebe `expectedScriptRevisionId`, `modelId`, `voice`, `speed` de 0,7 a 1,3, `language` como `en-us` ou `en-gb` e `actor` opcional. O perfil gravado preserva modelo, versão, hashes, voz, velocidade e idioma. A disponibilidade depende dos arquivos instalados na máquina.

O job recebe `scriptRevisionId`, `profileId`, `expectedRevisionId` e `regenerateParagraphIds` opcional. Use `null` explícito para a base na primeira geração. A regeneração seletiva exige o mesmo perfil e roteiro da revisão atual. A seleção usa IDs de parágrafo, e a audição e as decisões usam IDs de trecho da revisão gerada. Pronúncias do glossário são aplicadas ao texto de síntese. Pausas são aplicadas durante a montagem do WAV completo.

As escritas recebem `Idempotency-Key`. O histórico guarda `create_narration_profile`, `enqueue_narration`, `approve_narration_segment`, `reject_narration_segment`, `approve_narration` e `reject_narration`. Leia o resultado por ID antes de confirmar sucesso. Use `GET /jobs/{jobId}` para status e `POST /jobs/{jobId}/cancel` quando a pessoa pedir cancelamento. Jobs incompletos não promovem revisão. Se o resultado tiver sido gravado antes de uma interrupção, a retomada recupera a mesma revisão.

## Audição e aceite

1. Abra **Narração** na produção. Mostre voz, versão de modelo, trechos atuais e, para regeneração, a gravação anterior do mesmo parágrafo.
2. Confira pronúncia de nomes e siglas, clareza, ritmo e diferença de volume audível. Compare a montagem nos limites entre trechos. A normalização do master usa alvo de −16 LUFS e mede true peak.
3. Encaminhe a decisão para o operador. A API recebe `decision` como `approved` ou `rejected`, `confirmed: true` e `reason` opcional. A aprovação final exige todos os trechos aprovados. A nova geração preserva decisões anteriores de trechos reutilizados com os mesmos bytes, roteiro e perfil. Regeneração forçada exige nova avaliação do trecho e do master.
4. Confira o `effectiveApprovedRevisionId` depois da decisão humana. A alteração das revisões correntes de origem ou de narração pode tornar uma aprovação histórica sem liberar uso corrente.

## Cenários reproduzíveis

- Em sandbox, crie uma produção com briefing, pesquisa e roteiro sintéticos aprovados. Simule o payload da [primeira geração](../fixtures/enqueue-narration.example.json) com IDs do sandbox. Rode a prévia e confirme que o job ainda não foi criado.
- Envie a geração com chave, aguarde a conclusão e repita a chamada. A auditoria deve mostrar um job e um resultado. Reinicie a API e leia master e trechos com os mesmos IDs.
- Regere um parágrafo, compare o hash dos demais e confirme que o áudio anterior ainda pode ser ouvido. Cancele outro job e confirme que a revisão atual é a mesma.
- Rejeite em sandbox um ID de parágrafo que pertence a outro roteiro. Verifique o erro sem job adicional. As decisões em sandbox servem para exercitar o fluxo.
