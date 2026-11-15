# Contrato de candidatos

O contrato é independente do provedor de LLM e está versionado como schema 2
em `CandidateJsonContract`. O parser aceita exatamente um objeto JSON, sem
markdown, comentários, texto adicional, propriedades desconhecidas ou chaves
duplicadas.

## Formato

```json
{
  "schemaVersion": 2,
  "candidates": [
    {
      "startWordIndex": 120,
      "endWordIndex": 245,
      "title": "Título curto",
      "hook": "Trecho literal próximo ao início",
      "narrativeRecipe": "storytelling",
      "narrativeElements": {
        "hook": "present",
        "context": "present",
        "development": "present",
        "payoff": "present",
        "selfContainment": "present",
        "clarity": "present"
      },
      "evidence": [
        { "startWordIndex": 120, "endWordIndex": 128 },
        { "startWordIndex": 232, "endWordIndex": 245 }
      ],
      "justification": "Por que o momento funciona editorialmente.",
      "scores": {
        "hookStrength": 8,
        "selfContainment": 9,
        "payoff": 8,
        "clarity": 9,
        "value": 8,
        "pacing": 7,
        "contentFit": 9
      }
    }
  ]
}
```

`narrativeRecipe` aceita `storytelling`, `humor_stream`, `informative`,
`tutorial` ou `other`. Cada elemento editorial aceita `present`, `absent` ou
`notApplicable`. As receitas são referências flexíveis, não requisitos para
seleção. Os scores continuam observações independentes entre 0 e 10; pesos,
nota total e ranking são calculados depois, pela política determinística da
Fase 2D, sem alterar a identificação produzida pelo modelo.

O array de candidatos pode estar vazio. Evidências são intervalos de palavras,
nunca texto livre externo: depois da validação o servidor copia o texto literal
da transcrição e o expõe como `CandidateEvidence`.

## Regras determinísticas

- Índices do candidato e de suas evidências devem existir, estar ordenados e
  pertencer integralmente ao intervalo analisado.
- Campos de timestamp não pertencem ao contrato; início, fim e duração são
  derivados localmente das palavras reais.
- O gancho precisa reproduzir palavras consecutivas próximas ao início;
  normalização tolera caixa, acentos e pontuação, mas não paráfrase.
- Duração, mínimo de palavras e cobertura real de fala são configuráveis.
- Qualquer campo textual dentro de `evidence` é desconhecido e invalida a
  resposta, impedindo que uma fala inventada vire evidência.
- Erros de raiz ou schema invalidam o documento. Erros localizados mantêm
  códigos e caminhos estruturados para que o futuro importador apresente um
  diagnóstico por candidato sem corrigir dados silenciosamente.

O parser não acessa banco, rede, FFmpeg ou processos externos. No P1 ele é
reutilizado pelo endpoint de importação versionada.

## Envelope de importação

O arquivo externo atual usa `clipforge.candidate-import` v2. O documento acima fica
integralmente dentro de `candidateDocument`:

```json
{
  "contract": "clipforge.candidate-import",
  "schemaVersion": 2,
  "projectId": "00000000-0000-0000-0000-000000000000",
  "transcriptRevisionId": "00000000-0000-0000-0000-000000000000",
  "transcriptContentHash": "sha256-em-hexadecimal",
  "producer": {
    "skillName": "clipforge-editorial-selection",
    "skillVersion": "1.2.0",
    "rubricVersion": "1.0.0"
  },
  "candidateDocument": {
    "schemaVersion": 2,
    "candidates": []
  }
}
```

Envelope e documento são fechados: propriedades desconhecidas, duplicadas,
comentários, trailing commas e versões diferentes são rejeitados. Projeto,
revisão atual e hash precisam coincidir com o banco e com o JSON local. Campos
de timestamp dentro de candidatos são desconhecidos e, portanto, inválidos.

Erros de envelope, identidade ou raiz não escrevem lote. Quando os erros ficam
restritos a candidatos individuais, irmãos integralmente válidos podem ser
persistidos em um lote `gpt-file-import`; cada erro mantém código e caminho sob
`$.candidateDocument.candidates[n]`. Um documento inválido sem nenhum irmão
utilizável não é persistido; a lista vazia válida continua aceita. O mesmo
arquivo é idempotente por fingerprint. A v1 permanece aceita para
compatibilidade, sem `producer`; esses lotes recebem a proveniência honesta
`unreported-v1` em vez de uma versão inferida.

## Produção pela Skill editorial

A Skill `clipforge-editorial-selection` v1.2.0 consome o pacote de análise v1 e
preenche o envelope v2 sem alterar identidade nem proveniência. A v1.0.0 está
arquivada e continua compatível com o importador v1. A seleção cobre toda a
cronologia em blocos e consolida globalmente boundaries, redundância,
diversidade e ordem final. Seu papel é escolher intervalos completos e
distintos, classificar a estrutura narrativa e justificar scores editoriais. O ClipForge continua sendo a única autoridade
para schema, índices, duração, cobertura, timestamps, refinamento e
deduplicação.

A Skill nunca emite timestamps, texto livre em `evidence`, citações externas ou
campos adicionais. Pesquisa externa pode eliminar uma seleção factual duvidosa,
mas não substitui fala literal nem sustenta previsão de alcance ou viralização.
Os exemplos versionados ficam em
`skills/clipforge-editorial-selection/references/fixtures`.

## Materialização e persistência

Depois de uma resposta válida, o servidor refina o intervalo somente contra
palavras, pontuação e pausas da mesma `TranscriptRevision`. Se a expansão
ultrapassar os limites de duração configurados, o intervalo validado original é
preservado. Timestamps persistidos continuam derivados de palavras reais.

Cada `ClipCandidate` registra `AnalysisRunId`, `TranscriptRevisionId`, chunk e
posição de origem, intervalo refinado, textos editoriais, receita, os seis
estados narrativos, evidências materializadas, sete componentes de score,
contagem/cobertura de fala e estados de deduplicação e revisão. Depois da
deduplicação, `editorial-ranking-v1` persiste nota absoluta, posição/estado,
componentes, pesos efetivos, versões, fingerprint e motivos de rejeição. Os
sinais objetivos incluem duração, densidade/cobertura, confiança média,
pausas, repetição e energia acústica quando disponível.

A deduplicação ocorre depois do refinamento e mantém todos os candidatos
auditáveis: o representante fica como `kept` e os demais como `suppressed`, com
grupo e motivo. Somente representantes que atingem os limiares disputam o Top
N; o resultado pode conter zero selecionados. Um candidato não vira `Clip`
automaticamente. A referência
opcional de promoção possui restrição única, e a API pode informar quando o
candidato pertence a uma revisão antiga.

Na revisão manual, tempos ajustados não substituem o contrato por palavras: a
API relê a revisão de origem, seleciona as palavras sobrepostas ao intervalo e
materializa novamente `StartWordIndex`, `EndWordIndex`, `StartSeconds` e
`EndSeconds`. Aprovação e rejeição são persistidas separadamente do ranking.
Somente um candidato aprovado e pertencente à revisão atual pode ser promovido;
a operação idempotente cria um único `Clip` `draft` e nunca inicia renderização.

Dados históricos continuam persistidos nas tabelas existentes. Em fluxos
futuros, o contrato validado e a transcrição versionada continuarão sendo as
fontes auditáveis.
