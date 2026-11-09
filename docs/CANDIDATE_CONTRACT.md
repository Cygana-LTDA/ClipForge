# Contrato de candidatos da Fase 2

O contrato de resposta de candidatos é independente do provedor de LLM e está
versionado como schema 1 em `CandidateJsonContract`. O parser aceita exatamente
um objeto JSON, sem markdown, code fences, comentários, texto antes/depois,
propriedades desconhecidas ou propriedades duplicadas.

## Formato

```json
{
  "schemaVersion": 1,
  "candidates": [
    {
      "startWordIndex": 120,
      "endWordIndex": 245,
      "title": "Título curto",
      "hook": "Trecho literal próximo ao início",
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

Todos os componentes de nota ficam entre 0 e 10. O array pode estar vazio e
aceita no máximo 20 candidatos. O JSON Schema completo fica disponível em
`CandidateJsonContract.JsonSchema` para uso futuro com saídas estruturadas.

## Regras determinísticas

- `startWordIndex` e `endWordIndex` são obrigatórios, inteiros, existentes,
  ordenados e pertencentes integralmente ao chunk analisado.
- Campos de timestamp, como `startSeconds` e `endSeconds`, não pertencem ao
  contrato e invalidam a resposta.
- Início, fim e duração são sempre derivados das palavras reais do transcript.
- O gancho precisa reproduzir uma sequência textual existente próxima ao início
  indicado; normalização ignora caixa, acentos e pontuação, mas não permite
  paráfrase ou texto inventado.
- Limites de duração, quantidade mínima de palavras e cobertura mínima de fala
  são configuráveis. A cobertura usa a união dos intervalos das palavras para
  não contar sobreposições duas vezes.
- Se qualquer candidato falhar, a resposta inteira é inválida e nenhum
  candidato é devolvido como válido. Os erros têm código e caminho JSON
  determinísticos para uma futura tentativa de reparo pelo provedor.

O parser não acessa banco, rede, Ollama, FFmpeg ou processos externos e não
persiste resultados.
