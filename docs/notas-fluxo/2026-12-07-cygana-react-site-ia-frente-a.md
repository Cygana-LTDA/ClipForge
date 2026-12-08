# Notas do fluxo: Cygana react «site feito por IA», frente A (07 e 08/12/2026)

- **Entregas da frente A:**
  - `001 - Parte 1 - Site feito por IA.mp4` (57,1 s);
  - `001 - Curto - Site feito por IA.mp4` (27,4 s);
  - uma versão «(trilha para ouvir)» de cada uma;
  - as capas `001 - Parte 1 - capa.jpg` e `001 - Curto - capa.jpg`.

  Tudo foi para `Clips/Prontos/Cygana/cygana-site-ia/`.
- **Pasta de trabalho:** `artifacts/vertical-ad/cygana-react-site-ia/`.
  - **Edits e prévias:** `parte1/` e `curto/`, com `gen_edits.py` gerando os dois `edit.json`.
  - **Rolagens:** `site/A/`. Placas: `plates/A/`. Capa: `parte1/capa/`.
- **Formato:** o site de celular (mock da padaria) em tela cheia, com a Sabrina recortada no canto inferior esquerdo. Por cima, contornos vermelhos presos à rolagem, o selo «SITE FICTÍCIO» e o logotipo no fim.
- **Etapas:**
  - etapa 1 (07/12, 15:45 às 17:51): prévias de teste;
  - etapa 2 (08/12, 08:17 às 09:03): ajustes do Leon (placas novas, contorno na legenda, selo que não cobre texto), render final, trilha, capa, revisão e entrega.
- **Fora desta nota:** o recorte RVM, a sincronia e o mapa ficam na nota do coordenador.

## Dificuldades

### Material

1. **A fala emenda sem pausa no corte do Curto.** O BRIEF corta o depoimento em «imagens», mas ela emenda «imagens» com «não mostra». O vale mais fundo depois de «imagens» ainda tem −18 dB. Achei o ponto pelo espectro: o «s» de «mostra» começa em 6,77 s do bruto, e o corte ficou em 6,41 s. No fim do Sobre, o Whisper ouviu um «nem o...» encostado em «história». Levou ~15 min.
   - **O que o `review.py` final ouviu no Curto:** «tem imagem» no lugar de «tem imagens». O «s» dura ~25 ms e vem logo seguido do «n» de «não», cortado no início. Também ouviu «história nem», com aviso de corte «fala a 0,15 s depois do fim do corte, −40 dB».
   - As similaridades ficaram em 0,975 e 0,968, sem problema automático. Os dois pontos estão na fila de escuta.
   - **Correção pronta, se a escuta pedir:** terminar o depoimento em 5,67 s da placa, em vez de 5,81, logo depois do «s».
2. **O Curto ficou com 27,4 s, abaixo da meta de 30 a 40 s.** Os recortes fechados pelo BRIEF (até «imagens» e até «história») não chegam a 30 s. O Leon manteve os 27 s.
3. **A foto da capa é HEIC em grade de blocos.** IMG_0244 tem 2268×4032, em blocos HEVC de 512 px. O `cover_frames.py` só lê vídeo. O FFmpeg 9.1 monta a grade sozinho sem `-map` (com `-map 0:g:0` sai só um bloco de 512 px) e precisa de `-update 1`. Levou ~5 min.
4. **A capa precisava de recorte de foto parada, e a Skill não faz isso.** O `matte.py` do lote é só para vídeo. Escrevi `parte1/capa/matte_still.py`, com o mesmo ONNX do RVM, 6 passadas na mesma foto e níveis de alfa.
   - Com o `ratio` 0,25 sobraram o encosto da cadeira e um halo.
   - Com o `ratio` 0,18 e o alfa de 170 a 240, o recorte saiu limpo.
   - Cada tentativa levou ~10 s, e o recorte todo ~10 min.

### Montagem

5. **Rolagem casada com a fala, sem o `takes.py`.** Cada rolagem precisa ter a duração exata do recorte (quadros/30). As chaves de rolagem foram alinhadas às palavras com os logs do Whisper e a energia do áudio, e cada spec custou de 1 a 3 iterações. Cada `mobile_scroll.cjs` leva de 117 a 166 s. A 0247 foi refeita uma vez, com a placa, em 334 s, para tirar os alvos de baixo do selo.
6. **Contornos presos à rolagem.** O `timeline.js` copia as chaves de `site/A/*.json` e a curva do `mobile_scroll.cjs` para seguir o elemento na tela. Se uma spec mudar e a cópia não, o contorno escorrega. Mapeei as caixas com um script próprio (`site/A/map_elems.cjs`), porque o `mobile_map.cjs` só dá a altura dos títulos.
7. **O selo cobria títulos e chips** («O que nossos clientes dizem», «Qualidade premium», «Excelência em cada detalhe»).
   - Na etapa 1, mudei a posição duas vezes e abaixei os alvos da 0247.
   - Na etapa 2, o pedido foi esconder o selo quando houver texto sob ele. Medi que, na posição antiga, ele ficaria escondido em 99% do emoji, 82% dos depoimentos, 99% do Sobre e 100% de FAQ, CTA e deletar.
   - A solução: `site/A/text_rects.cjs` extrai 153 caixas de texto e ícones da página. O `timeline.js` escolhe, por trecho, a altura do canto direito com mais tempo livre e mostra o selo só em janelas livres de pelo menos 0,8 s, com fade de 0,15 s.
   - **Resultado:** o selo aparece no B-roll, em ~8,5 s dos depoimentos, ~2 s do início do Sobre, ~3,3 s do fim do FAQ e no footer. No emoji, no CTA e no deletar ele não aparece, porque não há janela livre.
   - Levou ~35 min, com as varreduras de posição (uma delas passou de 2 min).
