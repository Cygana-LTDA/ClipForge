# Changelog

## 1.0.0 (2026-12-17)

- Primeira versão (`docs/modulo-cenario-3d.md` §10 F5, «Integração e Skill»).
  - Fluxo: roteiro aprovado → documento → validação e N0 → ficha de gravação →
    rascunho por sala → ajuste por sala → peça montada no anúncio (N6) e aprovação
    com a frase literal do usuário → entrega (N7) → `edit.json`.
  - `references/`: documento pelos comandos `scene3d.author` e limites de memória e
    licença (`documento.md`), escada de prévias N0–N7 com os dois portões e a
    aprovação (`escada.md`), a sala no anúncio pela fonte `scene3d`, a entrega e a
    narração pelo clone da voz do usuário quando não há gravação e a troca posterior
    do cenário ou da voz sem refazer a peça (`integracao.md`);
    `benchmarks.md` é o da F0.
  - Comandos novos no módulo: `python -m scene3d.author` (`new`, `event`, `set`,
    `diff`, `revisions`, `attach`), com validação antes de gravar, revisões
    numeradas em `revisoes/` e diferença por id de sala; salas iniciais em
    `scene3d/author/starters.py`.
  - Fonte `sources.<id>.kind: "scene3d"` no `edit.json` do anúncio (Skill
    `clipforge-vertical-ad` 1.7.0): o build renderiza a sala e reaproveita o cache
    por take do Cenário 3D.
  - Provado de ponta a ponta no desktop com o piloto da Pixel e a voz clonada, até
    o N6 montado no anúncio pela fonte `scene3d`, sem edição manual do documento.
