"""Cenário 3D do ClipForge (docs/index.html#cenario-3d).

Salas 3D montadas por código no Blender, com a pessoa filmada de verdade por cima
(modo camada) ou dentro da cena (modo cartão). Este pacote, fora de `builder/`,
é Python puro: roda nos notebooks e no desktop sem o Blender.

- `scene3d.validate`: contratos `clipforge.scene3d-document` v1 e
  `clipforge.scene3d-render-input` v1, resolução dos takes e chave de cache.
- `scene3d.library`: catálogo de assets (`library.json`) e o comando explícito de
  conferência e download.
- `scene3d.lint`: projeção da câmera e lint geométrico N0.
- `scene3d.preview`: escolha determinística dos quadros da prancha.
"""
