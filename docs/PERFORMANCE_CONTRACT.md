# Desempenho e automações seguras — P5

## Métricas reais por arquivo

`clipforge.performance-import` v1 é um JSON fechado e atômico. Ele exige origem,
referência da conta/exportação autorizada e 1 a 500 observações vinculadas a
`Clip` existente. Métricas aceitas são views, impressões, cliques, likes,
comentários, compartilhamentos, tempo assistido e gasto/moeda opcionais.

Valores negativos, campos desconhecidos, propriedades duplicadas e clips
inexistentes rejeitam o lote inteiro. A importação é idempotente por fingerprint
canônico. Observações de clips promovidos expõem o candidato e a versão da Skill
de origem; isso relaciona desempenho real ao corte sem transformar correlação em
previsão de viralização.

Um arquivo de partida está em
`docs/examples/performance-import.example.json`; substitua `clipId` por um corte
real antes de importar.

## Provedor local `sandbox-test`

Para validar o fluxo sem credenciais nem dados de campanha, o endpoint
`POST /api/test-providers/sandbox/performance-imports` gera observações
sintéticas para 1 a 20 cortes. A chamada exige `testModeConfirmed=true` e a
interface mostra essa confirmação separadamente.

Os valores são determinísticos por corte e cenário, a origem fica gravada como
`sandbox-test` e a mesma chamada é idempotente. Esses números não são métricas
reais, não simulam previsão de alcance e não saem da máquina. O endpoint existe
somente para teste do contrato, vínculo, histórico e interface.

## Preparação editorial

`GET /api/editorial-preparation/proposals` lista projetos com revisão atual e
palavras compatíveis. `POST /api/editorial-preparation/batches` exige
`approvedByUser=true`, aceita no máximo 20 projetos e devolve um ZIP com manifest
e pacotes de análise existentes. Não chama GPT, não inicia download e não
publica mídia.

## Integrações externas não ativadas

O `sandbox-test` não substitui um conector real. Conectores diretos de campanha,
métricas, GPT e publicação não são ativados sem
contrato de acesso, provedor, conta, credenciais, escopo e política de aprovação
definidos pelo usuário. Detecção de cenas/rostos também não foi adicionada: ela
continua candidata a sinal auxiliar e nunca substituirá seleção ou aprovação
editorial.

Para uma integração futura, são necessárias decisões explícitas sobre:

1. provedor de campanha/métricas e formato ou API disponível;
2. contas autorizadas e retenção de identificadores externos;
3. plataforma de publicação, conta de destino e aprovação por item ou lote;
4. se publicação será apenas preparada como rascunho ou efetivamente enviada.
