# Notas, resultados e pacotes de vários projetos

Funções opcionais em volta da escolha de trechos. Nenhuma delas prevê alcance. Base: `http://127.0.0.1:5187/api`.

## Nota humana de um trecho

`POST /candidates/{id}/quality-evaluations` guarda o que **uma pessoa** achou de um candidato, e `GET` na mesma rota lê o histórico. A nota é dela: registre só o que ela disse, nunca uma avaliação sua como se fosse humana.

- `schemaVersion` 1, `cohort` (o nome do grupo comparado, em minúsculas, números, ponto, hífen ou sublinhado) e `evaluator`, até 100 caracteres.
- `completenessScore`, `hookStrengthScore`, `payoffScore` e `boundaryScore`, de 1 a 5.
- `redundancyState`: `distinct`, `redundant` (com `redundantWithCandidateId`, do mesmo vídeo) ou `uncertain`.
- `reasonCodes`: `missing_context`, `weak_hook`, `missing_payoff`, `start_too_early`, `start_too_late`, `end_too_early`, `end_too_late`, `redundant`, `unclear`, `low_value`, `other`. `notes` até 2000 caracteres.

`GET /editorial-quality/cohorts` lista os grupos e `GET /editorial-quality/cohorts/{grupo}` compara as versões da seleção. O relatório avisa quando há menos de 10 candidatos ou quando as versões não olharam a mesma transcrição: aí ele só serve de calibração.

## Números de um clipe publicado

`POST /performance-imports` recebe um arquivo `clipforge.performance-import` v1 com até 500 observações: visualizações, impressões, cliques, curtidas, comentários e compartilhamentos, e, se houver, tempo assistido e gasto. `GET /clips/{id}/performance` mostra o histórico de um clipe.

- Os números vêm de um relatório que o usuário entregou. `source` diz a plataforma, a conta e a autorização. Nunca preencha um número que você não leu.
- Repetir o mesmo arquivo não duplica. Arquivo com erro é recusado inteiro, com a lista do que corrigir.
- São dados do que aconteceu, não prova de que um tipo de trecho funciona.

O endereço `/test-providers/sandbox/performance-imports` gera números inventados para teste do sistema. Não os mostre como resultado.

## Pacotes de vários projetos

`GET /editorial-preparation/proposals` diz quais projetos têm transcrição pronta para a seleção. `POST /editorial-preparation/batches`, com `projectIds` (1 a 20), `approvedByUser: true` e `purpose` opcional, devolve um ZIP com um pacote de análise por projeto e um manifesto. `approvedByUser` só é verdadeiro depois do sim do usuário àquela lista. O lote usa os limites do programa; para outros, exporte projeto por projeto ([selection.md](selection.md#limits-of-a-request)).
