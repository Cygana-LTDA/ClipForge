# Contrato de candidatos da Fase 2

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

O array de candidatos pode estar vazio. O limite do schema enviado ao modelo é
reduzido dinamicamente ao limite efetivo da chamada. Evidências são intervalos
de palavras, nunca texto livre do modelo: depois da validação o servidor copia
o texto literal da transcrição e o expõe como `CandidateEvidence`.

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
- Qualquer erro mantém a resposta inteira marcada como inválida para acionar
  um único reparo. O parser preserva separadamente irmãos já verificados; após
  o reparo, o provider pode usar somente esses irmãos quando todos os erros
  restantes estiverem dentro de outros `candidates[n]`. Erros de raiz/schema
  continuam fatais para toda a resposta.

O parser não acessa banco, rede, Ollama, FFmpeg ou processos externos.

## Uso pelo provider Ollama

O mesmo schema fechado é enviado em `format` de `/api/chat` e no prompt
versionado. O JSON Schema restringe a geração, mas o parser local continua sendo
a autoridade. O reparo recebe códigos/caminhos e, somente para duração, valores
numéricos derivados pelo servidor; nunca recebe a resposta bruta. Depois da
segunda tentativa, candidatos inválidos são descartados individualmente; o
chunk só sobrevive quando resta ao menos um irmão integralmente verificado.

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

O JSON bruto do modelo não é persistido. Checkpoints guardam apenas tentativas,
erros determinísticos sanitizados e métricas; o contrato validado e a
transcrição versionada são as fontes auditáveis.
