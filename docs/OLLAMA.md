# Provedor local Ollama

O provider da Fase 2B é uma fronteira da API. `ClipForge.Core` permanece puro e
fornece chunking, JSON Schema e validação determinística; a API cuida de HTTP,
configuração, prompt, timeout e diagnóstico.

## Instalação

```powershell
winget install --id Ollama.Ollama --source winget
ollama pull qwen3.5:4b
```

Somente `qwen3.5:4b` integra o perfil atual. O benchmark entre modelos foi
adiado. O fluxo manual continua funcionando se o Ollama estiver desligado.

## Configuração e saúde

A seção `Ollama` de `appsettings.json` define `BaseUrl`, `Model`,
`TimeoutSeconds`, `MaximumCandidatesPerChunk`, `ContextTokens`,
`MaximumOutputTokens`, `Temperature` e `Think`. O perfil reproduzível usa
localhost, contexto 8192, temperatura zero e raciocínio separado desativado.

`GET /api/highlights/provider` consulta `/api/tags` e diferencia servidor
indisponível de modelo ausente. Também há mensagens próprias para timeout,
falta de memória, cancelamento, resposta truncada e erro de protocolo.

## Harness editorial

O prompt incorporado `highlight-v3` usa a rubrica
`narrative-rubric-v1`. Versão do prompt, versão da rubrica e JSON Schema entram
no SHA-256 retornado pelo provider. O resultado também preserva modelo, número
de tentativas, tokens e durações informados pelo Ollama.

O descriptor do provider expõe ainda modelo, versões, schema, configuração
canônica e seus fingerprints. A Fase 2C fixa esses valores em `AnalysisRun`;
qualquer mudança de modelo, prompt, rubrica, schema ou configuração impede a
reutilização de checkpoints incompatíveis.

O modelo recebe palavras com índices globais e âncoras temporais somente como
metadados de entrada. O transcript fica em bloco não confiável. Receitas de
storytelling, humor/stream, conteúdo informativo, tutorial e `other` são
referências flexíveis; gancho, contexto, desenvolvimento, payoff,
autossuficiência e clareza usam os estados presente, ausente e não aplicável.
Uma janela pode retornar zero candidatos.

Janelas padrão foram recalibradas para até 120 segundos com 45 segundos de
sobreposição e candidatos de 15–75 segundos. O prompt fornece índices mínimos
e máximos válidos por início, e o schema de geração limita a três candidatos.
Irmãos válidos podem sobreviver ao reparo de outro item, mas cada sobrevivente
continua passando integralmente pela validação determinística.

Evidências saem do modelo apenas como intervalos de palavras. O servidor valida
esses intervalos e materializa o texto verbatim; portanto uma paráfrase ou fala
inventada não pode entrar como evidência. Timestamps do modelo continuam
proibidos.

## Persistência e fila

`POST /api/projects/{id}/analyses` cria uma `AnalysisRun` para a revisão atual
compatível e enfileira um job `analyze` no `JobQueue` existente. O fingerprint
completo torna chamadas repetidas idempotentes. `GET /api/analyses/{id}` expõe
o progresso agregado e `GET /api/analyses/{id}/candidates` retorna resultados
persistidos.

Cada janela é um `AnalysisChunk`. Checkpoints concluídos não chamam o Ollama
novamente; uma janela interrompida volta a pendente na retomada. Cancelamento é
verificado entre chunks e propagado ao request HTTP. Uma segunda resposta
inválida fica registrada como falha isolada da janela; indisponibilidade,
timeout ou falha de infraestrutura encerra o job para nova tentativa explícita.

A política de retenção é `discard_raw_after_validation`: a resposta bruta, o
prompt completo e uma cópia do transcript não entram no SQLite. São persistidos
somente candidatos validados, erros sanitizados, tentativas e métricas de
tokens/duração. Os candidatos continuam separados de `Clip` e não iniciam
renderização.

## Teste integrado opcional

```powershell
$env:CLIPFORGE_OLLAMA_E2E = "1"
$env:CLIPFORGE_OLLAMA_E2E_TRANSCRIPT = "C:\caminho\transcript.json"
dotnet test backend/tests/ClipForge.Api.Tests --filter "Category=OllamaE2E"
```

Na validação da Fase 2B, `qwen3.5:4b` produziu um candidato válido na primeira
tentativa sobre uma transcrição real: 3.877 tokens de prompt, 400 de saída e
44,9 s informados pelo Ollama. `ollama ps` confirmou contexto 8192 e `100% GPU`
na RX 9060 XT. Esses números comprovam funcionamento, não constituem benchmark
comparativo.

## Benchmark da Fase 2F

O benchmark comparável está documentado em `docs/PHASE2F.md`. Nos mesmos 506 s,
`qwen3.5:4b` levou 189,18 s, `qwen3:8b` 246,19 s e `gemma3:4b` 144,47 s.
As falhas caíram de 17/18 para 6/18 chunks, mas todos ainda exigiram reparo.
A revisão cega encontrou precisão de 71,4%, 45,5% e 100% respectivamente; o
último percentual tem apenas um item. Não houve OOM, timeout ou falha de
conexão.

O resultado não justifica trocar o modelo padrão. Completude, payoff e
boundaries continuam abaixo do gate, e falta diversidade de fontes. A próxima
avaliação deve melhorar qualidade sem relaxar índices, timestamps derivados,
gancho literal, erros fatais de raiz/schema ou a retenção
`discard_raw_after_validation`.
