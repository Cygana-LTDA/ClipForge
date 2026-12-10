# Notas do fluxo: Cygana «Site bom de verdade», frente B (07/12 e 08/12/2026)

- **Roteiro:** react «site feito por IA», parte 2. O gancho «…só deletando esse» passa sobre a padaria. A virada é «Agora eu vou te mostrar o que é um site bom de verdade». Depois vem a LE METHOD.
- **Bruto:** cortes 0246 e 0252 do iPhone, com o recorte da Sabrina feito pelo coordenador (`matte/`).
- **Entregas** em `Clips/Prontos/Cygana/cygana-site-ia/`:
  - `001 - Parte 2 - Site bom de verdade.mp4`: 36,9 s, sem trilha;
  - `001 - Parte 2 - Site bom de verdade (trilha para ouvir).mp4`: a trilha `musicgen-calm-tech-96bpm-d-major-s2-37s` aguarda a escuta do Leon;
  - `001 - Parte 2 - capa.jpg`.
- **Pasta de trabalho:** `artifacts/vertical-ad/cygana-react-site-ia/`, com rolagens em `site/B/`, placas em `plates/B/` e edição em `parte2/`.
- **Etapas:** prévias em 07/12. Em 08/12, o Leon aprovou com ajustes: placas com a borda nova, contorno na legenda, selo «SITE FICTÍCIO» fora das palavras do site e a grafia do BRIEF.

O recorte RVM, a sincronia e o mapa ficam na nota do coordenador.

## Dificuldades

### Material

1. **O `mobile_map.cjs` mediu as posições no meio das animações.**
   - A LE METHOD revela os blocos com animação ao rolar. O mapa lê o `getBoundingClientRect` logo após o carregamento, com o bloco ainda deslocado, e as posições saíram cerca de 28 px fora.
   - Eu medi de novo com scripts avulsos no mesmo estado da ferramenta de rolagem (rolagem feita, `settle` cumprido).
   - Custou duas rodadas de rolagem: 16:03–16:15 e 16:58–17:00 de 07/12.
2. **Cabeçalho fixo de 80 px.**
   - O cabeçalho da LE METHOD fica sobre o conteúdo. Os selos de confirmação que caíam embaixo dele sumiam.
   - Tive que somar a altura do cabeçalho à conta e apagar o selo quando ele chega perto, com `hdr = clamp((vy − 98)/12)` no `timeline.js`.
   - Nada na ferramenta informa que existe um cabeçalho fixo nem a altura dele.
3. **Imagens carregadas sob demanda e página curta no fim.**
   - As fotos da LE METHOD entravam depois do primeiro quadro.
   - No rodapé, a página acabava antes de os ícones das redes saírem de trás da Sabrina.
   - Acrescentei ao `mobile_scroll.cjs` os campos `waitImages`, `settle` e `padBottom`, todos opcionais e com o padrão antigo para a frente A.
4. **As bordas do Whisper não serviam para cortar.**
   - Os limites das palavras vinham adiantados ou atrasados em relação à fala real. Cortar por eles comia sílaba ou deixava respiração.
   - Defini o início e o fim de cada tomada pelo perfil de energia da voz, com numpy no `.venv`.
   - O Whisper também ouviu diferente do BRIEF em 5 pontos, e a legenda segue o BRIEF:

     | Tomada | Whisper | Legenda |
     | --- | --- | --- |
     | cta | «o CTA» | «a CTA» |
     | cta | «um usuário» | «o usuário» |
     | emp | «o que é empresa» | «o que é a empresa» |
     | vir | «agora vou» | «Agora eu vou» |
     | topo | «Agora veja se eu rio.» | «Agora veja esse aqui.» |

     A quinta linha é a única que o `review.py` marcou como PROBLEMA (similaridade 0,79). Pelo contexto, ela mostra o site, então é engano do Whisper, mas só a escuta confirma.
5. **Pausa longa e trechos que não entram.**
   - Uma pausa de 1,1 s no meio de lm-topo virou duas tomadas: topo e topo2.
   - A fala «Localização» ficou fora: cta2 começa em 131,02 s do bruto.
   - O rótulo LOCALIZAÇÃO do site ficou fora da tela, com a rolagem de cta limitada a 13838.

### Montagem

