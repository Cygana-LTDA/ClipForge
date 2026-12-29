# O anúncio na tela Edição

Conteúdo: [O que ela mostra](#o-que-ela-mostra) · [Decidir a escuta](#decidir-a-escuta) · [Trocar a trilha](#trocar-a-trilha) · [Rotas](#rotas)

Abra **Edição** e escolha o anúncio, ao lado dos projetos, ou vá direto a `/editing/ads/<slug>`; `?aba=` abre uma
ferramenta (`escuta`, `vozes`, `trechos`, `trilha`, `previa`, `resumo`). O endereço antigo, `/vertical-ads`, leva ao mesmo
lugar. Aparecem os anúncios com pasta em `artifacts/vertical-ad/<slug>/` e `edit.json`; pasta que começa com `_` não. A
tela lê o que os programas gravaram. Não monta, não renderiza a imagem e não edita o `edit.json`: isso continua no
[fluxo](../SKILL.md#fluxo).

## O que ela mostra

| Ferramenta | Serve para |
|---|---|
| **Escuta** | Ouvir os pontos que a revisão marcou e decidir cada um; o número é o que falta decidir |
| **Vozes** | O mapa de quem fala, com as tiras do olhar |
| **Trechos** | Os trechos do `edit.json` e de que gravação vêm |
| **Trilha** | Conferir e aplicar outra faixa do catálogo, sem render |
| **Quadros** | A folha de quadros do `preview.py`, que aparece no centro enquanto não há vídeo |
| **Resumo** | Marca, duração, cores e o que já está pronto; os caminhos ficam em **Detalhes técnicos** |

A linha do tempo mostra pontos da escuta, legendas, trechos e música, com a virada. Clicar leva o vídeo ao ponto e abre o
item. Ela não corta nem arrasta: a pessoa pede a mudança a você.

Montou de novo com a tela aberta? Peça à pessoa para clicar em **Atualizar**: o vídeo e a folha novos entram no lugar dos
antigos, no mesmo ponto. O volume e a tela cheia ficam na barra do vídeo.

Ferramenta vazia quer dizer que o programa daquela parte ainda não rodou: `review.py`, `speakers.py` ou `preview.py`.

## Decidir a escuta

Quem ouve e decide é a pessoa: **Confere**, ou **Trocar legenda**, com o texto certo. A decisão fica em
`review/listen-decisions.json`, na pasta do anúncio, e não muda o vídeo sozinha. Leia esse arquivo antes de
corrigir, aplique as trocas no `edit.json` e monte de novo. Borda de corte não se
resolve pela legenda: ajuste o corte. Nunca registre uma decisão no lugar dela.

## Trocar a trilha

1. Escolha a faixa. A tela sugere onde a virada cai. A regra é do programa: a âncora não pode estar no vídeo
   antes de a música poder começar, e a tela diz o limite.
2. **Conferir** simula e mostra a âncora e a virada usadas. **Aplicar música** cria um job e grava um arquivo novo,
   `NNN - Título.mp4`; nome que já existe é recusado.
3. Acompanhe na mesma ferramenta, que diz por que o job espera e deixa cancelar. O vídeo novo abre no centro.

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
