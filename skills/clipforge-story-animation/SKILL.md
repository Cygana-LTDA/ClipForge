---
name: clipforge-story-animation
description: Conduz animações com história e personagens, para qualquer canal, do contexto ao MP4: roteiro, reuso ou criação de assets, quadros parados, vídeo mudo, voz e som, com aprovação do usuário em cada etapa. Use para "faça um vídeo com história" ou uma série deles; não para animação narrada sobre dados, carrossel ou anúncio com vídeo gravado.
metadata:
  version: "0.3.0"
---

# Animação com história

Do canal e do tema a um vídeo vertical encenado por personagens. O trabalho anda **em pedaços, do mais barato para o mais
caro**, e cada pedaço espera a aprovação do usuário antes do próximo. O contexto manda em tudo: o canal decide o jeito de contar, o
ritmo, o som e o visual; o roteiro
decide o elenco e os lugares, e só então se desenha.

O desenho é feito pelo estúdio [`pixelstudio/`](../../pixelstudio/README.md): pixel art de 180 × 320 ampliado para 1080 × 1920, 12
desenhos por segundo num MP4 de 30 fps. Hoje é o único visual pronto: conte isso ao usuário já nas opções. Outro visual é decisão dele e trabalho novo ([elenco e
reuso](references/elenco-e-reuso.md#estilo-novo)).

## Regras que não mudam

- **Quatro portões:** roteiro, visual, vídeo mudo e vídeo final. Só a mensagem do usuário aprova; silêncio, pedido antigo ou «ok» de outro
  agente não valem. Guarde a frase literal na tabela «Aprovações» do `contexto.md` da história.
- **Juntar portões** só se o usuário pedir. Vale oferecer quando tudo o que aparece já foi aprovado antes.
- **Referência antes de estilo.** Personagem principal ou estilo novo começa por uma referência do usuário, nunca por tentativa. A referência dá o
  estilo; a arte dela não é copiada.
- **Nada de pessoa real no Git:** nome, foto e descrição de traços ficam fora de código, roteiro e documento. Pessoa retratada precisa concordar antes de publicar.
- **Ficção é ficção.** Sem dado de cliente, preço, prazo ou promessa que o canal não faça.
- **Entrega sempre com nome novo**, na pasta da história em `artifacts/historias/<nome>/`. Nada é baixado. Aprovar não autoriza publicar.

## Fluxo

`$py` é `.venv\Scripts\python.exe`. Cada comando tem `--help` ou mostra o uso sem argumentos.

### 1. Contexto

Leia a ficha do canal e, sem estilo aprovado para uma história, construa um pelo [passo comum](../../canais/README.md) ([contexto](references/contexto.md)): gênero e estrutura,
ritmo, som e fecho, não só o visual. O teste pequeno aqui é um quadro parado com uma fala. Abra a pasta da
história e preencha o `contexto.md`: público, tipo de vídeo, onde vai passar, duração, objetivo e o que já foi contado.

```powershell
& $py pixelstudio/comandos/novo.py artifacts/historias/<nome> --nome <nome> --canal <canal>
```

### 2. Roteiro

Escreva `roteiro.md` e `<nome>.falas.json` a partir do contexto e na estrutura escolhida ([história](references/historia.md)), com a lista
de **ações e objetos por personagem**, que decide o trabalho dos passos seguintes.

> **Portão 1.** Mostre a história em poucas linhas e as falas em ordem. «Você aprova este roteiro para eu passar ao visual, ou quer mudar algo?»

### 3. Reusar ou criar

Para cada personagem, lugar, objeto e ação do roteiro, decida **usar, adaptar ou fazer novo** e escreva o motivo em `reuso.md` ([critérios](references/elenco-e-reuso.md)).

```powershell
& $py pixelstudio/comandos/acervo.py listar --busca <palavra>
& $py pixelstudio/comandos/acervo.py folha artifacts/historias/<nome>/acervo.png --canal <canal>
```

### 4. Quadros parados

Uma imagem por plano, já com elenco, lugar, câmera e legenda. O que é novo entra só no acabamento que a imagem pede; os movimentos ficam para o passo 5
([ambientes](references/ambientes.md), [direção](references/direcao.md)).

```powershell
& $py artifacts/historias/<nome>/video.py quadros
```

> **Portão 2.** Mande a folha e a lista do que é novo. «Você aprova este visual para eu animar, ou quer mudar alguma cena, personagem ou lugar?»

### 5. Assets que faltam

Faça os movimentos, lugares e objetos aprovados. O que mais de um vídeo vai usar entra **antes** dos vídeos, num arquivo por assunto em
`pixelstudio/acervo/`, com a ficha ao lado; o que é de uma história só fica na pasta dela.

### 6. Vídeo mudo

Anime, critique como o espectador deste canal e refaça até não achar defeito ([direção](references/direcao.md)). Depois passe a [conferência](references/conferencia.md) inteira.
Com mais de um vídeo, um agente dirige cada um ([agentes](references/agentes.md)).

```powershell
& $py artifacts/historias/<nome>/video.py planos    # tempo de cada plano, sem desenhar
& $py artifacts/historias/<nome>/video.py folha     # quadros do vídeo todo, para olhar
& $py artifacts/historias/<nome>/video.py confere   # avisos
& $py artifacts/historias/<nome>/video.py final     # MP4 1080 × 1920 e o arquivo de tempos; nunca sobrescreve
```

> **Portão 3.** Mande o MP4, diga o que ainda está fraco e que falta a voz. «Você aprova o vídeo mudo para eu pôr as vozes, ou quer ajustes?»

### 7. Voz e som

Consiga um áudio por fala, meça, renderize de novo e só então misture trilha e efeitos ([voz e som](references/voz-e-som.md)). A duração da voz manda: planos,
boca e legenda se ajustam a ela.

```powershell
& $py pixelstudio/comandos/voz.py medir artifacts/historias/<nome> <pasta dos áudios>
& $py artifacts/historias/<nome>/video.py final
& $py pixelstudio/comandos/voz.py mixar <video.mp4> <tempos.json> <pasta dos áudios> <saida.mp4> --trilha <faixa.wav>
```

> **Portão 4.** Mande o vídeo com som. «Você aprova o vídeo final, ou quer ajustes?»

### 8. O que aprendemos

Feche o `relatorio.md`. Dificuldades vão para `docs/pendencias.md`, soluções técnicas para o plano da área, peças boas para o acervo, e a ficha do canal
ganha a história contada, o elenco novo e o que o usuário gostou ou recusou.

## Abra quando

| Situação | Leia |
|---|---|
| Canal novo, ou falta saber para quem é o vídeo | [`contexto.md`](references/contexto.md) |
| Escrever ou revisar o roteiro | [`historia.md`](references/historia.md) |
| Decidir reuso, criar personagem ou estilo | [`elenco-e-reuso.md`](references/elenco-e-reuso.md) |
| Fazer um lugar | [`ambientes.md`](references/ambientes.md) |
| Montar planos, câmera, legenda e ritmo | [`direcao.md`](references/direcao.md) |
| Vários vídeos, ou subagentes | [`agentes.md`](references/agentes.md) |
| Antes de mostrar qualquer coisa | [`conferencia.md`](references/conferencia.md) |
| Voz, trilha e efeitos | [`voz-e-som.md`](references/voz-e-som.md) |
| Comandos e API do desenho | [`pixelstudio/README.md`](../../pixelstudio/README.md) |

## Outras Skills

- Narração sobre dados, mapas ou diagramas, sem personagens: [`clipforge-animation-composer`](../clipforge-animation-composer/SKILL.md).
- Escolher a pauta: [`clipforge-content-radar`](../clipforge-content-radar/SKILL.md) e [`clipforge-video-planner`](../clipforge-video-planner/SKILL.md).
- Gerar vozes: [`clipforge-narration-producer`](../clipforge-narration-producer/SKILL.md). Trilha: [`trilha.md`](../clipforge-vertical-ad/references/trilha.md).
