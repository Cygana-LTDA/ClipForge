# Cenário 3D (`scene3d/`)

Salas 3D montadas por código no Blender, com a pessoa filmada de verdade por cima
(modo camada) ou dentro da cena (modo cartão). O escopo, as regras e os contratos
estão em `docs/index.html` (seção «Cenário 3D»); as pendências, em `docs/pendencias.md`.

Tudo fora de `builder/` e de `bench/` (F0) é Python puro e roda sem o Blender,
também nos notebooks. O render (`render/` chamando o `builder/`) só roda no desktop
com a RX 9060 XT.

| Pasta | O que tem |
|---|---|
| `validate/` | Contratos `clipforge.scene3d-document` v1 e `clipforge.scene3d-render-input` v1, leitura do `edit.json` do anúncio, hash do take e chave de cache. `registry.py` lista kits, rigs, presets, ações, perfis N0–N7 e as versões fixadas. |
| `library/` | `library.json` (`clipforge.scene3d-library` v1): assets CC0 e CC BY com licença, crédito, origem, autor, URL (ou a página do modelo, nos arquivos postos à mão do Sketchfab) e SHA-256 de cada arquivo, a escala e o tamanho de cada modelo, o `tile` de cada material, os encaixes e o orçamento de memória de vídeo (equivalentes 2k e triângulos). |
| `builder/` | Construtor `bpy` (roda dentro do Blender): kits `sala-servidor` e `escritorio-pequeno` com sujeira e sinais de uso, props do catálogo, presets de luz e eventos, looks, câmera parada e deslize lateral com pilastra entre as salas (F3) e os três motores (Workbench, EEVEE, Cycles HIP). |
| `render/` | Comando de render: valida, monta o input, entra na fila do `render_lock.py`, chama o Blender, grava PNG (N1, N3, N4) ou MP4 por take (N2, N5, N6, N7) com hash, cache e comparação de determinismo; o N2 leva o áudio dos takes e toda saída em MP4 passa pela regra de flash. |
| `lint/` | Projeção da câmera (focal equivalente de 35 mm na diagonal), caminho do deslize e cobertura da pilastra (`dolly.py`), regra de flash portada do motor de animação (`flash.py`), caixas dos objetos contra a sala, os outros e a pessoa (`boxes.py`, `collision.py`) e lint geométrico N0 em todos os quadros. |
| `preview/` | Escolha determinística dos quadros das pranchas, com o motivo de cada quadro. |
| `author/` | Comandos de autoria da Skill `clipforge-scene3d` (F5): `kits`, `rooms`, `new`, `ls`, `prop`, `light`, `event`, `set`, `apply`, `layer`, `diff`, `revisions` e `attach`, com edição por id (`ops.py`), validação antes de gravar, revisões em `revisoes/` e câmeras iniciais (`starters.py`). |
| `rooms/` | Salas-base com variantes (`*.room.json`, `clipforge.scene3d-room` v1), copiadas pelo `author new` e listadas pelo `author kits`; `positions.py` resolve as regras de posição. |
| `fixtures/` | Documentos e inputs válidos e inválidos (um por regra), `edit.json` e `words.json` fictícios, catálogo de teste e casos das pranchas. Veja `fixtures/README.md`. |
| `tests/` | pytest. O render real fica atrás de `CLIPFORGE_SCENE3D_E2E=1`. |

## Comandos (da raiz do repositório)

```powershell
# assets: só confere presença e SHA-256; --download baixa o que falta (download explícito).
# Os do Sketchfab («À MÃO») nunca são baixados: o comando diz a página, o formato e onde pôr o arquivo
& .venv/Scripts/python.exe -m scene3d.library fetch
& .venv/Scripts/python.exe -m scene3d.library fetch --download

# escala de um modelo por duas medidas reais, e vistoria (Blender, pela fila)
& .venv/Scripts/python.exe -m scene3d.library estimate --asset painted_wooden_cabinet --ruler altura=1.06 --ruler profundidade=0.55
& .venv/Scripts/python.exe -m scene3d.library inspect painted_wooden_cabinet --out <pasta>

# o catálogo inteiro ao lado de uma pessoa de 1,75 m
& .venv/Scripts/python.exe -m scene3d.library sheet --out <pasta>

# documento de cena e N0 (lista de checagens e quadros das pranchas)
& .venv/Scripts/python.exe -m scene3d.validate document cena/scene.json
& .venv/Scripts/python.exe -m scene3d.lint cena/scene.json --words <work>/words.json

# input do construtor para um perfil (nunca baixa nada; recusa asset ausente ou divergente)
& .venv/Scripts/python.exe -m scene3d.validate plan cena/scene.json --profile N3 --frames 0,45 `
    --out-dir <pasta> --words <work>/words.json --write cena/input-N3.json

