---
name: clipforge-clips-from-video
description: Transforma um vídeo, live ou link autorizado em clipes prontos no ClipForge - baixa, transcreve, escolhe os trechos, importa candidatos, monta cortes simples ou um clipe montado, corrige e renderiza. Use para qualquer uma dessas etapas ou para o caminho inteiro; não para editar uma sequência na tela Edição nem para publicar.
metadata:
  version: "1.1.3"
  requests: "corta os melhores momentos desse vídeo; faz clipes dessa live; baixa esse link; baixa só o trecho de 10:00 a 12:00; escolhe os trechos desse pacote; importa esses candidatos; divide a tela com a câmera em cima; muda a legenda do corte 12"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-editorial-editing: aqui o trabalho começa num vídeo longo e termina em vários arquivos curtos; lá ele muda uma sequência que já existe."
---

# Clipes a partir de um vídeo

O caminho completo é: fonte, transcrição, escolha dos trechos, importação, clipe, conferência. Entre por onde o pedido começa e pare onde ele acaba. Pedir só a escolha não autoriza importar; pedir só a importação não autoriza criar clipes. O caminho inteiro, com o que registrar para retomar depois de uma queda, está em [o fluxo completo](references/pipeline-workflow.md).

## Antes de criar

1. Confirme `GET http://127.0.0.1:5187/api/health` e resolva o projeto por ID ou nome. Suba o ClipForge (`scripts/start.ps1`) só quando o pedido é para operá-lo e ele não está aberto.
2. A aparência do clipe vem da ficha do canal ou é construída com o usuário pelo [passo comum](../../canais/README.md). O teste pequeno é um corte curto ou um trecho do clipe. Escolher trechos não cria estilo: para isso basta a ficha ou uma pergunta.
3. Trilha, efeito ou logotipo: [procure na biblioteca](../clipforge-asset-library/SKILL.md) antes de fazer outro.

## Dois tipos de clipe

Decida primeiro, com o usuário, porque o resultado é diferente. Nenhum dos dois é o padrão: diga qual você entendeu.

| O usuário quer | Use |
|---|---|
| Um clipe pronto: um momento enquadrado em alguém, tela dividida, câmera com jogo, janela que segue a pessoa, ou vários momentos emendados | **Clipe montado**: [composed-clip.md](references/composed-clip.md) |
| Muitos cortes de uma vez, cada um com um intervalo e a imagem inteira, todos com a mesma aparência | **Corte simples**: [simple-cuts.md](references/simple-cuts.md) |

O corte simples mostra a imagem inteira sobre um fundo desfocado, ou cobre a tela e perde as laterais. Ele não divide a tela, não segue uma pessoa e não emenda momentos.

## O programa exige

- **Autorização.** Todo vídeo ou link precisa da autorização do usuário. Pedir o fluxo inteiro autoriza projeto, transcrição, importação, clipes e render daquela fonte; não autoriza publicar, enviar, apagar ou compartilhar.
- **O tempo vem das palavras.** Quem escolhe trechos devolve índices de palavras, nunca segundos. O gancho é literal, e a evidência são palavras de dentro do trecho.
- **Limites do pedido.** Duração, número de palavras e quanto do trecho é fala vêm do pacote exportado (sem escolha, de 15 a 75 s) e se mudam na exportação. O teto fixo é 180 s, e o mínimo, uma palavra.
- **Simular antes.** Os três programas desta Skill só mostram o plano; `--apply` grava. Não corrija à mão um arquivo recusado e não escreva no SQLite, na transcrição ou no original.
- **Um trabalho só.** Depois de uma queda, siga o job que existe. Transcrição e render esperam a fila da máquina; não baixe a qualidade nem troque o modelo para ir mais rápido.
- **Área segura e leitura** do texto na tela, no clipe montado: [composed-clip.md](references/composed-clip.md#4-document).

## O sistema sabe fazer

| Para | Abra |
|---|---|
| Baixar por link: um, vários, só um trecho, só o áudio; saber se o YouTube parou; usar um arquivo do computador; liberar espaço | [baixar-por-link.md](references/baixar-por-link.md) |
| Escolher os trechos de um pacote de análise | [selection.md](references/selection.md), com a [régua](references/editorial-rubric.md), as [duas passadas](references/two-pass-workflow.md) e os [exemplos](references/examples.md) |
| Importar os candidatos escolhidos | [import.md](references/import.md) |
| Criar um lote de cortes simples; campos da API; estilos de legenda | [simple-cuts.md](references/simple-cuts.md), [cuts-api.md](references/cuts-api.md), [caption-styles.md](references/caption-styles.md) |
| Compor um clipe com enquadramento, legenda, títulos e música | [composed-clip.md](references/composed-clip.md) |
| Entregar só um pedaço do vídeo, sem legenda, título nem barra | [baixar-por-link.md](references/baixar-por-link.md#só-o-trecho-sem-enfeite) |
| Mudar um corte pronto: bordas, enquadramento, volume, legenda, texto, voltar uma versão | [editor-do-corte.md](references/editor-do-corte.md) |
| Dar nota aos trechos, comparar versões da escolha, importar números de desempenho, preparar pacotes de vários projetos | [avaliacao-e-resultados.md](references/avaliacao-e-resultados.md) |

O corte simples tem 1080 × 1920 a 60 quadros por segundo. O clipe montado também sai deitado, com `format: "horizontal"`. Cor, tratamento de voz, B-roll e transições são da [`clipforge-editorial-editing`](../clipforge-editorial-editing/SKILL.md), que abre o clipe montado como uma sequência comum.

Hoje o programa **não** faz: baixar conteúdo que pede conta ou cookie, traduzir sozinho, prever alcance, agendar ou publicar. A legenda pode sair em outro idioma quando você escreve a tradução: no clipe montado, em [`captions.replace`](../clipforge-editorial-editing/references/legenda-e-titulo.md#legenda-em-outro-idioma); no corte simples, no [texto de cada legenda](references/editor-do-corte.md#o-documento).

## Você escolhe

Com o usuário ou pela ficha do canal:

- o que é um bom trecho para este pedido: o susto, a explicação, a piada, o silêncio, a frase que divide opiniões;
- quantos clipes, a duração, a ordem e se um momento vira um clipe ou vários;
- onde começa e onde termina, e o que fica de fora;
- imagem inteira, tela cheia, dividida, câmera com jogo ou várias num clipe só;
- legenda ou nenhuma, com fonte, cor, tamanho, altura e quantas palavras por vez; palavra acesa, com caixa, ou nada;
- número, título, barra, música e movimento, cada um ligado ou não.

O corte criado sem escolha sai com o visual antigo do programa: legenda `karaoke`, número, título animado, barra e fundo desfocado. Isso não é recomendação. Diga antes do `--apply`.

Exemplos, só para mostrar a variedade: uma reação de 6 segundos sem legenda; dois lados de uma discussão, um em cada metade da tela; uma receita de dois minutos cortada em três passos; um clipe calmo, com a imagem inteira e uma frase no fim.

## Conferir e contar

Um clipe só está pronto depois de `completed`, que inclui a conferência do render. Veja o MP4 no tamanho do celular e ouça. Conte o funil inteiro: transcrição, pacote, candidatos aceitos e recusados, clipes criados, prontos e com falha, as pastas, e o que você não conseguiu conferir.