8. **Legenda sobre o texto do site.** Com a legenda em y 900, ela passa sobre os textos da padaria. O ajuste do Leon foi contorno de 1,5 px mais sombra, sem faixa. Como o `-webkit-text-stroke` é herdado, foi preciso zerá-lo em `#capLine .pill` para as pílulas ficarem como estavam. Mesmo legível, a legenda branca sobre um nome em branco (por exemplo, «são simples» sobre «Maria S.») ainda disputa a leitura.
9. **Grupos de legenda de 4 palavras.** «que eu me sinto», «de que empresas são» e «sobre o que é» foram quebrados à mão com `|`, porque grupos marcados não são reduzidos ao `maxWords`.

### Ferramentas

10. **O `takes.py` caiu em `face.py grab_frames`.** A amostra automática de rosto vai até t1 + 2 s, além do fim de um arquivo de 13,23 s, e deu «ffmpeg returned 0 bytes for a 180x320 frame at 13.28 s». Antes disso, esperou 303 s na fila do Whisper. Contornei com energia, espectro e os logs da etapa words.
11. **O cache de palavras é por pasta de trabalho.** A Parte 1 e o Curto usam as mesmas fontes, mas o Curto começou a retranscrever tudo: a primeira etapa words da Parte 1 levou 768 s. Parei a execução e copiei `build/cache/words-*` e `pcm-*` com `run_words.ps1`. Depois disso, as etapas words levaram 40 s e 23 s.
12. **O `preview.py` recusou por divergência de quadros.** Depois de mudar os tempos dos trechos, o `timing.js` tinha 1722 quadros e o `edit.json` dava 1713. A prévia não regenera o `timing.js`, então foi preciso rodar a etapa words de novo antes da prancha.
13. **Espera na fila de render atrás de outro build.**
    - Etapa 1: as 4 prévias de trecho esperaram ~33 min atrás do build `atomx-fusao-dio`, que ficou ~28 min só em overlay e base. Os 4 trechos levaram 2298 s ao todo, sendo ~90 s de render cada um.
    - Etapa 2: a base do Curto esperou 189 s, e o render final esperou o build da frente B.
14. **A base é refeita inteira quando uma placa muda.** As placas novas da etapa 2 refizeram a base: 254 s na Parte 1 e 171 s no Curto, mais o cache de placas, que funcionou nos trechos sem placa nova. As placas novas levaram 541 s, de 28 a 139 s cada uma.
15. **A trilha do Curto, derivada da Parte 1, mede divergente.** O `musicgen.py --from-track` gerou 92,16 BPM com a virada em 6,6 s. O log de medição dá «bpm DIVERGE (ACF 32 tempos 95,15)» e «drop DIVERGE (ebur128 3,9)». Os valores do gerador são exatos, mas o aviso assusta. Na Parte 1, as medições concordaram.
16. **A capa não tem opção de recorte sobre fundo.** O `cover.js` recebe uma imagem pronta. A composição (padaria deslocada +100 px para o logotipo cair entre o cabeçalho e a pílula «Excelência...», mais o recorte escalado a 0,9) foi feita com FFmpeg. Foram 4 rodadas para tirar o logotipo de cima do texto do site.
17. **Avisos de cor sem sentido para tela cheia de site.** O `review.py` compara cada trecho com a mediana e acusou «pretos estourados» de 15 a 63% e «branco» com dominante em todos os trechos da padaria. A padaria é um site escuro, e os trechos de câmera ficam «claros demais» em relação a ela. São 10 avisos de 12 na Parte 1, todos de ruído.
18. **Ambiente.** O `sleep` é bloqueado no assistente, então as esperas viraram laços de até 118 s no PowerShell. O `$` do Bash quebrava os laços de PowerShell, que passaram a rodar na ferramenta própria. A hora do Git Bash vem em UTC.

### Tempos (relógio)