# render (desktop): prévia em PNG ou MP4 por take, com hash
& .venv/Scripts/python.exe -m scene3d.render --document cena/scene.json --words <work>/words.json `
    --profile N3 --frames 0,40 --out <pasta>
& .venv/Scripts/python.exe -m scene3d.render --document cena/scene.json --profile N7 --out <pasta>
# só os takes que mudaram (seguidos na cena); o resto vem do cache ao montar a peça inteira
& .venv/Scripts/python.exe -m scene3d.render --document cena/scene.json --profile N6 --takes R2 --out <pasta>
# a sala sem a sombra da pessoa (nunca para entrega nem aprovação)
& .venv/Scripts/python.exe -m scene3d.render --document cena/scene.json --profile N3 --frames 0 --clean-plate --out <pasta>
# com props[].front na cena, o render grava também <cena>-<perfil>-mascara-<sala>.png (N3 em diante)
# animatic N2 sem som (quando os brutos do anúncio não estão nesta máquina)
& .venv/Scripts/python.exe -m scene3d.render --document cena/scene.json --profile N2 --no-audio --out <pasta>
& .venv/Scripts/python.exe -m scene3d.render compare <a>.json <b>.json   # determinismo

# F2: ficha de gravação, pranchas com checagens, teste de cartão e aprovação
& .venv/Scripts/python.exe -m scene3d.sheet cena/scene.json --provisorio
& .venv/Scripts/python.exe -m scene3d.boards --document cena/scene.json --profile N3 --out <pasta> `
    --words <work>/words.json [--matte R1=<pasta do recorte>] [--before <pasta>/boards-N1.json] [--video]
& .venv/Scripts/python.exe -m scene3d.boards card --document cena/scene.json --profile N3 --out <pasta>
& .venv/Scripts/python.exe -m scene3d.approval status --document cena/scene.json --words <work>/words.json
# só com a frase literal do usuário, quando ele aprovou de verdade (aprovar não autoriza publicar)
& .venv/Scripts/python.exe -m scene3d.approval record --document cena/scene.json --piece --level N6 `
    --words <work>/words.json --phrase "<frase do usuário>"
# piloto inteiro fora do Git (pessoa sintética; --audio/--transcript para uma voz real)
& .venv/Scripts/python.exe -m scene3d.person.pilot --out <pasta>

# F5: o documento pela Skill (nunca à mão) e a sala no anúncio pela fonte scene3d
& .venv/Scripts/python.exe -m scene3d.author new --edit edit.json --out cena/scene.json --brand pixel `
    --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon
& .venv/Scripts/python.exe -m scene3d.author event --document cena/scene.json --room rack --do flicker `
    --target teto-fluorescente --word esbarra
& .venv/Scripts/python.exe -m scene3d.author set --document cena/scene.json --room rack --path props/mesa/at --value "[0.7, 0, -2.88]"
& .venv/Scripts/python.exe -m scene3d.author ls --document cena/scene.json --room rack
& .venv/Scripts/python.exe -m scene3d.author prop remove --document cena/scene.json --room rack --id rack --cascade
& .venv/Scripts/python.exe -m scene3d.author apply --document cena/scene.json --room rack --ops lote.ops.json
& .venv/Scripts/python.exe -m scene3d.author layer --edit edit.json --take R1 --scale 0.505 --x 113 --y 740
& .venv/Scripts/python.exe -m scene3d.author attach --document cena/scene.json --edit edit.json --profile N6
& .venv/Scripts/python.exe verticalad/scripts/montagem/build.py edit.json --work <work>

& .venv/Scripts/python.exe -m pytest scene3d
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_render.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_person.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_dolly.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_pilot.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_handover.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_skill.py -s
$env:CLIPFORGE_SCENE3D_E2E = "1"; & .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_cancel.py -s
```

O render entra na fila da máquina (`scheduler/render_lock.py`):
prévias (N1–N5) como trabalho curto e o rascunho completo e a entrega (N6, N7) com uma
vez por sessão do Blender. O cache guarda um pedaço por take; uma sessão junta takes seguidos
só quando abrir o Blender de novo custaria caro perto do trabalho (custo da F0,
`render/sessions.py`). Entre duas sessões o render longo solta as vagas e guarda o lugar com
o tempo que falta, medido no próprio render (F3.5): uma prévia pedida durante uma sessão
começa no fim dela, e o render retoma do pedaço seguinte. Ele dá a vez no máximo 3 vezes
seguidas, e uma sessão nunca é interrompida. O cache de quadros e de pedaços fica em
`%USERPROFILE%\.cache\clipforge\scene3d-cache\` (ou `CLIPFORGE_SCENE3D_CACHE`); a chave
inclui o hash do take, o perfil e as versões do Blender e do construtor. Quem muda o que o
construtor desenha sobe o `BUILDER_VERSION` em `validate/registry.py`, ou o cache devolve
quadros antigos.

Cancelar (Ctrl+C, Ctrl+Break ou o `CTRL_BREAK_EVENT` de quem iniciou o render num grupo de
processos próprio) mata o Blender, apaga a pasta `.partial`, solta a vez da fila e sai com 130;
os pedaços prontos ficam no cache e a próxima execução refaz só os que faltam
(`tests/test_e2e_cancel.py`). O build do anúncio espera até 30 s essa limpeza antes de
encerrar o render à força.

Os assets ficam em `%USERPROFILE%\.cache\clipforge\scene3d-assets\` (ou
`CLIPFORGE_SCENE3D_ASSETS`), fora do repositório. Só entra asset com licença
aceita: CC0 e, nas cenas antigas, CC BY com o crédito na descrição do post
(`library/catalog.py`). Em cena nova, por decisão do usuário, asset pago ou CC BY é só
referência para um objeto próprio. `python -m scene3d.library credits <documento>
--out creditos.txt` mostra e grava esse crédito; o render e o build do anúncio também o
gravam ao lado da saída (`library/credits.py`).

Os números vêm da F0 (`skills/clipforge-scene3d/references/benchmarks.md`): amostras,
threads e motores dos perfis, o orçamento por sala (64 equivalentes 2k e 4 M de
triângulos para erro, 48 e 3 M para aviso) e a tolerância de determinismo (até 2
níveis, até 8% dos pixels, PSNR ≥ 60 dB), estes dois decididos pelo usuário em
16/12/2026 (`validate/registry.py`).