6. **Rolagens refeitas.**
   - Mudei especificações com o laço de rolagem já rodando, e cta2 saiu da versão antiga. Invalidei a linha do log, renomeei o vídeo para `-OLD` e refiz.
   - No total foram 5 logs de rolagem (`scroll.log` a `scroll5.log`), e cada rolagem da LE METHOD leva cerca de 1 a 2 min.
7. **Nenhum overlay preso à página que rola.**
   - Os selos de confirmação ficam sobre palavras do site («informações», «botões», «empresa», «planos», «explicativa», «rede»). Mas o overlay só conhece o tempo do vídeo, não a rolagem.
   - Copiei as chaves de rolagem de cada especificação para um `SCROLL` no `timeline.js` e reescrevi o easing. Cada selo é posicionado por `(x·3, (y − scrollAt)·3)`.
   - Toda mudança numa especificação exigia mudar o `timeline.js` também. Dois selos saíram da área segura: cgCk3 no topo do Shorts e cgCk2 14 px à direita.
8. **O selo «SITE FICTÍCIO» cobria palavras do site** (ajuste de 08/12).
   - Anotei à mão as caixas das palavras da padaria (`PAD_WORDS`) e a rolagem da virada (`PAD_SCROLL`).
   - O `sealHit(t)` amostra t ± 0,12 s a cada 0,04 s e apaga o selo com um fade curto enquanto uma palavra passa. Na LE METHOD, o selo some.
9. **Legenda sobre texto do site** (ajuste de 08/12).
   - «de verdade.» passa sobre o Lorem e «Agora» sobre «VIVER.». O Leon recusou faixa cinza, e o contorno de 1,5 px com sombra resolveu.
   - Conferi quadro a quadro em resolução cheia, porque nenhuma checagem automática olha o que está atrás da legenda.
10. **Capa com o rosto baixo no quadro.**
    - Na placa, a Sabrina fica em y 922 com escala 52%, então o rosto fica perto de y 1380.
    - O `cover.js` limita o deslocamento vertical ao tamanho da foto, e com zoom 1,5 o rosto caía em y 1110, sobre o título.
    - Resolvi com `offset` [−90, −1180] e `textTop` 1180, em 3 tentativas com `--guias`, por cerca de 10 min.

### Ferramentas

11. **Placa corrompida ao parar o script.**
    - Parar o `make_plates.ps1` deixou um `0246.mov` sem o átomo moov. O `plate.py` grava direto no arquivo final. Apaguei o arquivo parcial e refiz.
    - Em 08/12, um vigia que esperava o `replate.log` chegou ao fim do prazo. Lancei o build com a placa de planos ainda sendo gravada, e ele falhou com «moov atom not found».
    - Refeito depois do «fim» do log, com base em 150 s.
12. **Erro de sintaxe no PowerShell.** `"$id:"` no `make_plates.ps1` é lido como unidade de escopo. Passei para `${id}`.
13. **Espera em primeiro plano limitada a 180 s.** As placas e o build passam disso, então usei vigias em segundo plano. Não existe na Skill um «espere este arquivo ficar pronto».
14. **Filas e trabalho simultâneo com a frente A.**

    | Etapa | Data | Tempo |
    | --- | --- | --- |
    | Placas: 6 primeiras | 07/12 | 16:15–16:24; cta2 e footer depois |
    | Palavras | 07/12 | 576 s, dos quais 170 s na fila do Whisper |
    | Base | 07/12 | 196 s |
    | Prévias `--range` | 07/12 | 116 s, 45 s e 30 s |
    | Novas placas: as 8 | 08/12 | 08:18:03–08:27:01, com a frente A rodando junto |
    | Base | 08/12 | 150 s |
    | Fila do render | 08/12 | 172 s |
    | Render: quadros | 08/12 | 109 s |
    | Render: composição | 08/12 | 116 s, fim às 08:38:47 |
    | `music.py apply` | 08/12 | cerca de 28 s |
    | `review.py --summary` | 08/12 | 08:39:46–08:51:29, quase todo na fila do Whisper |

    A revisão também deu avisos de cor por trecho, com pretos «estourados» de 30 a 80% e saturação de −67% a +324% contra a mediana. Num react de sites, as telas pretas e a padaria clara não são grade, então esses avisos não se aplicam. Ver o item 12 da lista abaixo.
