# Changelog

## 1.3.0 (2026-12-10)

Melhorias pedidas nas `NOTAS.md` dos dois primeiros carrosséis em motion, o IRISAC «Onde o pedido se perde» e o Shiva Labs «Dicionário do técnico». Feitas e testadas no LOTUS-BOOK03 nas branches `feat/motion-motor` e `feat/motion-scripts`, juntadas em `feat/melhorias-carrossel`. Documentos sem os campos novos validam e renderizam igual, pixel a pixel, ao pintor de `b0ac54a`.

- **Motor.**
  - Cores com alfa (`#RRGGBBAA`) no `fill` das camadas e no `color` da pílula. O `background` continua `#RRGGBB`.
  - Contorno interno (`strokeColor` e `strokeWidth`, de 0 a 40 px) em `shape` e `pill`, seguindo o `radius`.
  - `letterSpacing` (de −20 a 100 px) em `text` e `pill`, descontado na medida da pílula e nos alinhamentos.
  - Conferência de glifos antes do export e do PNG de quadro (HTTP 400, sem job): um caractere que a fonte do kit não tem bloqueia o render. Também bloqueia o `º` e o `ª` da Urbanist, que a fonte desenha como `o` e `a` comuns («5º LUGAR» saiu «5o LUGAR» no carrossel do IRISAC).
  - O editor preserva o alfa ao trocar a cor; contorno e espaçamento só entram pela API.
- **Scripts** (`scripts/`, referência em `references/scripts.md`).
  - `motion_base.py`: as funções que cada carrossel copiava (API, camadas, presets de movimento, tabela de tempos pela fórmula, `bpm_para_cortes`, conferência de área segura e de som), os temas de marca e os componentes `overline()` e `translation_card()`. A contagem de caracteres é sem aspas, sem sobretítulo e sem rótulo.
  - `pasta_entrega(braco, titulo)`: o carrossel vai para `Clips\Prontos\<Braço>\<Braço> - <Título> (carrossel motion)\`, nunca para `Clips\Testes\`. No topo da pasta, só o MP4 9:16 e a `capa.jpg`.
  - `verificar.py <pasta>` genérico, `fundo_marca.py` (largura, altura e cor) e `exemplo_carrossel.py` como ponto de partida.
- **Trilha.** `musicgen.py --cuts` e `--hit-at` (Skill vertical-ad 1.6.0).