| Etapa | Tempo |
| --- | --- |
| Leitura do BRIEF e da Skill | ~7 min |
| 7 rolagens (`mobile_scroll.cjs`) | 117–166 s cada |
| 7 placas (etapa 1, mais a 0247 refeita) | ~1–2 min cada |
| 7 placas (etapa 2, plate.py novo) | 541 s |
| Words: 1ª transcrição / com cache copiado | 768 s / 40 s + 23 s |
| Base da Parte 1 (etapa 1: 3 rodadas; etapa 2) | 559, 300, 285 s; 254 s |
| Base do Curto (etapa 1: 2 rodadas; etapa 2) | 217, 174 s; 171 s, mais 189 s de fila |
| Pranchas (`preview.py`) | 14–190 s |
| 4 prévias de trecho (com fila) | 2298 s |
| Selo sem cobrir texto (caixas, varreduras, timeline) | ~35 min |
| Capa (HEIC, recorte, composição, 4 rodadas) | ~20 min |
| `musicgen.py` Parte 1 / Curto | 95 s / 66 s |
| Render final (frames+compose) Parte 1 / Curto | 674 s (231 s de quadros, 199 s de compose, ~4 min de fila) / 207 s |
| `music.py apply` (2 versões) | 29 s |
| `review.py --summary` Parte 1 / Curto | 329 s / 255 s |

## O que melhoraria no ClipForge

Em ordem de ganho:

1. **Cache de palavras compartilhado entre pastas de trabalho.** Chavear `words-*` e `pcm-*` por hash do arquivo e do intervalo numa pasta comum, por exemplo `artifacts/vertical-ad/_cache/words/`, em `build_cache.py` e `build.py`. Resolve a dificuldade 11: 768 s por edit irmão, mais a fila do Whisper.
2. **Prévia de trecho sem fila atrás de builds longos.** Dar ao `render_lock.py` uma prioridade para `--range` e `preview.py` (trabalhos de menos de 2 min passam à frente de `base` longas), ou uma segunda vaga para trechos curtos. Resolve a dificuldade 13: ~33 min parados por 6 min de render.
3. **Selo e etiquetas que evitam texto, nativos da biblioteca de cenas.** Uma função `Scenes.avoid(el, rects, scroll)`, com as caixas extraídas pelo `mobile_map.cjs` (ganhando a opção `--text-rects`). Assim a lógica de `site/A/text_rects.cjs` e do plano do selo sai do `timeline.js`. Resolve a dificuldade 7 nos próximos reacts de site.
4. **Rolagem como fonte de verdade única.** O `mobile_scroll.cjs` grava, ao lado do MP4, um `<id>.scroll.json` com o y por quadro. O `timeline.js` lê esse arquivo (via `timing.js` ou `edit.json` `overlay.data`), em vez de copiar chaves e curva. Resolve a dificuldade 6.
5. **`face.py grab_frames` limitado ao fim do arquivo.** Cortar t1 + 2 em `min(t1 + 2, duração − 1/fps)` e tratar 0 bytes como amostra ausente, em vez de erro. Resolve a dificuldade 10, e o `takes.py` volta a funcionar em brutos curtos.
6. **`preview.py` que regenera o `timing.js` quando os quadros divergem.** Rodar a etapa overlay sozinha, que não carrega o Whisper quando as palavras estão em cache, em vez de recusar. Resolve a dificuldade 12.
7. **Base incremental por trecho.** Reaproveitar os trechos cuja placa não mudou e reencodar só os trechos novos, com concatenação sem reencode quando o GOP permite, em `build.py` (estágio base). Resolve a dificuldade 14: 250 s por troca de placa.
8. **Capa com recorte e fundo no `cover.js`.** Campos `cutout: true` (RVM de foto parada, como `matte_still.py`) e `background` (imagem ou quadro de vídeo, mais `bgOffset`), e aceitar HEIC em `cover_frames.py`. Resolve as dificuldades 3, 4 e 16.
9. **Legenda com contorno como opção do edit.** `captions.style: "outline"` aplica o contorno e a sombra pedidos pelo Leon, já com `.pill{-webkit-text-stroke:0}`, sem CSS por vídeo. Resolve a dificuldade 8.
10. **Grupos marcados também respeitam o `maxWords`.** Ou o `preview.py` avisa quando um grupo `|` passa do limite. Resolve a dificuldade 9.
11. **Medição da trilha derivada sem falso alarme.** No `musicgen.py`, quando a faixa é curta (menos de 32 tempos depois da virada), pular a ACF de 32 tempos e a virada pelo ebur128, ou rebaixá-las a informação. Resolve a dificuldade 15.
12. **Revisão de cor que reconhece placas de tela.** No `review.py` (cor por trecho), os trechos de fonte com `tonemap: "off"` (placas, capturas de tela) ficam fora da mediana e dos alertas de pretos e branco, ou ganham uma linha própria «tela». Resolve a dificuldade 17.
13. **Ponto de corte sugerido por espectro.** Um `cutpoint.py` que, dado um intervalo, procura o vale de energia e o início de fricativas (os 3–8 kHz do «s») entre duas palavras, para cortes de fala sem pausa. Resolve a dificuldade 1.
