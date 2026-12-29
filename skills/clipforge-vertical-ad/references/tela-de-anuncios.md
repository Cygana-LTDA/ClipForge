# A tela Anúncios verticais

Conteúdo: [O que ela mostra](#o-que-ela-mostra) · [Decidir a escuta](#decidir-a-escuta) · [Trocar a trilha](#trocar-a-trilha) · [Rotas](#rotas)

`/vertical-ads` mostra os anúncios que já têm pasta em `artifacts/vertical-ad/<slug>/` com `edit.json`; pasta que
começa com `_` não aparece. Ela lê o que os programas gravaram. Não monta, não renderiza a imagem e não edita o
`edit.json`: isso continua no [fluxo](../SKILL.md#fluxo).

## O que ela mostra

| Aba | Serve para |
|---|---|
| **Escuta assistida** | Ouvir os pontos que a revisão marcou e decidir cada um |
| **Vozes** | O mapa de quem fala, com as tiras do olhar |
| **Trechos e fontes** | Os trechos do `edit.json` e de que gravação vêm |
| **Trilha** | Validar e aplicar outra faixa do catálogo, sem render |
| **Prévia** | Os quadros feitos pelo `preview.py` |

Aba vazia quer dizer que o programa daquela parte ainda não rodou: `review.py`, `speakers.py` ou `preview.py`.

## Decidir a escuta

Quem ouve e decide é a pessoa: **Confere**, ou **Trocar legenda**, com o texto certo. A decisão fica em
`review/listen-decisions.json`, na pasta do anúncio, e não muda o vídeo sozinha. Leia esse arquivo antes de
corrigir, aplique as trocas no `edit.json` e monte de novo. Borda de corte não se
resolve pela legenda: ajuste o corte. Nunca registre uma decisão no lugar dela.

## Trocar a trilha

1. Escolha a faixa. A tela sugere onde a virada cai. A regra é do programa: a âncora não pode estar no vídeo
   antes de a música poder começar, e a tela diz o limite.
2. **Validar** simula e mostra a âncora e a virada usadas. **Aplicar trilha** cria um job e grava um arquivo novo,
   `NNN - Título.mp4`; nome que já existe é recusado.
3. Acompanhe na mesma aba, que diz por que o job espera e deixa cancelar.

A imagem é reaproveitada, então leva segundos. Pelo terminal, o mesmo serviço é o `music.py apply`
([trilha](trilha.md)). Faixa sem licença ou não aprovada pelo usuário não entra numa entrega.

## Rotas

Base `http://127.0.0.1:5187/api/vertical-ads`. As que gravam pedem o cabeçalho `Idempotency-Key`; a simulação, não.

| Rota | Uso |
|---|---|
| `GET /` e `GET /{slug}` | Lista e detalhe |
| `GET /tracks` | Faixas do catálogo que servem a um anúncio |
| `GET /{slug}/speakers`, `/speakers/gaze`, `/preview`, `/video?output=` | Vozes, tiras do olhar, quadros e o MP4 |
| `POST /{slug}/listening/{itemId}/decision` | `{decision, caption?}`: grava o que a pessoa decidiu depois de ouvir |
| `POST /{slug}/music-jobs?dryRun=true` | `{trackId, dropOn?, dropAt?, outputName?}`; devolve `appliedDropOn` e `appliedDropOnSource` |
| `POST /{slug}/music-jobs`, `GET /{slug}/music-jobs` | Aplica, e lista os jobs |

O job se cancela em `POST /api/jobs/{id}/cancel`. `track_anchor_unresolved` quer dizer que nenhuma âncora serviu:
diga `dropOn` ou `dropAt`. Regras completas: [`#anuncios-verticais`](../../../docs/index.html#anuncios-verticais).
