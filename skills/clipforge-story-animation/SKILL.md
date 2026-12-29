---
name: clipforge-story-animation
description: Conduz animações com história e personagens, para qualquer canal, em vídeo vertical ou horizontal, do contexto ao MP4, com roteiro, reuso ou criação de assets, quadros parados, vídeo mudo, voz e som, e aprovação do usuário em cada etapa. Use para "faça um vídeo com história" ou uma série; não para animação narrada sobre dados, carrossel ou anúncio com vídeo gravado.
metadata:
  version: "0.10.0"
  requests: "faz um vídeo com historinha; cria um personagem para o canal; quero uma série com o mesmo elenco; põe esse personagem numa padaria; anima essa cena em pixel art"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-animation-composer: aqui personagens atuam num estúdio de pixel art, com outro programa e outros portões."
---

# Animação com história

Do canal e do tema a um vídeo encenado por personagens, em pé ou deitado. O trabalho anda **em pedaços, do mais barato para o mais
caro**, e cada pedaço espera a aprovação do usuário antes do próximo. O contexto manda em tudo: o canal decide o jeito de contar, o
ritmo, o som e o visual; o roteiro
decide o elenco e os lugares, e só então se desenha.

O desenho é feito pelo estúdio [`pixelstudio/`](../../pixelstudio/README.md): pixel art com 12 desenhos por segundo num MP4 de 30 fps, na
vertical (1080 × 1920) ou na horizontal (1920 × 1080). Hoje é o único visual pronto: conte isso ao usuário já nas opções. Outro visual é decisão dele e trabalho novo ([elenco e
reuso](references/elenco-e-reuso.md#estilo-novo)).

## Você escolhe

O jeito de contar vem da ficha do canal ou do [passo comum](../../canais/README.md): gênero, ritmo, abertura, final, passagem entre planos,
câmera, luz, elenco, lugar, legenda, falas ou silêncio, trilha. Exemplos, só para abrir ideias: um plano único em que as pessoas entram e
saem; uma piada em três planos; uma história sem nenhuma fala; uma série em que só o lugar volta. O acervo é um ponto de partida, não o
limite: gente, lugar, objeto, gesto e efeito novos são desenhados quando o roteiro pede. Procure antes no `acervo.py` (passo 3) e, para
trilha, som e marca, na [biblioteca](../clipforge-asset-library/SKILL.md).

## O programa exige

- **Quatro portões:** roteiro, visual, vídeo mudo e vídeo final. Só a mensagem do usuário aprova; silêncio, pedido antigo ou «ok» de outro
  agente não valem. Guarde a frase literal na tabela «Aprovações» do `contexto.md` da história.
- **Juntar portões** só se o usuário pedir. Vale oferecer quando tudo o que aparece já foi aprovado antes.
- **Opção não é regra.** Passagem entre planos, primeira imagem, final, ritmo, legenda e som são escolhas desta história, feitas no roteiro. Repetir a do vídeo anterior também é
  escolha: diga por quê.
- **O formato é um só por história** e se decide no contexto, antes do primeiro desenho; para ter os dois, abra duas pastas. Formato e lente são opções, nunca parte do estilo do canal ([tela deitada](references/horizontal.md)).
- **Referência antes de estilo.** Personagem principal ou estilo novo começa por uma referência do usuário, nunca por tentativa. A referência dá o
  estilo; a arte dela não é copiada. Sem referência, sem protagonista fixo ou com um elenco: [quem conduz a história](references/elenco-e-reuso.md#quem-conduz-a-história).
- **Nada de pessoa real no Git:** nome, foto e descrição de traços ficam fora de código, roteiro e documento. Pessoa retratada precisa concordar antes de publicar.
- **Ficção é ficção.** Sem dado de cliente, preço, prazo ou promessa que o canal não faça.
- **Entrega sempre com nome novo**, na pasta da história em `artifacts/historias/<nome>/`, fora do Git. As fontes só vão para o repositório depois do vídeo aprovado (passo 8). Nada é baixado. Aprovar não autoriza publicar.

## Fluxo

`$py` é `.venv\Scripts\python.exe`. Cada comando tem `--help` ou mostra o uso sem argumentos.

### 1. Contexto

Leia a ficha do canal e, sem estilo aprovado para uma história, construa um pelo [passo comum](../../canais/README.md) ([contexto](references/contexto.md)): gênero e estrutura,
ritmo, som e fecho, não só o visual. As opções daqui dizem **como o canal conta**; que história contar é do passo 2 ([o que cada escolha decide](references/contexto.md#estilo-ou-história)).
O teste pequeno é um quadro parado com uma fala, feito com gente e lugar que já existem no acervo. O lugar pedido não existe? Use o mais parecido e diga que é provisório: o teste mostra o jeito de contar, não o lugar. Se o estilo pede alguém que ainda não existe, aqui fica só a escolha em palavras, e o teste
passa a ser a primeira parte do portão 2; a ficha do canal é escrita depois desse sim. Abra a pasta da história e preencha o `contexto.md`: público, tipo de vídeo, onde vai passar, duração, objetivo e o que já foi contado.
Pergunte já aqui se há fala e quem faz cada voz, porque isso decide quem pode falar. Sem nenhuma fala, os passos mudam: [história sem fala](references/voz-e-som.md#história-sem-fala). O estilo e o plano da série se aprovam antes dos portões ([o que vai em cada mensagem](references/contexto.md#o-que-aprovar-e-em-que-mensagem)).

```powershell
& $py pixelstudio/comandos/novo.py artifacts/historias/<nome> --nome <nome> --canal <canal>    # vertical; na horizontal, some --formato horizontal
```

### 2. Roteiro

Escreva `roteiro.md` e `<nome>.falas.json` a partir do contexto e na estrutura escolhida ([história](references/historia.md)), com a lista
de **ações e objetos por personagem**, que decide o trabalho dos passos seguintes. Encenada, narrada ou as duas: a escolha muda as falas e os planos.

> **Portão 1.** Mostre a história em poucas linhas, como abre, como termina e as falas em ordem. Não pergunte de novo o estilo já escolhido; se a opção escolhida já era esta história, mostre só o que falta. «Você aprova este roteiro para eu passar ao visual, ou quer mudar algo?»

### 3. Reusar ou criar

Para cada personagem, lugar, objeto e ação do roteiro, decida **usar, adaptar ou fazer novo** e escreva o motivo em `reuso.md` ([critérios](references/elenco-e-reuso.md)).

```powershell
& $py pixelstudio/comandos/acervo.py listar --busca <palavra>
& $py pixelstudio/comandos/acervo.py folha artifacts/historias/<nome>/acervo.png --canal <canal>
& $py pixelstudio/comandos/acervo.py vistas <id> artifacts/historias/<nome>/protagonista.png    # só ele, em quatro vistas e close
```

> **Portão 2, primeira parte, só com protagonista novo.** Mande a folha dele sozinho, antes de desenhar os planos. «Você aprova este personagem, ou quer mudar algo?» Quem já foi aprovado para este canal não passa por aqui. O gato não tem as quatro vistas ([como mostrá-lo](references/elenco-e-reuso.md#quem-conduz-a-história)).

### 4. Quadros parados

O rascunho do vídeo sai das tabelas do roteiro; complete câmera e posições. Uma imagem por plano, já com elenco, lugar, câmera e legenda. O que é novo entra só no acabamento que a imagem pede; os movimentos ficam para o passo 5
([ambientes](references/ambientes.md), [direção](references/direcao.md)).

```powershell
& $py pixelstudio/comandos/esqueleto.py artifacts/historias/<nome>    # grava video-do-roteiro.py; não mexe no video.py
& $py artifacts/historias/<nome>/video.py quadros
```

> **Portão 2.** Mande a folha e a lista do que é novo. «Você aprova este visual para eu animar, ou quer mudar alguma cena, personagem ou lugar?»

### 5. Assets que faltam

Faça os movimentos, lugares e objetos aprovados. O que mais de um vídeo vai usar entra **antes** dos vídeos, num arquivo por assunto em
`pixelstudio/acervo/`, com a ficha ao lado; o texto e a montagem de uma história só ficam na pasta dela.

### 6. Vídeo mudo

Anime, critique como o espectador deste canal e refaça até não achar defeito ([direção](references/direcao.md)). Depois passe a [conferência](references/conferencia.md) inteira.
Com mais de um vídeo, um agente dirige cada um ([agentes](references/agentes.md)).

```powershell
& $py artifacts/historias/<nome>/video.py planos    # tempo de cada plano, sem desenhar; recusa nome errado de efeito, parâmetro ou estado e diz o certo
& $py artifacts/historias/<nome>/video.py folha     # quadros do vídeo todo, para olhar
& $py artifacts/historias/<nome>/video.py confere   # avisos
& $py artifacts/historias/<nome>/video.py previa numeros=1    # MP4 pequeno, para ver no celular em movimento
& $py artifacts/historias/<nome>/video.py final     # pede a vez da máquina: MP4 no tamanho do formato e o arquivo de tempos; nunca sobrescreve
```

> **Portão 3.** Mande o MP4, diga o que ainda está fraco e que falta a voz. «Você aprova o vídeo mudo para eu pôr as vozes, ou quer ajustes?» Sem fala, troque «as vozes» por «o som».

### 7. Voz e som

Com as vozes combinadas no passo 1, consiga um áudio por fala, meça, renderize de novo e só então misture trilha e efeitos ([voz e som](references/voz-e-som.md)). A duração da voz manda: planos,
boca e legenda se ajustam a ela.

```powershell
& $py pixelstudio/comandos/voz.py medir artifacts/historias/<nome> <pasta dos áudios>
& $py artifacts/historias/<nome>/video.py final
& $py -m audio mixar <video.mp4> <tempos.json> <pasta dos áudios> <saida.mp4> --trilha <faixa.wav>
```

> **Portão 4.** Mande o vídeo com som. «Você aprova o vídeo final, ou quer ajustes?»

### 8. O que aprendemos

**Tudo o que o usuário aprovou (gente, lugar, objeto, movimento, efeito) entra no acervo antes de a história ser dada por terminada.** As fontes do
vídeo aprovado vão para `pixelstudio/historias/<canal>-<nome-curto>/`, com `LEIA.md`: o que entra, o que nunca entra e a conferência estão em [história aprovada](../../pixelstudio/README.md#história-aprovada). Feche o `relatorio.md`. Dificuldades vão para `docs/pendencias.md`, soluções técnicas para o plano da área, e a ficha do canal
ganha a história contada, o elenco novo e o que o usuário gostou ou recusou.

## O sistema sabe fazer

| Para | Leia |
|---|---|
| Canal novo, ou falta saber para quem é o vídeo | [`contexto.md`](references/contexto.md) |
| Escrever ou revisar o roteiro | [`historia.md`](references/historia.md) |
| Decidir reuso, criar personagem ou estilo | [`elenco-e-reuso.md`](references/elenco-e-reuso.md) |
| Fazer um lugar | [`ambientes.md`](references/ambientes.md) |
| Montar planos, câmera, legenda e ritmo | [`direcao.md`](references/direcao.md) |
| Vídeo deitado, ou cena deitada para outro projeto | [`horizontal.md`](references/horizontal.md) |
| Vários vídeos, ou subagentes | [`agentes.md`](references/agentes.md) |
| Antes de mostrar qualquer coisa | [`conferencia.md`](references/conferencia.md) |
| Voz, trilha e efeitos | [`voz-e-som.md`](references/voz-e-som.md) |
| Comandos e API do desenho, folha de quadros de um vídeo (`comandos/folha.py`) e imagem por item (`comandos/imagens.py`) | [`pixelstudio/README.md`](../../pixelstudio/README.md) |

## Outras Skills

- Narração sobre dados, mapas ou diagramas, sem personagens: [`clipforge-animation-composer`](../clipforge-animation-composer/SKILL.md).
- Escolher a pauta: [`clipforge-content-radar`](../clipforge-content-radar/SKILL.md).
- Gerar vozes: [`clipforge-narration-producer`](../clipforge-narration-producer/SKILL.md). Trilha e efeito: [`clipforge-sound-and-music`](../clipforge-sound-and-music/SKILL.md).
