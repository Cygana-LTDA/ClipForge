# Investigação de otimização de inferência

Data da auditoria: 11 de novembro de 2026. Este documento separa fatos
confirmados no repositório e na máquina de hipóteses que ainda precisam de um
teste controlado. Nenhuma configuração, provider, modelo ou worker foi alterado
durante a investigação.

## Resumo executivo

A primeira ação não deve ser trocar o Ollama nem o modelo. A regressão de
11/11 está concentrada na geração de tokens, mas sua causa ainda não foi
isolada. O artefato mais recente registra 2.018,632 s no Ollama, dos quais
apenas 14,821 s são carregamento. Os logs locais da mesma execução mostram
prefill geralmente entre aproximadamente 800 e 1.700 tokens/s e decode entre
8,0 e 9,4 tokens/s. Na execução calibrada de 10/11, o log mostra decode em
aproximadamente 71–72 tokens/s para o mesmo `qwen3.5:4b`. A mudança é grande,
mas não autoriza atribuí-la ao ROCm, Flash Attention, temperatura, prompt ou
qualquer outra causa sem uma matriz reproduzível.

As prioridades são:

1. persistir as durações de prefill e decode já retornadas pelo Ollama e criar
   um microbenchmark técnico independente da avaliação editorial;
2. reproduzir a queda em estado frio e quente, registrando versão, driver,
   backend, parâmetros do runner e clocks/uso de GPU;
3. somente depois comparar ajustes de baixo risco (`num_batch`, teto de saída,
   Flash Attention e KV cache) e quantizações do mesmo modelo;
4. manter llama.cpp direto como provider comparativo, não como substituição;
5. adiar batching, PagedAttention, vLLM e speculative decoding até existir um
   gargalo compatível com essas técnicas e uma baseline estável.

## Estado confirmado

| Item | Evidência confirmada em 11/11/2026 |
| --- | --- |
| Máquina | Windows, Ryzen 5 7600X, 15,1 GiB de RAM utilizável e AMD Radeon RX 9060 XT com 8,0 GiB de VRAM. O WMI expõe 4 GiB por limitação do campo; o log do runner e o driver confirmam 8 GiB. |
| Ollama | `0.40.16`, API local em `127.0.0.1:11434`. O log seleciona `library=ROCm`, `compute=gfx1200`, diretório `rocm_v7_1`, descarta a iGPU e carrega 33/33 camadas na RX 9060 XT. Portanto o backend efetivo é ROCm/HIP, não Vulkan, embora o pacote Vulkan também esteja instalado e habilitado para descoberta. |
| Modelo padrão | `qwen3.5:4b`, GGUF v3, 4,21 B parâmetros, Q4_K_M, com projector multimodal separado. `qwen3:8b` e `gemma3:4b` instalados também são Q4_K_M. |
| Runner | Contexto 8.192; um slot; `num_batch=1024` e `num_ubatch=1024` escolhidos automaticamente; modelo totalmente na GPU; `OLLAMA_NUM_PARALLEL=1`. |
| Flash Attention | A variável global aparece como `false`, mas o runner é iniciado com `--flash-attn auto` e registra `Flash Attention enabled` e `warmup: flash attention is enabled`. Logo está funcional por auto-detecção; forçar `1` ainda precisa ser tratado como experimento, não como ganho. |
| KV cache | F16. O log registra 256 MiB de KV para as camadas de atenção, mais 50,25 MiB de estado recorrente. Não há evidência de pressão de KV que justifique quantização imediata em contexto 8k. |
| Prompt cache | Ativo no llama-server, limite de 8 GiB. A rodada mais recente informou 28.927 tokens cacheados de 78.944 (36,6%). Reparos reutilizam prefixos grandes; porém o Qwen 3.5 híbrido também registra reprocessamento completo do primeiro prompt de várias janelas por limitações de estado recorrente/SWA. |
| `keep_alive` | Default global de cinco minutos e nenhuma sobrescrita no provider. As chamadas de uma análise são sequenciais e próximas, então o modelo permanece carregado entre chunks. O benchmark usa `keep_alive=0` apenas para descarregar deliberadamente modelos entre rodadas. |
| Parâmetros da aplicação | `num_ctx=8192`, `num_predict=2048`, temperatura zero e `think=false`. O provider não envia `num_batch` nem `keep_alive`. Prompts observados chegaram perto de 6,7k tokens e respostas perto de 1,1k; reduzir contexto para 4k truncaria a carga atual. |
| Memória | `/api/ps` registrou 3,13 GiB para o modelo na rodada calibrada e 3,13 GiB na recente. O sampler de processo encontrou cerca de 4,31 GiB de working set e 4,58 GiB privados na recente. Seu pico de VRAM de 1,63 GiB contradiz `/api/ps` e não deve ser usado isoladamente; na rodada calibrada o contador marcou 4,09 GiB. |
| Contratos preservados | `IHighlightProvider` está na API, sem dependência no Core; JSON Schema v2 e validação determinística permanecem no Core/API; fingerprints incluem modelo, prompt, schema e configuração; checkpoints SQLite, retomada e cancelamento já existem. Um provider alternativo cabe atrás da interface, mas precisa reproduzir descriptor, telemetria, timeout, cancelamento e erros. |

