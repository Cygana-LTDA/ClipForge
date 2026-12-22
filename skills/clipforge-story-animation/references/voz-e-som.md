# Voz e som

**Situação:** os comandos foram testados com áudio sintético. Nenhuma história passou por esta etapa com voz de verdade; complete esta página na primeira.

## 1. Conseguir as falas

Um arquivo por fala, com o id no nome: `<nome>-f01.wav`. Antes de tudo, pergunte ao usuário **quem faz cada voz**.

- **Gravadas:** mande a lista das falas com a intenção de cada uma. Peça duas versões das que são piada. Quem grava precisa concordar com o uso.
- **Geradas:** pela Skill [`clipforge-narration-producer`](../../clipforge-narration-producer/SKILL.md), com o motor e o perfil do idioma. Ela é feita para um narrador; numa conversa, gere
  um perfil por personagem e separe por fala. Voz clonada só da pessoa que autorizou, e nunca para um personagem que pareça outra pessoa real.

A referência de voz do usuário nunca é copiada nem versionada.

## 2. Medir e ajustar

`voz.py medir` lê a duração útil de cada áudio e grava uma versão nova das falas (`<nome>.falas-v2.json`, `-v3`…). O vídeo passa a ler a mais nova: dali em
diante, corrija o texto nela, não no `.falas.json` original. Para a palavra acender na hora certa, dê o tempo das palavras vindo da transcrição
Whisper do próprio áudio (`<id>.palavras.json`); o texto do roteiro não serve de relógio. O Whisper entra na [fila da
máquina](../../clipforge-vertical-ad/references/fila-da-maquina.md).

O comando diz quanto o vídeo cresceu. Se passar da duração do contexto, corte os planos do «se ficar longo», nesta ordem: plano sem fala, reação repetida, detalhe. Não acelere a voz.

Depois da medida, olhe de novo as pausas: a da piada costuma precisar de mais tempo com voz do que mudo.

## 3. Trilha e efeitos

- Trilha: [`trilha.md`](../../clipforge-vertical-ad/references/trilha.md) (faixa licenciada ou gerada por código, sempre ouvida e aprovada pelo usuário).
- O gênero da história escolhe a trilha, e ela **some** na pausa da piada.
- Efeitos marcam ação visível: porta, passo, objeto caindo. Poucos, no quadro exato do movimento.
- `voz.py mixar` põe cada fala no tempo, abaixa a trilha embaixo da voz e não mexe na imagem. `--volume-trilha` muda o nível dela, e `--efeitos lista.json` põe
  cada som no segundo do vídeo ou do plano; `{"trilha_some": [20.1, 21.4]}` na mesma lista cala a música na pausa da piada.
- Ele não iguala o volume entre vozes gravadas em aparelhos diferentes: acerte isso antes, sem achatar sussurro.

## 4. Conferir

Ouça do começo ao fim quando puder. Quem não pode ouvir mede (volume, fala cortada, tempo de cada id), **diz que não ouviu** e pede a audição do usuário.