15. **Medição da trilha com «DIVERGE».**
    - O `musicgen.py --register` mediu o drop em 5,55 s, contra 3,9 s pelo ebur. O andamento deu 95,79 BPM, contra 97,28.
    - A trilha é calma, sem batida marcada, e a medição de drop não é confiável nesse estilo. Registrei, e a aprovação fica com a escuta.
16. **Eu não ouço o áudio.**
    - Medi −14,0 LUFS e pico real de −1,6 dBTP na versão com trilha, além dos cortes por energia.
    - A naturalidade dos cortes e a trilha dependem da escuta do Leon.

## O que melhoraria no ClipForge

Em ordem de ganho. A fila com posição e quem está na frente já está na Skill (1.3.0) e saiu desta lista.

1. **Overlay preso à página.** O `mobile_scroll.cjs` grava, junto do vídeo, um JSON com o `scrollY` de cada quadro e as caixas dos elementos pedidos por seletor ou texto. O `timeline.js` passa a ter `pageAt(take, x, y)` no runtime da Skill (`renderer/`), lendo esse arquivo. Resolve as dificuldades 7 e 2 e acaba com a cópia das chaves de rolagem.
2. **Medir com a página parada.** O `mobile_map.cjs` (e a futura versão na Skill) desliga animações e transições, com `prefers-reduced-motion` e `*{animation:none!important;transition:none!important}`, rola a página inteira antes de medir e informa a altura de cabeçalhos `position:fixed/sticky`. Resolve as dificuldades 1 e 2.
3. **Gravação atômica nas ferramentas de placa.** O build já grava os quadros, a composição e o cache em arquivos temporários (1.3.0). Faltam o `plate.py` e o `mobile_scroll.cjs`, que devem gravar em `*.part` e renomear no fim, e um `--wait <arquivo>` (ou um marcador `.ok`) para os consumidores esperarem o arquivo pronto. Resolve as dificuldades 11 e 13.
4. **Limites de tomada pela energia da voz.** Criar um `scripts/bounds.py` na Skill, ou uma opção do `paperedit.py`, que sugere `src [início, fim]` de cada tomada pela energia em volta das palavras do Whisper e marca pausas acima de 0,8 s como pontos de divisão. Resolve as dificuldades 4 e 5.
5. **Rolagem só do que mudou.** O `mobile_scroll.cjs` guarda o hash da especificação ao lado do vídeo e refaz só as especificações alteradas. Resolve a dificuldade 6.
6. **Selos que evitam texto.** Com as caixas do item 1, um ajudante no `timeline.js` apaga ou desloca o elemento quando ele cruza texto do site. O `review.py` acusa overlay sobre texto. Resolve a dificuldade 8.
7. **Checagem do fundo da legenda.** O `review.py` mede o contraste local atrás do `#capLine` em cada grupo e lista os grupos sobre fundo carregado. O contorno já é opção de `captions` no `edit.json` (1.3.0). Resolve a dificuldade 9.
8. **Capa com rosto baixo.** O `cover.js` detecta quando o rosto cairia sobre o título e sobe o texto ou aceita `textTop: "auto"`. Ele também passa a permitir `faceTarget` sem o limite da altura da foto, preenchendo com fundo escuro. Resolve a dificuldade 10.
9. **Levar as ferramentas de site para a Skill.** `mobile_map`, `mobile_scroll` (com `waitImages`, `settle`, `padBottom`) e `plate.py` saem de `tools/` do lote para `skills/clipforge-vertical-ad/scripts/`, com documentação no `edit-json.md`. Resolve as dificuldades 3 e 12 e evita cópias por lote.
10. **Drop medido só em trilhas com batida.** O `musicgen.py --register` marca «não aplicável» em vez de «DIVERGE» quando a faixa não tem ataque claro. Resolve a dificuldade 15.
11. **Cor por trecho com conteúdo de tela.** No `review.py`, as fontes marcadas como captura de tela ou site (por exemplo, `"kind": "screen"` na fonte do `edit.json`) ficam fora dos alertas de pretos, saturação e branco, ou a análise passa a olhar só a área do rosto. Hoje são 9 avisos falsos por vídeo e eles escondem os avisos reais.