Os fatos de hardware são coerentes com a matriz atual da AMD, que lista a RX
9060 XT/gfx1200 com runtime e HIP SDK no Windows. A página do Ollama ainda
mostra uma lista Windows mais estreita, mas a instalação local fornece evidência
mais forte para esta máquina: o runner carregou o backend ROCm e todas as
camadas. Fontes: [matriz AMD para Windows](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/shared/hipsdk/reference/system-requirements.html),
[suporte de hardware do Ollama](https://docs.ollama.com/gpu).

## A regressão de 11/11

| Medida | Calibrado 10/11 | Exploratório 11/11 | Leitura correta |
| --- | ---: | ---: | --- |
| Vídeo avaliado | 506,0 s | 751,202 s | Corpos diferentes; tempo bruto não é comparável sozinho. |
| Tempo de parede | 189,180 s | 2.018,813 s | 7,19 vezes pior quando normalizado por hora de vídeo. |
| Duração informada pelo Ollama | 189,090 s | 2.018,632 s | Quase todo o tempo está dentro da inferência. |
| Carregamento | 13,263 s | 14,821 s | Não explica os 1.829 s adicionais. |
| Prompt total/cacheado | 58.885/22.799 | 78.944/28.927 | Crescimento de carga, mas não proporcional à regressão. |
| Saída | 11.696 | 16.323 | Crescimento de 39,6%; ainda insuficiente para explicar a queda por si só. |
| Decode observado no log | cerca de 71–72 tok/s | cerca de 8–9,4 tok/s | Evidência forte de regressão no decode; causa desconhecida. |
| Prefill observado no log | milhares de tok/s em várias chamadas | geralmente cerca de 800–1.700 tok/s | Pode ter variado, mas é parcela pequena do total recente. |

O Ollama retorna `prompt_eval_duration` e `eval_duration`, além de contagens de
tokens e cache, mas `HighlightProviderUsage` hoje preserva apenas duração total,
carregamento e contagens. A documentação oficial define essas métricas
separadamente: [API `/api/chat`](https://docs.ollama.com/api/chat). Até elas
entrarem no artefato, a localização acima depende dos logs locais e não é uma
propriedade reproduzível do JSON de benchmark.

Também não há prova de que o update, o driver, o backend, Flash Attention,
temperatura, clocks, estado térmico ou outro processo causou a queda. O mesmo
log contém execuções mais rápidas e lentas sob a mesma versão aparente. É
necessário reiniciar o servidor, fixar a matriz e repetir antes de abrir uma
hipótese causal.

## Matriz de otimizações

“Benefício” abaixo significa potencial a medir, nunca ganho já demonstrado.

| Funcionalidade | Estado atual | Compatibilidade | Evidência | Benefício esperado | Complexidade | Riscos | Recomendação |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Backend Ollama ROCm/HIP | Implementado e confirmado | Compatível com a RX 9060 XT | Log: ROCm/gfx1200/`rocm_v7_1`, 33/33 camadas na GPU; AMD lista gfx1200 no Windows | Evita CPU offload | Baixa para manter | Regressões de runner/driver; documentação do Ollama ainda defasada para RX 9000 | Manter como baseline e registrar backend/driver em toda rodada. |
| Backend Ollama Vulkan | Instalado, mas não selecionado para a dGPU | Compatível de forma condicional | Ollama habilita Vulkan no Windows e permite selecionar `GGML_VK_VISIBLE_DEVICES`; a execução atual seleciona ROCm | Comparação útil se a regressão for específica do ROCm | Baixa para microbenchmark, média operacional | Pode escolher a iGPU, mudar kernels e desempenho; não equivale a uma correção | Testar como braço isolado, fixando a dGPU; não promover sem superioridade repetida. |
| Flash Attention | Ativo por auto-detecção | Compatível e funcional | Runner registra Flash Attention habilitado; Ollama o usa automaticamente quando backend/dispositivo suportam | Menor memória em contexto crescente; possível efeito em throughput | Baixa | Forçar `1` pode não mudar nada; `0` é apenas controle e pode piorar | Manter `auto`; medir `auto/1/0` apenas para diagnosticar a regressão. |
| KV cache F16 | Implementado | Compatível | Log registra K/V F16, cerca de 256 MiB em 8k | Melhor fidelidade | Nenhuma | Maior VRAM em contextos maiores | Manter baseline. |
| KV cache Q8_0 | Ausente | Compatível se Flash Attention permanecer ativo | Ollama estima metade da memória de F16, com pequena perda dependente da tarefa | Libera aproximadamente metade do KV, não dos pesos | Baixa | Qualidade pode mudar; opção é global; economia atual é pequena | P2: testar somente após estabilizar decode ou se contexto/quant maior pressionar VRAM. |
| KV cache Q4_0 | Ausente | Compatível, mas pouco adequado à carga atual | Ollama estima um quarto da memória de F16 e perda pequena a média | Mais folga de KV | Baixa | Risco editorial maior; ganho irrelevante com KV atual pequeno | Não priorizar; usar apenas em cenário de contexto maior comprovado. |
| Prompt/prefix cache do Ollama | Parcial e mensurado | Compatível, com limitação do Qwen 3.5 híbrido | 36,6% dos tokens reportados como cacheados; logs mostram hits em reparos e reprocessamento integral em primeiros prompts | Reduz prefill repetido | Baixa para manter | Consome RAM; cache não reduz decode; estado híbrido limita reaproveitamento | Manter e medir por tipo de chamada. Não tratá-lo como solução para a regressão de decode. |
| Prefixo estático do prompt | Implementado em boa ordem | Compatível | System prompt e instruções/schema vêm antes dos metadados e transcript variáveis; reparo repete o prompt original | Maximiza prefixo comum e cache de reparo | Baixa | Reordenar sem teste altera fingerprint e comportamento editorial | Manter a ordem. Qualquer compactação deve ser A/B com validade e qualidade. |
| `keep_alive` de cinco minutos | Implícito e suficiente para a análise serial | Compatível | Default do servidor; chamadas consecutivas; carga total recente 14,821 s | Evita reload entre chunks | Baixa | Permanência excessiva disputa VRAM com Whisper/FFmpeg/outros modelos | Tornar explícito/configurável só para observabilidade. Não usar `-1` por padrão; descarregar ao fim de benchmark/model switch. |
| `num_ctx=8192` | Implementado e utilizado | Compatível, próximo do necessário | Prompts observados até cerca de 6,7k e respostas até cerca de 1,1k; contexto do runner 8k | Preserva a carga sem offload relevante | Baixa | Redução pode truncar; aumento consome memória e não acelera decode | Manter 8k. Testar valor menor apenas com prova de que 100% das requisições cabem com margem. |
| `num_batch=1024` automático | Parcial: runtime decide, aplicação não fixa | Compatível | Linha de comando do runner usa `-b 1024 -ub 1024`; API aceita `num_batch` | Pode alterar throughput de prefill e memória temporária | Baixa | Não melhora decode token a token; batch maior pode causar OOM ou regressão de kernel | Medir auto/512/1024; manter auto se não houver ganho reproduzível. |
| `num_predict=2048` | Implementado como teto | Compatível | Provider envia 2048; respostas recentes ficaram perto de 1,1k tokens por chamada | Teto menor falha mais cedo e pode conter respostas anômalas | Baixa | Truncar JSON invalida todo o chunk e força reparo/falha | Testar 1536 e 1280 somente com zero `length`/JSON truncado no corpus técnico e editorial. |
| Prefill | Parcialmente medido só em log | Compatível | API oferece duração própria; logs mostram que não domina a rodada lenta | Otimizações de cache/prompt/batch podem reduzir poucos segundos por chamada | Média para instrumentar | Otimizar a parcela errada mascara o gargalo real | Instrumentar primeiro; tratar como P1, depois do decode. |
| Decode | Gargalo confirmado, causa não verificada | Compatível | Cerca de 8–9,4 tok/s na rodada lenta versus cerca de 71–72 tok/s na calibrada | Recuperar o patamar anterior teria impacto dominante | Média para diagnosticar | Causa pode ser externa ao ClipForge; clocks/driver/backend variam | P0: microbenchmark por versão/backend e telemetria de GPU. |
| Constrained decoding por JSON Schema | Implementado | Compatível | `format` recebe JSON Schema v2 fechado e a saída ainda passa pelo validador determinístico | Reduz saídas fora do contrato e reparos | Já concluído | Gramática não garante semântica, índices ou qualidade | Manter exatamente; nunca substituir a validação determinística. |
| Schema também no texto do prompt | Implementado | Compatível | O mesmo schema está em `format` e no user prompt; o Ollama recomenda também aterrar o modelo com o schema no prompt | Pode melhorar aderência de modelos pequenos | Baixa para experimentar | Remover economiza tokens, mas pode aumentar reparos e custo total | Só A/B: schema completo, resumo e ausência, medindo tokens, validade e reparos. |
| Compactação segura do prompt | Ausente | Compatível condicionalmente | System prompt tem cerca de 590 palavras; instruções e schema são repetidos no reparo, mas o prefixo é cacheável | Menos prefill e contexto | Média | Pode piorar completude, segurança contra prompt injection, JSON e recall | P1 depois da instrumentação; versionar prompt/fingerprint e submeter ao gate editorial. |
| GGUF Q4_K_M 4B | Implementado | Compatível e com folga | Três modelos instalados usam Q4_K_M; Qwen 4B usa cerca de 3,13 GiB segundo `/api/ps` | Melhor chance de velocidade/folga na VRAM | Nenhuma | Menor precisão que quantizações superiores | Manter baseline. |
| GGUF Q5_K_M 4B | Ausente | Provavelmente compatível | llama.cpp mede aproximadamente 16% mais bits/peso que Q4_K_M em referência 8B; há folga local | Possível ganho de qualidade | Baixa para importar/testar | Pode ficar mais lento; qualidade editorial não é inferível de perplexidade | P1: comparar mesmo modelo e digest com microbenchmark + revisão editorial cega. |
| GGUF Q6_K 4B | Ausente | Provavelmente compatível | Referência llama.cpp usa cerca de 34% mais bits/peso que Q4_K_M; 4B ainda deve caber em 8 GiB | Possível ganho adicional de fidelidade | Baixa | Throughput pode cair; maior VRAM; benefício editorial pode ser nulo | P2 após Q5_K_M; exigir pelo menos 1 GiB de folga e nenhuma camada em CPU. |
| Q5/Q6 em modelos 8B | Ausente | Condicional e apertado | Qwen 8B Q4_K_M já alocou 5,77 GiB e atingiu 6,09 GiB de pico confiável | Possível qualidade | Baixa para testar, alta pressão de recurso | Q6/Q8 pode exceder 8 GiB, offloadar para CPU e degradar muito | Não priorizar nesta GPU; estimar e fazer load-only antes de inferência. |
| Safetensors/ONNX só por formato | Ausente | Condicional | Ollama aceita Safetensors e GGUF, mas o formato sozinho não cria kernels melhores; ONNX exige conversão/runtime distinto | Nenhum ganho garantido | Alta | Conversão, divergência de tokenizer/schema e manutenção | Descartar migração apenas por formato. |
| llama.cpp direto com ROCm | Ausente; Ollama já embute llama-server | Compatível | Logs mostram llama.cpp/ROCm funcional sob Ollama; `IHighlightProvider` permite outro adaptador | Isola overhead/políticas do Ollama e expõe métricas/controles finos | Média | Duplica lifecycle, templates, erros, health e observabilidade | P1 como provider experimental, usando o mesmo GGUF/payload; comparar antes de qualquer substituição. |
| llama.cpp direto com Vulkan | Ausente | Compatível condicionalmente | llama.cpp e Ollama fornecem Vulkan; Windows/AMD dispõe do driver | Segundo backend para localizar regressão | Média | Build/distribuição adicional; pode ser mais lento que ROCm | Incluir no provider experimental apenas se o braço Vulkan simples for estável. |
| ROCm/HIP nativo no Windows | Já efetivo via Ollama; SDK externo não instalado no worker | Compatível com gfx1200 | Backend atual usa ROCm 7.1; AMD lista RX 9060 XT | Melhor caminho AMD disponível na máquina | Média fora do Ollama | Alinhamento estrito driver/runtime; bibliotecas Windows ainda variam | Manter via Ollama; só instalar SDK separado para benchmark isolado de CT2/llama.cpp. |
| vLLM/PagedAttention/APC | Ausente | Incompatível nativamente; condicional via Linux/WSL | vLLM exige Linux, não suporta Windows nativo; suporta gfx1200 em Linux. APC só reduz prefill | Alta vazão multiusuário, não latência serial de decode | Alta | WSL/ROCm, modelos Safetensors, dependências e contrato novo; 8 GiB limitam | Não colocar no caminho crítico. Reavaliar apenas com concorrência real ou migração Linux já justificada. |
| ONNX Runtime/WinML | Ausente | Compatível em princípio com AMD/Windows | DirectML é mantido, mas novos recursos migraram a WinML; Generate API permanece preview | Integração Windows e suporte amplo | Alta | Conversão do Qwen, cobertura de operadores, structured output e performance desconhecidas | Não priorizar; só PoC se surgir modelo ONNX oficialmente suportado e benchmark promissor. |
| Speculative decoding | Ausente | Condicional | Runner registra “no implementations specified”; llama.cpp suporta draft/EAGLE/ngram, e Ollama expõe `draft_num_predict` quando há draft | Pode acelerar decode, o gargalo atual | Alta | Draft compatível/tokens, VRAM extra, aceitação baixa e mais variáveis | P2 depois de estabilizar decode; começar por ngram do llama.cpp sem segundo modelo, depois draft load-only. |
| Continuous batching | Ausente na aplicação | Tecnicamente compatível, inadequado hoje | Pipeline e benchmark são sequenciais; Ollama está com um slot/parallel=1 | Aumenta throughput com várias requisições | Alta | Aumenta contexto/VRAM, muda ordem/cancelamento e pode piorar latência | Adiar até existir demanda concorrente mensurada. |
| Prefix caching/PagedAttention avançado | Parcial no llama-server; PagedAttention ausente | Pouco vantajoso para carga serial | Cache atual beneficia reparos; vLLM documenta que prefix cache não reduz decode | Prefill compartilhado em alta concorrência | Alta | Memória e complexidade sem atacar gargalo | Manter cache atual; não migrar runtime por esta técnica. |
| faster-whisper/CT2 atual | Implementado em CPU | Compatível e protegido | `faster-whisper 1.2.1`, CTranslate2 4.8.5, wheel atual informa zero dispositivos GPU; worker força `cpu/int8`, lote 8, timestamps e probabilidades por palavra | Baseline correta para comparação | Nenhuma | Alterá-lo quebraria contrato protegido | Não alterar. Criar benchmark externo separado. |
| CTranslate2 ROCm no Windows | Ausente no ambiente, mas viável condicionalmente | RX 9060 XT é suportada pelo HIP SDK; CT2 4.9 documenta build ROCm Windows, porém sua validação publicada usa RDNA2/3 | CT2 passou a oferecer caminho ROCm; faster-whisper mantém word timestamps | Potencial aceleração grande de transcrição | Alta | Wheel/runtime específico, ausência de Flash Attention no build HIP, timestamps/confiança/WER podem mudar | Investigar em venv isolado, sem tocar no worker; só propor integração após equivalência funcional e de qualidade. |
| whisper.cpp Vulkan/ROCm | Ausente | Compatível por build | Projeto oficial documenta builds Vulkan e HIP; timestamps por palavra são experimentais e confiança tem formato distinto | Alternativa local AMD | Alta | Conversão de modelo/saída e equivalência de timestamps/probabilidade não garantidas; binário Vulkan Windows pode exigir build próprio | Benchmark externo de segunda linha; CT2 ROCm vem antes por menor mudança conceitual. |

Referências primárias para esta matriz:

- [FAQ do Ollama: keep-alive, concorrência, Flash Attention e KV cache](https://docs.ollama.com/faq)
- [contexto e offload no Ollama](https://docs.ollama.com/context-length)
- [structured outputs no Ollama](https://docs.ollama.com/capabilities/structured-outputs)
- [importação GGUF/Safetensors no Ollama](https://github.com/ollama/ollama/blob/main/docs/import.mdx)
- [quantizações e medições de referência do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md)
- [servidor, prompt cache e métricas do llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- [speculative decoding no llama.cpp](https://github.com/ggml-org/llama.cpp/blob/master/docs/speculative.md)
- [requisitos GPU/ROCm do vLLM](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/)
- [limite do automatic prefix caching do vLLM](https://docs.vllm.ai/en/latest/features/automatic_prefix_caching/)
- [DirectML no ONNX Runtime](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html)
- [CTranslate2 ROCm no Windows](https://opennmt.net/CTranslate2/building_rocm_windows.html)
- [faster-whisper e timestamps por palavra](https://github.com/SYSTRAN/faster-whisper)
- [whisper.cpp: Vulkan, HIP e timestamps](https://github.com/ggml-org/whisper.cpp)

## Priorização

### P0 — ajustes simples e diagnóstico

1. Estender somente a telemetria futura para registrar por chamada
   `prompt_eval_duration`, `eval_duration`, contagens, cache hit e taxas. Isso
   não muda prompt, schema ou resultado.
2. Executar microbenchmark frio/quente após reinício do Ollama e da máquina,
   confirmando versão, driver, ROCm/Vulkan, offload, `num_batch`, Flash
   Attention, KV e clocks/uso da GPU.
3. Reproduzir o decode lento com payloads fixos antes de qualquer tuning.
4. Comparar Flash `auto/1/0`, apenas como diagnóstico, e `num_batch`
   automático/512/1024. Manter o vencedor somente se o ganho for repetido.
5. Testar `num_predict` 1536/1280 como teto de segurança, exigindo zero
   truncamento e zero aumento de reparos. Manter `num_ctx=8192`.
6. Registrar `keep_alive` explicitamente no futuro para reprodução, sem mudar
   a política efetiva de manter o modelo entre chunks e descarregar entre
   modelos do benchmark.

### Resultado do P0 em 12/11/2026: medição concluída, correção pendente

O P0 de observabilidade foi implementado sem mudar os defaults produtivos. A
telemetria agora é persistida por chamada/tentativa com durações separadas de
load, prefill e decode, contagens, cache hit, tok/s, ms/token e overhead;
prompt, transcript e resposta bruta continuam descartados. `keep_alive=5m` e
`num_batch` opcional entram no request, configuração e fingerprint.

O harness `inference-benchmark-v1` usa payloads sintéticos fixos, distingue
cold/warm, alterna a ordem, descarrega entre braços e registra versões,
backend, modelo/digest/quantização, runner, RAM/VRAM, medianas e p95. Os testes
validam tanto o protocolo quanto os relatórios versionados. Protocolo e uso:
[INFERENCE_BENCHMARK.md](INFERENCE_BENCHMARK.md). Resultados:
[2026-11-12-summary.md](inference-benchmark/results/2026-11-12-summary.md).

A queda foi reproduzida como uma transição dentro do mesmo servidor: o decode
fixo saiu de aproximadamente 75 tok/s para 9,5 tok/s, permaneceu lento após
reinício apenas do Ollama e voltou a 73,87 tok/s após reboot completo do PC.
Isso confirma a intermitência e o local do gargalo, não a causa. Flash `on`
melhorou apenas 0,5% contra auto; Flash off piorou; batch 512/1024 não trouxe
ganho. Os tetos 1536/1280 passaram somente o gate técnico, durante o estado
lento, e não o editorial. Assim, Flash auto, batch auto, `num_predict=2048`,
`num_ctx=8192`, KV F16 e Ollama permanecem inalterados.

Isso não deve ser descrito como correção de desempenho. O trabalho tornou a
falha reproduzível e rejeitou ajustes que não funcionaram, mas não eliminou a
queda. Flash `auto/1/0`, batch auto/512/1024, `num_predict` 2048/1536/1280 e
reinício apenas do Ollama não produziram recuperação causal. O reboot completo
recuperou o patamar rápido naquela execução, porém a duração dessa recuperação
não foi provada e reboot é somente mitigação temporária.

Dar continuidade ao plano é apropriado, mas a próxima etapa deve isolar o
runtime antes de otimizar prompt ou quantização. A ordem recomendada é:

1. capturar o estado rápido e lento com clocks, energia, temperatura,
   utilização, VRAM, paginação e processos concorrentes sincronizados às
   métricas por chamada;
2. comparar ROCm e Vulkan na mesma dGPU, uma variável por vez;
3. executar llama.cpp direto como braço técnico com o mesmo GGUF/payload;
4. somente depois implementar o provider experimental atrás de
   `IHighlightProvider` e avançar para Q5_K_M ou A/B de prompt.

Essa sequência permite testar onde o problema pode estar sem atribuição
prematura: Ollama, backend ROCm/driver ou estado externo comum. Nenhuma dessas
causas está confirmada hoje.

A infraestrutura já permite um futuro braço Q5_K_M pelo mesmo contrato de
modelo/digest/quantização. Os demais P1 não foram iniciados: não há peso Q5
aprovado localmente, a regressão intermitente ainda não tem causa, e prompt,
provider ou transcrição alternativos exigiriam novos artefatos e gates. Nenhum
modelo grande foi baixado e nenhum provider ou worker foi alterado.

### Resultado parcial do P0.1 em 12/11/2026

O braço llama.cpp direto foi implementado antes de qualquer provider, usando o
GGUF/projector locais, ChatML, JSON Schema, sampler efetivo e contexto 8.192.
Em baixa concorrência, ROCm mediu 71,04 tok/s e Vulkan 82,56/83,61 tok/s. Sob
jogo, vídeo, commit próximo do limite e paginação, ROCm caiu para 8,18 tok/s e
Vulkan para 16,97 tok/s. Portanto o regime lento não depende da API externa do
Ollama e é compatível com estado externo comum. A carga não foi controlada e os
contadores de clock/potência/temperatura não existem nesta instalação, então
isso não demonstra mecanismo nem exclui sensibilidade diferente dos backends.

A repetição ROCm limpa em ordem invertida continua pendente; logo Vulkan não é
promovido. Os hashes de resposta também diferiram por backend, embora fossem
estáveis dentro de cada braço, de modo que equivalência semântica não foi
aprovada. A validação exata do payload sintético passou a ser calculada em
memória nas campanhas futuras. Evidência completa:
[resultado P0.1](inference-benchmark/results/2026-11-12-p01-causal-isolation.md).

### P1 — melhorias de software comparáveis

1. Comparar Q4_K_M e Q5_K_M do mesmo Qwen 3.5 4B, primeiro tecnicamente e
   depois em revisão editorial cega.
2. A/B de prompt: versão integral, schema textual resumido e compactação de
   instruções. JSON Schema v2 em `format`, defesa contra transcript não
   confiável e validação determinística são invariantes.
3. Provider experimental llama.cpp direto, primeiro ROCm e depois Vulkan,
   preservando `IHighlightProvider`, fingerprints, cancelamento, timeout,
   structured output, checkpoints e telemetria.
4. Benchmark de transcrição isolado com faster-whisper/CTranslate2 ROCm em
   venv próprio. O worker atual permanece byte a byte inalterado até o gate.

### P2 — mudanças arquiteturais

1. Q6_K 4B somente se Q5_K_M produzir ganho editorial insuficiente e ainda
   houver pelo menos 1 GiB de folga de VRAM sem offload.
2. Speculative decoding somente sobre decode estável, começando por ngram sem
   draft separado e registrando taxa de aceitação.
3. Batching/mais slots apenas quando houver carga concorrente real e um plano
   para ordem, cancelamento, checkpoints e VRAM.
4. vLLM/PagedAttention e ONNX/WinML ficam fora do roadmap ativo. Reabrir apenas
   diante de mudança para Linux/WSL, concorrência alta ou modelo oficialmente
   suportado que demonstre vantagem concreta.

## Plano de microbenchmark técnico

O microbenchmark não pontua qualidade editorial. Ele usa payloads reais já
validados, mas guarda no artefato apenas hashes/identificadores, não transcript
ou resposta bruta.

### Casos fixos

- `cold-load`: servidor sem modelo residente, um prompt completo;
- `warm-first`: mesmo payload com modelo residente e cache limpo/identificado;
- `shared-static-prefix`: outro chunk com o mesmo system prompt e schema;
- `repair-prefix`: prompt de reparo do mesmo chunk;
- `decode-fixed`: prompt curto e saída determinística limitada, apenas para
  medir estabilidade do decode;
- `long-real`: maior prompt real que ainda cabe em 8.192 tokens.

Cada caso deve rodar pelo menos cinco vezes após uma rodada de aquecimento, em
ordem alternada. Cold load deve ter três repetições com descarregamento
confirmado. Fixar alimentação/energia da GPU e registrar processos concorrentes.

### Metadados obrigatórios

- timestamp, commit do ClipForge, hash do payload e ID do caso;
- versão/digest/arquitetura/quantização do modelo e tamanho do projector;
- versão do Ollama/llama.cpp, backend efetivo, driver, dispositivo, camadas
  GPU/CPU e parâmetros completos do runner;
- Flash Attention, tipo de KV, contexto, batch/ubatch, parallel/slots,
  `keep_alive`, `num_predict`, temperatura, `think` e estado frio/quente;
- RAM/VRAM antes, pico e depois, `/api/ps`, working/private set e motivo de
  indisponibilidade de cada contador.

### Métricas por requisição

| Métrica | Cálculo/uso |
| --- | --- |
| Tempo de parede | Cronômetro do cliente; inclui transporte e serialização. |
| Load | `load_duration`; separar primeira carga de chamadas quentes. |
| Prefill | `prompt_eval_duration`, tokens totais/cacheados/não cacheados e tokens não cacheados/s. |
| Cache | `cached / prompt`, discriminado entre primeiro prompt, outro chunk e reparo. |
| Decode | `eval_duration`, `eval_count`, tokens/s e ms/token. |
| Overhead | `total - load - prompt_eval - eval`, sem permitir valor negativo após tolerância de relógio. |
| Resultado | `done_reason`, HTTP, timeout, OOM, JSON válido, reparo necessário e hash canônico da resposta validada. |
| Recursos | Pico/residente de RAM e VRAM, offload e qualquer throttling/clocks disponível. |
| Distribuição | Mediana, p95, mínimo, máximo e coeficiente de variação por caso. |

### Matriz em etapas

1. **Reprodução:** configuração atual, servidor recém-iniciado e depois quente.
2. **Backend:** ROCm atual e Vulkan na mesma dGPU; CPU apenas como controle, não
   candidato de produção.
3. **Runner:** Flash `auto/1/0`; batch automático/512/1024; KV F16/Q8_0.
4. **Limites:** `num_predict` 2048/1536/1280; contexto só abaixo de 8192 se o
   caso mais longo couber com margem documentada.
5. **Pesos:** Q4_K_M/Q5_K_M e, condicionalmente, Q6_K do mesmo modelo.
6. **Engine:** Ollama versus llama.cpp direto usando o mesmo GGUF, template,
   schema, prompt, sampler e backend.
7. **Avançado:** speculative decoding apenas após as etapas anteriores.

Alterar uma dimensão por vez. Mudança de versão do Ollama, driver, modelo ou
prompt reinicia a baseline; não misturar resultados.

### Critérios de decisão

- Um ajuste simples só entra no perfil se melhorar em pelo menos 10% a mediana
  da métrica-alvo em dois ciclos independentes, sem piorar p95 em mais de 5%,
  sem erro e sem aumentar a variabilidade de forma material.
- Otimização de decode é julgada por `eval_duration/eval_count`; otimização de
  prompt por `prompt_eval_duration` e cache. Tempo total sozinho não basta.
- A configuração deve manter 100% GPU, pelo menos 1 GiB de VRAM livre no pico,
  nenhuma paginação sustentada e estabilidade por 30 minutos.
- Teto de saída/prompt só passa com zero truncamento, zero schema inválido e
  nenhuma alta de reparos no corpus técnico.
- Quantização, prompt, sampler, runtime alternativo ou speculative decoding
  exigem depois uma rodada editorial cega. O microbenchmark pode rejeitar uma
  opção lenta/instável, mas nunca aprovar qualidade.
- Provider alternativo deve preservar descriptor/fingerprint, JSON Schema v2,
  validação determinística, cancelamento, timeout, checkpoints, SQLite,
  execução local e ausência de resposta bruta persistida.

## Benchmark separado de transcrição AMD

Esta trilha não modifica `worker/transcription/transcribe.py`, requirements nem
configuração. Criar um venv e diretório de saída temporários e comparar:

1. baseline atual: faster-whisper 1.2.1, CT2 4.8.5, `small.en`, CPU INT8, dez
   threads, lote 8;
2. faster-whisper com wheel/build CT2 ROCm compatível com gfx1200;
3. opcionalmente whisper.cpp Vulkan e HIP com `small.en` equivalente.

Usar os mesmos áudios e medir tempo de parede, real-time factor, RAM/VRAM,
WER/CER em amostra revisada, contagem/texto de palavras, erro absoluto de início
e fim por palavra, cobertura de probabilidades/confiança, idioma e falhas. O
candidato só é integrável se mantiver timestamps por palavra, probabilidades
utilizáveis, JSON/SRT equivalentes, cancelamento e precisão; velocidade isolada
não basta. No whisper.cpp, timestamps por palavra são documentados como
experimentais, portanto ele começa atrás do CT2 ROCm na prioridade.

## Invariantes fora de escopo

Nenhuma proposta desta trilha altera chunking, Whisper atual, legendas,
renderização ou fluxo de mídia. Permanecem obrigatórios `IHighlightProvider`,
fingerprints, checkpoints, cancelamento, SQLite, execução local, JSON Schema v2
e validação determinística. Itens de chunking são tratados em trabalho separado
e não podem ser usados para explicar ou “corrigir” este benchmark técnico.
