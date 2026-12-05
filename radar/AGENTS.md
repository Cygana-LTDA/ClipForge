
# Radar de Conteúdo

Este diretório orienta a pesquisa de tendências para o ClipForge. Siga também o `AGENTS.md` da raiz. A coleta é feita pelo agente no navegador. O ClipForge recebe os resultados por arquivo versionado, valida, preserva e exibe os dados localmente. Para executar uma rodada recorrente, siga o passo a passo da [skill Radar de Conteúdo](../skills/clipforge-content-radar/SKILL.md).

## Rodada de pesquisa

1. Confirme o modo `lotus`, `clipes` ou `canal-dark`, leia o respectivo JSON em `config/` e registre os parâmetros escolhidos. Campos em branco indicam pontos a personalizar. Use as hipóteses declaradas da configuração para uma pesquisa geral.
2. Consulte o banco e o histórico em `/radar` ou `GET /api/radar`. Procure temas e ângulos equivalentes. Reuse a chave de uma ideia do mesmo modo quando houver evidência nova e preserve o registro anterior. Use uma nova chave para um ângulo editorial realmente distinto.
3. Use as fontes da configuração, os filtros públicos do navegador e as janelas de 24 horas, 7 dias e 30 dias quando aplicáveis. Registre o horário de acesso com fuso, a consulta executada, região, ordenação e janela efetiva. Use `live` para uma leitura simultânea e `other` para uma janela diferente ou indefinida. Documente substituições, filtros que misturam datas e amostras que não representem o mercado.
4. Examine consultas relacionadas e em ascensão, publicações recentes, concorrentes, criadores e formatos. Cruze plataformas quando houver dados compatíveis. Separe contagens exibidas, índices relativos, recortes de busca e leituras pontuais. Conserve unidades, arredondamentos e qualificadores como `+`. Uma leitura pontual de espectadores ou visualizações não mede crescimento. Um índice relativo do Google Trends não mede volume absoluto.
5. Preserve as exportações oficiais como bytes originais. Onde a exportação não estiver disponível, arquive o texto relevante exibido no navegador como trecho de consulta. Registre bloqueio, autenticação exigida, indisponibilidade ou consulta fora do recorte. Siga com outras fontes e registre os limites da comparação. Uma rodada sem evidência utilizável pode entrar no histórico com zero ideias.
6. Recomende um público, título, gancho, formato, dificuldade, urgência e ação executável para cada ideia. Ancore a justificativa nas observações registradas. Identifique hipóteses de baixa concorrência e de potencial como avaliações editoriais e declare quando a cobertura for pequena. Informe os limites de produção e, no modo Clipes, trate transmissões como referências até confirmar material próprio ou autorizado. Evite atribuir um trecho específico sem conferi-lo.
7. Use as prioridades abaixo e escreva um resumo com ações sugeridas e limitações. Inclua rascunho de roteiro quando houver evidência e material suficientes para propor uma montagem. Pesquise em leitura pública. Envio de mensagens, publicação, mudanças de conta, uso de meios pagos e downloads de mídia seguem a autorização do usuário e os fluxos existentes do ClipForge.

## Fontes e recorte por modo

- [Google Trends](https://trends.google.com.br/) para termos, consultas relacionadas e tendências por região.
- [YouTube](https://www.youtube.com/) para conteúdo recente, concorrência, Shorts e transmissões.
- [TikTok Creative Center](https://ads.tiktok.com/business/creativecenter/) para formatos, palavras-chave e referências.
- [Instagram](https://www.instagram.com/) para Reels, criadores e perfis de referência.
- [Reddit](https://www.reddit.com/) para linguagem do público, comunidades e dúvidas recorrentes.
- [Twitch](https://www.twitch.tv/) para categorias, streams, criadores e momentos a conferir.

Em Lotus, relacione formato, referência visual e ideia de Reel ao serviço e ao público do projeto. Em Clipes, identifique jogo, criador ou transmissão e o momento a decupar. Em Canal Dark, registre nicho ou subnicho, intenção da consulta, ângulo em relação aos concorrentes e uma proposta de título e thumbnail.

## Nota editorial

| Critério | Máximo | Avaliação |
| --- | ---: | --- |
| Demanda | 30 | Intensidade e qualidade dos sinais observados. |
| Momento | 25 | Recência do sinal, duração provável da pauta e janela de produção. |
| Aderência | 20 | Compatibilidade com público, modo e objetivo declarados. |
| Diferenciação | 15 | Ângulo editorial em relação à oferta da amostra da concorrência. |
| Viabilidade | 10 | Recursos, tempo, material e autorizações conhecidos. |

A prioridade é alta de 75 a 100, média de 50 a 74 e baixa abaixo de 50. Use `today` para o dia da pesquisa, `this-week` para a semana da pesquisa e `evergreen` para uma pauta sem prazo imediato. A nota é uma avaliação editorial e os dados observados continuam acessíveis nas fontes.

## Pacote e importação

O contrato `clipforge.radar-research` v1 é um objeto JSON com `contract`, `version`, `id` (UUID novo por rodada), `mode`, `researchedAt` (ISO 8601 com fuso), `region`, `language`, `scope`, `summary`, `evidence`, `ideas` e `captures`. As listas `ideas` e `captures` podem estar vazias. Use `radar/pacote-modelo.json` como estrutura. Os estados de uma consulta são `observed`, `limited`, `blocked`, `unavailable`, `login-required` e `not-checked`. Registre `limitation` para as consultas de estado diferente de `observed`. Registre `observed` com o texto da observação quando houver dados utilizáveis. Referencie um arquivo bruto pelo seu nome em `capture` e inclua em `captures` o nome, o tipo `official-export` ou `browser-excerpt` e `content` com os bytes em Base64.

Para cada ficha, use uma `key` estável em ASCII minúsculo com hífens e inclua `theme`, `evidenceIds`, `audience`, `videoIdea`, `title`, `hook`, `format`, `difficulty` (`low`, `medium` ou `high`), `urgency`, `score` (`demand`, `momentum`, `fit`, `differentiation` e `feasibility`), `rationale`, além dos campos opcionais `script` (Markdown) e `thumbnail` (conceito visual). Apenas consultas com dados observados podem sustentar uma ficha. As plataformas no contrato são `google-trends`, `youtube`, `tiktok`, `instagram`, `reddit` e `twitch`.

Na interface, use **Importar pesquisa → Validar pacote → Adicionar ao Radar**. Para importação via API, envie os bytes do JSON com `Content-Type: application/json` a `POST /api/radar/imports/preview`, confira o efeito por chave e aplique os mesmos bytes em `POST /api/radar/imports/apply`. O replay do mesmo arquivo é idempotente. Um pacote corrigido após o registro precisa de outro ID. Consulte o histórico para confirmar a gravação. Os status de produção podem ser editados no dashboard.

## Referências em vídeo

Registre cada vídeo que puder servir de referência em uma evidência distinta com seu link direto e o motivo da seleção. O Radar oferece apenas URLs permitidas de vídeos associados a observações utilizáveis. No Histórico, a pessoa confirma seleção, formato e autorização por item. A fila grava a mídia e o briefing na pasta de referências da rodada. Pesquisa e aprovação de ideia não concedem autorização para baixar mídia.
