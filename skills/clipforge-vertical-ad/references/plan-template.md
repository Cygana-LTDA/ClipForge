# Plano de edição (apresentar e esperar aprovação)

Apresente no chat, antes de qualquer render:

1. **Correções de premissa:** por exemplo, paleta do manual em vez da do briefing, ou uma frase do roteiro que o apresentador não gravou.
2. **Variante e destinos:** anúncio (`ad`, tela final com CTA) ou orgânico (`organic`, tela final de 1,5–2,5 s ou loop sem tela final); onde o vídeo vai rodar (`destinations`: Reels, anúncio da Meta, TikTok, Shorts), porque isso define as áreas seguras.
3. **Enquadramento:** onde fica o apresentador e onde entram os elementos de interface (o lado para onde ele olha), dentro da área segura dos destinos (comum a todos: x 120–780 × y 288–1248).
4. **Cortes:** os trechos do bruto, com a fala real de cada um e o motivo da escolha (completo, olhando para a câmera, fim de frase, sem ditado).
5. **Tabela.** Um evento visual novo a cada ~1,5–3 s, só com informação nova; a coluna "Motivo" diz qual (informação, ênfase, prova ou virada). Frase de impacto pode segurar o plano. Glitch só nas viradas reais (no máximo 2):

| Tempo | Fala (trecho) | Legenda (palavra-chave em **[pílula]**) | Elemento visual | Motivo | Efeito sonoro | Cor |
|---|---|---|---|---|---|---|
| 0,0–4,0 | — (cena criada) | Título: "Quem responde / no **[sábado?]**" | Celular com o chat; o cliente envia a pergunta | Gancho (problema) | Digitação, envio, tique | Rosa Destaque (problema) |
| 4,0–4,9 | R1: "Fora do horário," | "Fora do **[horário,]**" | O celular encolhe para o canto e aparece o selo "Fora do horário" | Informação | Whoosh, pop | Rosa Destaque |
| 4,9–5,3 | "o IRISAC" | "o **[IRISAC]**" | Glitch de marca com o logo | Virada | Glitch e impacto (virada da trilha) | Passa à cor da marca |
| … | … | … | … | … | … | … |
| fim | — (tela final) | — | Logo, frase de valor, botão clicado, link na bio | CTA | Glitch, clique, final da trilha | Marca |

6. **O que fica de fora e por quê:** o resultado da conferência de conteúdo arriscado do passo 1 do [SKILL.md](../SKILL.md) (telas de terceiros, pirataria ou contorno de proteção, marcas em destaque, dados de clientes, palavrões). Para cada ocorrência, dê o tempo no bruto, o que é e a decisão:
   - **esconder** com `takes[].redact` (desfoque ou tarja na região, com caixas que acompanham o movimento; [edit-json.md](edit-json-extras.md#tarja-e-desfoque-redact)), quando o problema é só parte do quadro e o trecho vale a pena;
   - **cortar**, quando está na fala, ocupa o quadro todo ou levaria junto o sentido do trecho;
   - **manter**, com o motivo (por exemplo, uma miniatura ilegível no canto).

   Sem nada a apontar, escreva «nada a esconder ou cortar». Exemplo:

   | Tempo no bruto | O que aparece | Decisão | Como |
   |---|---|---|---|
   | IMG_0326 17,2–19,6 | Ícones de um pack de terceiros na tela do console | Esconder | `redact` blur com chaves a cada 0,4 s |
   | IMG_0327 40,1–42,0 | Piada sobre pirataria na fala | Cortar | A frase sai do R3 |

7. **Ganchos alternativos (opcional):** 2 ou 3 aberturas sobre o mesmo miolo (`hooks[]`: outro título, outro trecho de abertura ou outra introdução), para Trial Reels ou teste de anúncio. Cada uma vira uma entrega com o id no nome.
8. **Pendências:**
   - trilha: até 3 opções do Pixabay sem Content ID, e o usuário escolhe;
   - fonte e logo: se não houver kit da marca;
   - qualquer dado da interface que precise ser real em vez de fictício.
9. **Duração prevista e entrega:** caminho `Clips\<Projeto>\NNN - Título.mp4`, sem sobrescrever entregas anteriores.
