# Anúncio vertical

O programa que monta os anúncios a partir da gravação. O fluxo de trabalho, os contratos do `edit.json` e as regras
editoriais estão na Skill [`clipforge-vertical-ad`](../skills/clipforge-vertical-ad/SKILL.md), que também guarda os
kits de marca (`brands/`) e os exemplos (`examples/`). A pasta dos kits está escrita em `module_home.BRANDS_DIR` e no
`covers/cover.js`; um teste compara os dois.

| Pasta | O que tem |
|---|---|
| `scripts/comum/` | `adlib` (regras do `edit.json`) e as ferramentas que todos usam ([mapa](../docs/index.html#anuncio-arquivos)): fala, cor, estilo de legenda, o rosto que o edit diz, recibos da montagem, relatório do que foi reaproveitado, migração. O FFmpeg, o recorte da pessoa, a procura do rosto, a gravação segura e o cache da máquina vêm de [`media/`](../media/__init__.py), e as áreas cobertas pelos aplicativos, de [`formats/zones.py`](../formats/zones.py). |
| `scripts/montagem/` | `build.py` (a entrada), um arquivo por etapa e por assunto ([mapa](../docs/index.html#anuncio-arquivos)), efeitos sonoros, voz de fundo, texto de página, luz, máscara, sombra e câmera das cenas. `for_scene3d.py` é a porta do Cenário 3D: tudo o que ele pode usar do anúncio. No outro sentido, o anúncio usa só [`scene3d/for_ad.py`](../scene3d/for_ad.py). |
| `scripts/legenda/` | Agrupamento, legenda × rosto, contraste, área segura. |
| `scripts/trilha/` | `music.py` (medição e troca da trilha de um vídeo pronto) e `generate_track.py` (trilha por código na medida de um anúncio). A conta de som, o catálogo e o gerador moram em `audio/`. |
| `scripts/recorte/` | `matte.py` (o comando do recorte da pessoa), camadas, placas, quadros de capa, teste de leiaute. |
| `scripts/material/` | Entrada do material, roteiro, folha de quadros, vozes, olhar, sincronia, paper edit. |
| `scripts/revisao/` | `review.py`, `preview.py`, prévia de cor, qualidade, determinismo dos quadros. |
| `renderer/`, `template/`, `covers/` | Interface em Chromium (Node), modelo do overlay e capa. |
| `tests/<assunto>/` | Os testes, com a mesma divisão; `tests/fixtures/` também é lida pelos testes em C#. |

Os scripts são módulos soltos que se importam pelo nome. O que importa um script de outra pasta (ou da fila, em
[`scheduler/`](../scheduler/README.md)) começa com as duas linhas do `scripts/adpaths.py`. Quando um assunto passa a
importar outro, a tabela `AD_SUBJECTS` do `scripts/suite_map.py` muda junto: o `--changed` escolhe os testes por ela.

Os arquivos em `skills/clipforge-vertical-ad/scripts/` são atalhos para comandos escritos antes de 22/12/2026. Saem
quando as três máquinas estiverem na versão nova; nada no repositório pode usá-los.

`scripts/revisao/caption_options.py` mostra as opções de legenda (`caption-looks.json`) num quadro do vídeo.
`scripts/material/sample_ad.py` faz por código a gravação, as vozes, as palavras e a trilha de um `edit.json` de exemplo.
`tests/fixtures/ad/` é o menor anúncio completo (3,2 s) e roda do começo ao fim num teste.

```powershell
& .venv/Scripts/python.exe verticalad/scripts/montagem/build.py edit.json --work <work>
python scripts/run_tests.py vertical-ad -- montagem        # os testes de um assunto
python scripts/run_tests.py vertical-ad -- test_matte.py   # um arquivo, sem dizer a pasta
```
