---
name: clipforge-narrative-production
description: Faz um vídeo narrado deitado (16:9) na Produção narrativa do ClipForge, do tema ao pacote para upload manual, com pauta, dossiê de fontes, roteiro, imagem por cena, render, títulos, capa e aprovações gravadas, ou só uma dessas etapas. Vídeo narrado em pé, ou animação sem dossiê, é da clipforge-animation-composer; cortes e geração da voz têm Skill própria.
metadata:
  version: "1.1.0"
  requests: "faz um vídeo narrado deitado sobre X, com pesquisa e roteiro; compara esses temas para uma produção; organiza as pautas; monta o dossiê com fontes; escreve o roteiro da produção; monta e renderiza a produção; faz título, descrição e capa"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-animation-composer: aqui a peça passa por briefing, dossiê, roteiro e aprovações gravados na API, com revisões próprias, e pode nem ter animação."
---

# Produção narrativa: do tema ao pacote

Uma produção é um projeto da API com etapas e revisões que não mudam depois de gravadas. Você pode conduzir tudo ou só uma etapa. O que vale em todas (simular, gravar, retomar, parar na decisão da pessoa) está em [operar pela API](references/operacao.md), que se lê uma vez. Arquitetura: `docs/index.html#producao-narrativa`.

## Antes de criar

1. Confira se é aqui: esta Skill só faz vídeo deitado e grava pauta, dossiê e aprovações. O pedido fala em TikTok, Reels ou Shorts, ou em vídeo em pé? É da [`clipforge-animation-composer`](../clipforge-animation-composer/SKILL.md). O pedido não diz o formato? Pergunte onde vai passar. Depois, identifique a instância local, a produção ou a pauta, e até onde o usuário pediu para ir. Consulte a API antes de continuar um trabalho anterior.
2. **Deitado e com fontes também sai como animação.** As duas pesquisam e narram. Mostre a diferença, porque o usuário costuma não saber que há escolha:

   | | Aqui | [Animação](../clipforge-animation-composer/SKILL.md) deitada |
   |---|---|---|
   | Imagem | um arquivo por parágrafo: foto, vídeo ou peça pronta | cenas desenhadas pelo motor, com a mídia do usuário se ele quiser |
   | Música | não | sim, do catálogo |
   | Legenda | o parágrafo inteiro | por palavra, se ele quiser |
   | Decisões do usuário | duas por parágrafo e mais seis: [66 a 126 em 10 minutos](references/operacao.md#quantas-decisões) | narrativa, briefing, pesquisa, roteiro, voz e vídeo, em qualquer duração |
   | No fim | MP4 com títulos, descrição, capa e créditos num ZIP | MP4 |
3. Antes do roteiro, tenha o estilo do canal: a ficha aprovada ou o [passo comum](../../canais/README.md) com o usuário. O teste pequeno do roteiro é um parágrafo para ler em voz alta.
4. Antes de fazer uma imagem ou uma peça, [procure na biblioteca](../clipforge-asset-library/SKILL.md) o que já existe.

## O programa exige

- **Ordem das aprovações.** Dossiê só com briefing aprovado; roteiro só com briefing e dossiê aprovados; narração e cenas só com roteiro aprovado; timeline só com a narração e todas as cenas escolhidas; pacote só com o vídeo final e o checklist aprovados.
- **Quem decide é a pessoa.** Briefing, tema, fatos, roteiro, trechos da voz, imagem de cada cena, vídeo final e checklist são decididos por ela, na sessão dela. A API responde 403 a um agente. Nunca registre a decisão no lugar dela nem tire os campos de agente para isso.
- **Formato e idioma.** O briefing aceita `16:9` e `en` ou `pt-BR`. O roteiro e a narração seguem o idioma do briefing.
- **Fato tem fonte.** Parágrafo `factual` cita uma afirmação verificada do dossiê. Ficção nunca é `factual`.
- **Material com origem.** Imagem e B-roll entram com autor, licença ou autorização, e data. O programa não busca nem baixa mídia.
- **O tempo vem da voz.** A duração e a ordem das cenas saem da narração aprovada, e a legenda aparece na fala do parágrafo.
- **Nada é publicado.** O fim é um ZIP local para upload manual.

## O sistema sabe fazer

| Etapa | Abra quando for |
|---|---|
| Regras de toda gravação, jobs, conflito, resposta perdida, relatório | [operar pela API](references/operacao.md) |
| Pesquisar e comparar temas (Google Trends, YouTube, Analytics do canal) | [oportunidades](references/oportunidades.md) |
| Criar e organizar pautas, notas, materiais e checklist, e mandar à produção | [planejamento](references/planejamento.md) |
| Criar a produção, revisar o briefing, cancelar, retomar | [produção e briefing](references/producao-e-briefing.md) |
| Montar o dossiê com fontes, afirmações, evidências e lacunas | [pesquisa](references/pesquisa.md) |
| Exportar o contexto, escrever e importar o roteiro | [roteiro](references/roteiro.md) |
| Conta, medida ou símbolo no texto, ficção e hipótese | [escrever para a voz](references/escrita-para-voz.md) |
| Gerar e ouvir a narração | a Skill [`clipforge-narration-producer`](../clipforge-narration-producer/SKILL.md) |
| Imagem ou vídeo de cada cena, créditos, peça deitada do ClipForge | [materiais](references/materiais.md) |
| Enquadramento, movimento, cortes entre cenas | [montagem](references/montagem.md) |
| Prévia, vídeo final, jobs, reaproveitamento | [render](references/render.md) |
| Títulos, descrição, capítulos, capa e o ZIP | [publicação](references/publicacao.md) |
| Conferir uma mudança no código desta área | [conferência](references/conferencia.md) |

Hoje o programa **não** faz: vídeo em pé, música na timeline (revisão nova leva `music: null`), busca em banco de imagem, legenda palavra por palavra, texto desenhado na capa, agendamento ou publicação. Se o pedido depende disso, diga antes de começar.

## Você escolhe

Com o usuário ou pela ficha do canal, e nada disto tem um padrão recomendado:

- o tema, o ângulo, o público e a duração;
- a estrutura: livre, com os blocos na ordem que a história pedir, ou gancho, desenvolvimento, desfecho e conclusão;
- a abertura, o tom, o tamanho das frases, as pausas, o que fica em suspenso;
- o visual de cada cena: foto do usuário, animação, sala 3D, pixel art, mapa, um quadro parado; e o movimento ou a falta dele;
- o corte seco ou a passagem pelo preto;
- quantos títulos e capas mostrar, o jeito de titular, capa com ou sem texto, capítulos ou não.

Exemplos, para abrir ideias e não para copiar: a história de um objeto contada de trás para frente; um passeio por um mapa em que cada cidade é um bloco; uma única cena longa com a voz em primeira pessoa; perguntas de crianças respondidas uma a uma.

## Conduzir de ponta a ponta

Avance uma etapa por vez, na ordem da tabela. No primeiro gate humano pendente, entregue o link da produção, o ID da revisão, a decisão necessária e o que há para conferir, e retome depois de ler o estado de novo. Uma produção ativa pode ter aprovações antigas no histórico: use só a que vale agora.

Enquanto espera, faça o trabalho autorizado que não depende da decisão, como rascunhar títulos a partir do roteiro aprovado. Se a API disser que uma revisão de origem mudou, volte ao primeiro gate afetado e preserve os resultados anteriores. Pare no pacote local verificado.
