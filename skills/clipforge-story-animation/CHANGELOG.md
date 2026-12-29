# Changelog

## 0.10.0 (2026-12-29)

- [História sem fala](references/voz-e-som.md#história-sem-fala) reúne o que muda em cada passo: a lista de falas vazia, `dur=` nos planos, a pergunta do portão 3, a medida que se pula e o `-` no `mixar`.

## 0.9.0 (2026-12-29)

- O que o programa exige, o que o sistema sabe fazer e o que se escolhe ficam em seções separadas, e a Skill manda procurar antes na biblioteca. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **O som tem módulo próprio (28/12/2026).** Sons, músicas, mistura e toque de robô passaram de `pixelstudio/` para `audio/`, com um comando só: `python -m audio`. Os sons e as músicas são os mesmos.
- **Conferência por plano (28/12/2026).** `conferencia.md` e `direcao.md` trazem a folha de movimento (`movimento`), o `confere` só dos planos mexidos e `de_proposito=` para o aviso que é intencional.
- **Sem voz (28/12/2026).** `direcao.md` ensina a legenda muda, com o nome em cada fala. É opção.
- **Luz e sombra (28/12/2026).** `direcao.md` aponta a sombra projetada e a direção da luz no close, como opção; `elenco-e-reuso.md`, as técnicas do acervo, `--novos` e `traz`.

## 0.8.0 — 25/12/2026

- **Movimentos com nome (25/12/2026).** `direcao.md` guarda os cinco movimentos da prova P1, aprovada pelo usuário, como exemplos. No acervo entraram o buquê de girassóis e a bacia de metal.
- **Movimento (25/12/2026).** `direcao.md` aponta as curvas de movimento, o `Caminho`, o `Tremor` e a curva no texto que cai, do estúdio. Tudo como opção.
- **Cortar falas e toque de robô (24/12/2026).** `voz.py cortar` separa o bloco de um personagem em um áudio por fala e `voz.py robo` põe o toque de robô, com a dose como opção. Seção 1 de `voz-e-som.md`.
- **Fontes no repositório (24/12/2026).** O código, as falas, o roteiro e os tempos de um vídeo aprovado vão para `pixelstudio/historias/`; em produção, a história continua em `artifacts/`. Decisão do usuário.
- **Lugar da voz (24/12/2026).** A seção 3 de `voz-e-som.md` ensina a pôr uma fala ou um personagem ao ouvido, numa sala, na rua ou numa estação, perto ou longe. É opção.

## 0.7.0 — 24/12/2026

- **Vídeo deitado.** A história pode ser vertical ou horizontal (1920 × 1080, até 20 minutos): `references/horizontal.md` diz como escolher, as duas lentes, o que muda nos textos, o que é recusado, o vídeo longo e como a cena entra na produção narrativa. O formato e a lente são opção.

## 0.6.0 — 24/12/2026

- **Vozes de verdade.** A seção 1 de `voz-e-som.md` traz o que as duas primeiras histórias com voz ensinaram: licença, sotaque, marcas de direção, bloco por personagem e corte.
- **Efeitos e música por código.** A seção 3 de `voz-e-som.md` ensina a usar os sons e os temas do acervo, a lista presa a planos e falas, e o que as duas primeiras histórias mostraram. Tudo como opção.

## 0.5.3 — 23/12/2026

- Tudo o que o usuário aprova entra no acervo antes de a história terminar, e não só o que parece reutilizável.

## 0.5.2 — 23/12/2026

- A mão no close pede meio segundo de `sobe`: agora é o braço inteiro que gira.

## 0.5.1 — 23/12/2026

- O `final` pede a vez da máquina sozinho (23/12/2026).

## 0.5.0 — 23/12/2026

- `Sala(limpa=True)` para lugar novo; lugar aprovado continua igual.
- `abracar_em_volta`, o abraço que se lê de lado, e `rosto=1` na vista de cima.
- Argumento errado no `Ator` agora é erro com sugestão, em vez de ser ignorado.

## 0.4.1 — 23/12/2026

- Diz o que fazer sem protagonista fixo (antologia), com elenco de dois ou três e com personagem livre do acervo num canal ainda sem referência.
- Ordem das aprovações: estilo e plano da série antes dos quatro portões, e o que cabe em cada mensagem.
- Teste pequeno quando o lugar pedido não existe; como mostrar o gato, que não tem as quatro vistas; quem faz cada voz é pergunta do passo 1.

## 0.4.0 — 23/12/2026

- Passagem entre planos, abertura, capa e final viram tabelas de opções, com o que cada uma diz. Antes o texto levava sempre ao corte seco, ao quadro 0 como capa e à volta do primeiro quadro.
- `historia.md`: história narrada ao lado da encenada, e série (o que volta, retomada, o que fica aberto).
- O passo 1 decide como o canal conta; o portão 1, o que se conta. Protagonista novo é aprovado sozinho na primeira parte do portão 2, com `acervo.py vistas`.
- Desenhos novos do estúdio (mão no close, vista de cima, deitado, abraço em objeto), `esqueleto.py` (rascunho do vídeo a partir do roteiro), prévia para celular e legenda automática que vê tela, cartaz e mão.
- Elenco de apoio que vira fixo, criança em cena e voz de criança.

## 0.3.0 — 23/12/2026

- Gênero, estrutura, ritmo, número de falas e de lugares, som e fecho viram opções. A pixel art aparece como o único visual pronto hoje, não como regra. A
  estrutura e as medidas dos vídeos da Lotus estão em `canais/lotus.md`.
- `agentes.md`: `confere` e `final` em segundo plano, com o motivo.

## 0.2.0 — 23/12/2026

- A ficha do canal saiu da Skill: o passo de construir o estilo e o modelo estão em `canais/`, e a ficha da Lotus é `canais/lotus.md`, lida só quando o pedido
  for dela.

## 0.1.2 — 22/12/2026

- O acervo do estúdio é uma pasta, `pixelstudio/acervo/`, com um arquivo por assunto e a ficha ao lado do desenho; `acervo.json` deixou de existir.

## 0.1.1 — 22/12/2026

- Caminhos novos do estúdio: os comandos ficam em `pixelstudio/comandos/`. Nenhuma regra de criação mudou.

## 0.1.0 — 22/12/2026

- Primeira versão, escrita a partir dos cinco vídeos em pixel art aprovados pelo usuário em 22/12/2026. Serve a qualquer canal; a Lotus é a
  primeira ficha.
- Novo em relação ao que foi feito neles: roteiro aprovado antes do desenho, passo próprio de reuso, quadros parados antes de animar e peças
  comuns feitas antes dos vídeos.
- A etapa de voz e som ainda não passou por um vídeo de verdade.
