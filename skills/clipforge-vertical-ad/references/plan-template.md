# Plano de edição (apresentar e esperar aprovação)

Apresente no chat, antes de qualquer render:

1. **Correções de premissa:** por exemplo, paleta do manual em vez da do briefing, ou uma frase do roteiro que o apresentador não gravou.
2. **Estilo:** o da ficha do canal ou o que o usuário escolheu, em uma linha por decisão: estrutura, ritmo, legenda, elementos na tela, efeitos, trilha, cor, capa e final.
3. **Variante e destinos:** anúncio (`ad`, tela final com CTA) ou orgânico (`organic`, tela final da duração combinada, ou loop sem tela final); onde o vídeo vai rodar (`destinations`: Reels, anúncio da Meta, TikTok, Shorts), porque isso define as áreas seguras.
4. **Enquadramento:** onde fica o apresentador e onde entram os elementos de interface (o lado para onde ele olha), dentro da área segura dos destinos (comum a todos: x 120–780 × y 288–1248).
5. **Cortes:** os trechos do bruto, com a fala real de cada um e o motivo da escolha (fala completa, fim de frase, sem ditado).
6. **Tabela**, uma linha por momento, do primeiro quadro ao último. Cada elemento, corte ou efeito tem um motivo que você consegue dizer. Coluna que o estilo não usa sai da tabela:

| Tempo | Fala (trecho) | Legenda | O que se vê | Motivo | Som |
|---|---|---|---|---|---|
| | | | | | |

7. **O que fica de fora e por quê:** o resultado da conferência de conteúdo arriscado do passo 1 do [SKILL.md](../SKILL.md) (telas de terceiros, pirataria ou contorno de proteção, marcas em destaque, dados de clientes, palavrões). Para cada ocorrência, dê o tempo no bruto, o que é e a decisão:
   - **esconder** com `takes[].redact` (desfoque ou tarja na região, com caixas que acompanham o movimento; [edit-json.md](edit-json-extras.md#tarja-e-desfoque-redact)), quando o problema é só parte do quadro e o trecho vale a pena;
   - **cortar**, quando está na fala, ocupa o quadro todo ou levaria junto o sentido do trecho;
   - **manter**, com o motivo (por exemplo, uma miniatura ilegível no canto).

   Sem nada a apontar, escreva «nada a esconder ou cortar». Exemplo:

   | Tempo no bruto | O que aparece | Decisão | Como |
   |---|---|---|---|
   | IMG_0326 17,2–19,6 | Ícones de um pack de terceiros na tela do console | Esconder | `redact` blur com chaves a cada 0,4 s |
   | IMG_0327 40,1–42,0 | Piada sobre pirataria na fala | Cortar | A frase sai do R3 |

8. **Aberturas alternativas (opcional):** 2 ou 3 aberturas sobre o mesmo miolo (`hooks[]`: outro título, outro trecho de abertura ou outra introdução), para Trial Reels ou teste de anúncio. Cada uma vira uma entrega com o id no nome.
9. **Pendências:**
   - trilha, se o estilo tiver uma: qual faixa, com que licença, e se o usuário já a ouviu;
   - fonte e logo: se não houver kit da marca;
   - qualquer dado da interface que precise ser real em vez de fictício.
10. **Duração prevista e entrega:** caminho `Clips\<Projeto>\NNN - Título.mp4`, sem sobrescrever entregas anteriores.
