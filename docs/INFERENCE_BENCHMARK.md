# Microbenchmark técnico de inferência

Este harness é separado do benchmark editorial da Fase 2F. Ele mede o runtime
do Ollama com payloads sintéticos fixos e nunca grava prompt, transcript ou
resposta bruta. O relatório contém somente IDs, hashes, contadores, durações,
estado frio/quente, recursos e estatísticas agregadas.

Status em 12/11/2026: o harness funcionou e reproduziu a queda, mas os ajustes
testados não a corrigiram. “P0 concluído” refere-se à observabilidade e à matriz,
não à resolução da regressão. Reboot completo recuperou temporariamente o
decode; reinício do Ollama e tuning de Flash/batch/saída não resolveram.

## Baseline reproduzível

O manifesto observado nesta máquina está em
`docs/inference-benchmark/manifest.base.json`. Antes de cada nova campanha,
atualize o commit, versão/digest do modelo, driver, backend, processos
concorrentes e qualquer contador de GPU disponível. O validador confere os
hashes SHA-256 dos payloads, `num_ctx=8192`, dois ciclos, três cold runs, cinco
warm runs e os parâmetros protegidos.

```powershell
dotnet run --project backend/tools/ClipForge.InferenceBenchmark -- validate docs/inference-benchmark/manifest.base.json
dotnet run --project backend/tools/ClipForge.InferenceBenchmark -- run docs/inference-benchmark/manifest.base.json artifacts/inference/baseline.json
```

O executor descarrega e confirma a ausência do modelo antes de cada cold run,
mantém `keep_alive` explícito durante os casos quentes e descarrega ao terminar
o braço. Ele alterna a ordem dos casos entre repetições e registra mediana, p95,
mínimo, máximo e coeficiente de variação de parede, prefill e decode. RAM/VRAM
são amostradas antes, durante e depois; indisponibilidade de contador é dado do
artefato, não é preenchida com zero silenciosamente.

Para investigar a regressão de 11/11/2026, reinicie primeiro a máquina e o
Ollama, confirme no log `ROCm/HIP gfx1200`, 33/33 camadas, Flash Attention,
KV F16, batch/ubatch e um slot, e então execute o baseline completo. Uma rodada
sem reinício pode ser útil, mas não satisfaz a reprodução pós-reinício.

## Matriz de uma variável

Gere os braços em um diretório de artefatos não versionado:

```powershell
./scripts/new-inference-benchmark-matrix.ps1 -OutputDirectory artifacts/inference/matrix
dotnet run --project backend/tools/ClipForge.InferenceBenchmark -- compare artifacts/inference/matrix/baseline.json artifacts/inference/matrix/batch-512.json
```

O gerador prepara Flash `auto/1/0`, `num_batch` auto/512/1024 e `num_predict`
2048/1536/1280. `compare` falha se mais de uma dimensão, além de `armId`, mudar.
Flash Attention é configuração do servidor: execute cada braço após reiniciar o
Ollama com o valor correspondente e confirme o valor efetivo no log. Não trate
o texto do manifesto como prova de que o runtime aplicou a opção.

`num_predict` 1536 ou 1280 é rejeitado se houver qualquer `done_reason=length`,
JSON inválido, aumento de reparos ou perda editorial posterior. Um ajuste só
pode ser promovido após dois ciclos independentes, ganho mediano de pelo menos
10%, p95 no máximo 5% pior, 30 minutos estáveis, execução integral na GPU, pelo
menos 1 GiB livre de VRAM e zero erro. O microbenchmark rejeita configurações
técnicas; ele não aprova qualidade editorial.

## Quantização e providers futuros

O manifesto já torna nome, digest, arquitetura e quantização dimensões
comparáveis, de modo que Q5_K_M pode ser avaliado contra o Q4_K_M sem mudar o
harness. Não baixe o peso Q5 apenas para preencher a matriz: primeiro obtenha o
artefato aprovado e registre seu digest. Um provider llama.cpp direto deve
emitir exatamente este contrato de relatório e preservar os contratos de
produção antes de entrar em comparação.

Antes de baixar outra quantização ou construir o provider, use o mesmo harness
para comparar llama.cpp direto e Ollama, e ROCm e Vulkan, no estado rápido e no
estado lento. A finalidade inicial desses braços é localizar a camada da falha,
não promover uma substituição. Se a lentidão reaparecer, execute o baseline e
capture a telemetria antes de reiniciar o PC.

## P0.1: llama.cpp direto e estado sincronizado

O harness também aceita `engine.kind=llama.cpp-openai`. Os manifestos
`manifest.direct-rocm.json` e `manifest.direct-vulkan.json` fixam o mesmo GGUF,
projector, ChatML, JSON Schema, contexto 8192, batch/ubatch, Flash auto e
sampler observado no slot do Ollama. O launcher usa apenas os binários e pesos
locais, fixa `ROCm0` ou `Vulkan0` e não altera o provider produtivo:

```powershell
./scripts/run-direct-llama-benchmark.ps1 -Backend rocm `
  -ManifestPath docs/inference-benchmark/manifest.direct-rocm.json `
  -OutputPath artifacts/inference/p01/direct-rocm.json
./scripts/run-direct-llama-benchmark.ps1 -Backend vulkan `
  -ManifestPath docs/inference-benchmark/manifest.direct-vulkan.json `
  -OutputPath artifacts/inference/p01/direct-vulkan.json
```

Cada chamada recebe timestamps e é correlacionada com amostras de WDDM/Windows:
utilização por engine, PID e LUID; memória dedicada/compartilhada; RAM, commit,
paginação e processos concorrentes. Clock, potência, temperatura e limites são
gravados como indisponíveis quando não existe provider auditável. Não preencha
esses campos por inferência.

Jogo, vídeo, navegador ou outra carga na dGPU/RAM invalidam uma comparação
pareada, mas a rodada deve ser preservada como observação contended. Repita os
braços em ambas as ordens sob baixa concorrência antes de promover qualquer
backend. Resultado atual: [P0.1 em 12/11/2026](inference-benchmark/results/2026-11-12-p01-causal-isolation.md).
