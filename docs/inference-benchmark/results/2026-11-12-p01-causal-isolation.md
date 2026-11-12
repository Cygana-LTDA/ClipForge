# P0.1 — isolamento causal da inferência em 12/11/2026

## Conclusão permitida

O estado inicial da máquina estava rápido. Três probes do Ollama com o caso
`decode-fixed` registraram 74,94, 75,89 e 76,01 tok/s; uma chamada direta ao
runner gerenciado pelo Ollama registrou 73,34 tok/s. Nenhum serviço ou máquina
foi reiniciado antes dessas medições.

O braço independente de llama.cpp reproduziu tanto o estado rápido quanto o
estado lento. Em baixa concorrência, ROCm mediu 71,04 tok/s e Vulkan mediu
82,56 e 83,61 tok/s. Durante jogo e vídeo declarados pelo usuário e observados
na mesma dGPU, ROCm caiu para 8,18 tok/s e Vulkan para 16,97 tok/s. As cinco
campanhas tiveram dez chamadas medidas, dois ciclos, zero erro, zero JSON
inválido e um hash estável dentro de cada backend.

Isso é incompatível com atribuir a regressão somente ao lifecycle ou à API do
Ollama: llama.cpp direto também chegou ao regime lento. O fato de ambos os
backends caírem sob forte concorrência e pressão de memória é compatível com
estado externo comum. Não prova o mecanismo, pois clocks, potência,
temperatura e limites térmicos/energéticos não estão disponíveis, e a carga do
jogo não foi controlada. Vulkan permaneceu mais rápido que ROCm nas campanhas
observadas, mas a segunda perna ROCm ocorreu sob carga diferente; portanto não
há A/B pareado suficiente para promover Vulkan nem para atribuir a causa à
trilha ROCm/driver.

Os defaults produtivos permanecem Ollama, ROCm auto-selecionado, Flash `auto`,
batch automático, `num_predict=2048`, `num_ctx=8192`, KV F16 e um slot. Nenhum
provider, modelo ou worker foi alterado.

## Campanhas

| Campanha | Decode mediana | Faixa | Parede mediana | Estado observado |
| --- | ---: | ---: | ---: | --- |
| llama.cpp ROCm baixa concorrência | 71,04 tok/s | 70,62–72,79 | 16,57 s | 3D concorrente médio 1,5%; vídeo 6,0% |
| llama.cpp Vulkan baixa concorrência A | 82,56 tok/s | 82,02–82,69 | 14,29 s | 3D 5,7%; vídeo 7,1% |
| llama.cpp Vulkan baixa concorrência B | 83,61 tok/s | 81,51–84,17 | 14,12 s | 3D 2,5%; vídeo não observado |
| llama.cpp ROCm contended | 8,18 tok/s | 8,00–8,92 | 143,46 s | jogo/vídeo; 3D médio 19,4%, pico 58% |
| llama.cpp Vulkan contended | 16,97 tok/s | 16,59–17,15 | 69,30 s | jogo/vídeo; 3D médio 81,1%, pico WDDM 106% |

Os percentuais WDDM são contadores por engine e podem ultrapassar 100% em uma
amostra agregada; não equivalem a potência ou ocupação física total da GPU.

ROCm contended teve somente 69 MiB de RAM disponível no mínimo, commit máximo
de 29,90/33,11 GiB, p95 de 13.272 páginas/s, leituras de página em 465/956
amostras e escritas em 14. O processo do jogo chegou a aproximadamente 4,39
GiB privados. Vulkan contended chegou a 3 MiB disponíveis e 29,88/33,11 GiB de
commit; também houve paginação, mas com p95 menor, 770 páginas/s. Isso confirma
pressão severa e variável, não causalidade isolada.

Os hashes canônicos diferiram por backend: ROCm produziu 1.172 tokens e hash
`190eb83a…`; Vulkan, 1.174 tokens e `43ea8f83…`. O schema foi respeitado e o
JSON parseou, mas a versão executada do harness não validava em memória a
sequência exata `0..255`. A validação determinística foi adicionada depois
destas campanhas; os hashes diferentes impedem afirmar equivalência semântica
ou usar esta rodada como gate de provider.

## Telemetria e privacidade

Cada relatório alinha `startedAt`/`completedAt` das chamadas com amostras de
estado de aproximadamente 1 s: engines WDDM por PID/LUID, VRAM dedicada e
compartilhada, RAM disponível, commit/limite, páginas/s, leituras/escritas e
processos concorrentes com CPU e memória. Os artefatos registram como
indisponíveis, com motivo, clock, potência, temperatura e limites. Não contêm
prompt, transcript, resposta bruta, linha de comando ou caminho de mídia.

Artefatos completos e SHA-256:

- `2026-11-12-p01-direct-rocm-low-contention.json` —
  `e391a815672f363f6e941a366b385b2b384abc350ca2149d491741d7858377e9`;
- `2026-11-12-p01-direct-vulkan-low-contention-a.json` —
  `8be123dc20a9dc7d45adefd8b59708372f48933c77f23cb6f21587fbd68da13b`;
- `2026-11-12-p01-direct-vulkan-low-contention-b.json` —
  `137f1c1472db1c828b634b5473773e8a393b6a0107d389d57f8789195c8bd34a`;
- `2026-11-12-p01-direct-rocm-contended.json` —
  `bcdb1e4264a6662ede37508dd5086127a27123ae06696d673813036e71214a8b`;
- `2026-11-12-p01-direct-vulkan-contended.json` —
  `b6923c61d15dd1c2f31be263e8d7221628b30259e5936db1a26cb3a1727dd353`.

## Próxima repetição válida

Repetir ROCm→Vulkan e Vulkan→ROCm com jogo, vídeo e outros consumidores de
memória fechados, sem reiniciar entre os braços, e depois repetir o mesmo par
quando o Ollama voltar espontaneamente a ~9 tok/s. Se todos os braços diretos
continuarem rápidos enquanto só o Ollama estiver lento, a hipótese de
lifecycle/política do Ollama ganha força. Se ROCm ficar lento e Vulkan rápido
sob estado equivalente, ganha força a hipótese ROCm/driver. Se ambos caírem
com pressão de RAM/paginação ou concorrência de GPU, ganha força a hipótese de
estado externo comum. Cada leitura ainda exige dois ciclos independentes.
