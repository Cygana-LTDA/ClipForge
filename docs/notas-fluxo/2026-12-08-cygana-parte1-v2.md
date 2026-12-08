# Notas do fluxo: Cygana react «site feito por IA», Parte 1 versão 002 (08/12/2026)

- **Pedido do Leon (08/12):** tirar a legenda de cima da cabeça da Sabrina e começar o vídeo na caveira, com o trecho até a fala acelerado para durar ~1,5 s.
- **Entregas** (em `Clips/Prontos/Cygana/cygana-site-ia/`, sem sobrescrever o 001):
  - `002 - Parte 1 - Site feito por IA.mp4` (52,2 s, sem trilha);
  - `002 - Parte 1 - Site feito por IA (trilha para ouvir).mp4`, com a faixa `musicgen-calm-tech-94bpm-d-major-s1-52s` (derivada da do 001, **pendente de escuta**);
  - `002 - Parte 1 - capa.jpg`, cópia da capa do 001.
- **Pasta de trabalho:** `artifacts/vertical-ad/cygana-react-site-ia/parte1-v2/`, com `edit.json`, `timeline.js`, `scene.css`, os scripts `retime.py` e `check_cap_face.py`, as prévias em `check/` e os `run_*.sh`.
- **Etapas:**
  - leitura e prévias (rodada 1): 09:15 às 10:20;
  - legenda abaixo do pescoço (rodada 2): ~10:25 às 10:50;
  - teste na linha do WhatsApp (rodada 3): ~10:55 às 11:05;
  - render, trilha, revisão e entrega: 11:05 às 11:40.

## O que foi feito

1. **Abertura.** Saíram as tomadas «abre» (IMG_0240) e «broll» (IMG_0243). O vídeo começa no quadro 0,3 s da IMG_0242 (a caveira).
2. **Gancho acelerado.** O trecho da caveira foi dividido em dois:
   - `cavrampa`: mudo, só imagem, com 2,5 s do bruto (0,3 a 2,8 s) em 1,37 s;
   - `caveira`: a fala, em 1x, começando em 2,8 s; o «É» começa em 2,91 s do bruto, então nenhuma sílaba é cortada.
   - A imagem vem de `src/cav-suave.mp4`, gerado por `retime.py`: roda a ~2x e desce em cosseno até 1x nos últimos 0,5 s, chegando ao corte em 1x. O plano é contínuo.
   - A primeira palavra entra em 1,50 s. Há um whoosh no giro da câmera.
   - O 2x constante (`edit-2x.json`) foi testado lado a lado: no corte, o movimento cai pela metade de um quadro para o outro (25,4 → 12,5 de diferença média por quadro), contra a descida gradual da rampa (18,9 → 16,4 → 15,2). O Leon escolheu a rampa suave.
3. **Legenda por tomada.** O `timeline.js` troca o `top` da legenda por trecho (`CAP_TOP`), com `!important` inline, que vence o `!important` do `scene.css`.
   - **Site:** y 900. O topo da cabeça da Sabrina recortada fica em ~y 1220.
   - **Caveira:** y 1205, abaixo do pescoço. A tomada foi fechada para 1,3x (`cropX` 45, `cropY` 576), para o pescoço terminar em ~y 1110 e a legenda (caixa de 56 px) ficar acima de y 1248, a base do Shorts e do TikTok.
4. **Prova legenda × cabeça e pescoço**, com `check_cap_face.py`, quadro a quadro, contra a caixa da legenda do probe do render:
   - nas placas, contra o topo da silhueta do recorte RVM;
   - na caveira, contra o rosto (pele) e o fim do pescoço.
   - **No 001:** 102 quadros reprovados («abre» e «caveira»).
   - **Na 002:** 0 reprovados. A folga mínima é de 61 px na caveira e de 279 px nas placas.
5. **Revisão (`review.py --summary`):** OK, com −14,0 LUFS, −2,9 dBTP, voz 0,99, 0 saídas de área segura e 0 glitches.
   - Ficaram 11 avisos de cor e de ritmo, iguais aos do 001 (ruído das placas de site escuras).
   - Na fila de escuta ficaram 7 elisões e divergências de legenda dos trechos que não mudaram (pra/para, «parecem/parece»).

## Dificuldades

1. **A rampa da Skill só desacelera ao contrário.** `takes[].picture.speed` exige `0 < from < to <= 4`: começa lenta e acelera até a velocidade real (a câmera lenta da Pixel). O Leon pediu o contrário: acelerado e chegando a 1x na fala.
   - Escrevi `retime.py`, que grava o plano como uma fonte nova (SDR, com a mesma escala e o mesmo `TONEMAP_HDR` do build, e `"tonemap": "off"` no edit).
   - Como acelerar não precisa de interpolação, cada quadro de saída pega o quadro de 60 qps mais próximo da curva.
   - Levou ~20 min, mais 16 s de render por curva.
2. **O concat de PNG com `duration` repete 1 quadro a cada 6.** O primeiro `retime.py` usava o mesmo método do `build.py ramp_plate` (lista do concat com `duration 1/30`, depois `fps=30`). A medição de movimento quadro a quadro mostrou um quadro repetido e outro pulado a cada 6 (o PNG entra a 25 qps).
   - Um teste sintético com 30 PNGs reproduz o problema: 5 repetidos.
   - O mesmo padrão aparece no fim rápido da rampa R1 da Pixel (`pixel-mesmo-problema/build/v_R1.mp4`).
   - Corrigi o `retime.py` com uma sequência numerada a 30 qps. **Não mexi no `build.py`**, que tem mudanças de outra sessão.
   - Levou ~15 min, mais 107 s de base refeita.
3. **Não há detector de rosto no `.venv`** (sem OpenCV nem mediapipe) e o RVM não podia rodar de novo. A prova da caveira usa a caixa de pele do `face.py`, em três tentativas:
   - os componentes do `face.components` são listas de pontos, não máscaras;
   - o braço levantado encosta na mancha pelo ombro e alargava a caixa: limitei a uma faixa de ±170 px em volta do rosto;
   - a blusa creme e o cabelo com luz passam na caixa de pele da Skill (Cr ≥ 133). Medidos: pele com Cr de 142 a 174, blusa e cabelo de 129 a 136. O pescoço passou a contar só pele estrita.
   - Por isso a prancha desenha rosto, cabeça, fim do pescoço e legenda em cada quadro, para conferir a olho. Levou ~30 min.
4. **«Abaixo do pescoço» briga com as áreas seguras.**
   - **Rodada 1:** a legenda em y 1180 ficou no pescoço. Medi «abaixo do queixo», mas não o pescoço inteiro.
   - **Rodada 2:** fechar a caveira para 1,3x resolveu nela.
   - **Rodada 3:** nas placas do site, o pescoço da Sabrina recortada termina em ~y 1720, dentro da faixa coberta pelo Reels, pelo TikTok e pelo Shorts (a partir de y 1248). O teste na linha do ícone do WhatsApp (y 1760) teve 49 trechos fora da área segura e chocou com o balão «Fale conosco» do site. O Leon deixou na melhor forma: y 900 no site.
   - As três rodadas custaram ~50 min e 3 bases (227, 107 e 107 s).
5. **A legenda não tem posição por trecho no edit.** O `#cap` é um só, posicionado por CSS. A troca por trecho ficou no `timeline.js`, com `setProperty(..., 'important')`, porque o `scene.css` do 001 já usava `!important`.
6. **O cache de palavras é por pasta e por trecho.** Copiei `parte1/build/cache` (259 MB). Só o trecho falado da caveira, com início novo, foi retranscrito: 196 s na etapa words, com a fila.
7. **A trilha derivada mede divergente de novo.** O `musicgen.py --from-track` deu 93,634 BPM, e a medição deu «187,25 BPM, bpm DIVERGE»: ele dobra o andamento. A virada concorda. A faixa original do 001 também está pendente, então a nova nasce pendente.

### Tempos (relógio)

| Etapa | Tempo |
| --- | --- |
| Leitura do BRIEF, da Skill, do edit e do `timeline.js` do 001 | ~15 min |
| `retime.py` (escrever e corrigir, 4 renders) | ~35 min no total, 16 s por render |
| Words (só a caveira nova, com a fila) | 196 s |
| Base (rodada 1 / correção dos quadros repetidos / rodada 2 a 1,3x) | 227 s / 107 s / 107 s |
| Prévias de 0 a 6 s (`--range`) | 56–95 s cada, 5 prévias |
| `preview.py` (probe de 1566 quadros) | 12–16 s |
| `check_cap_face.py` (vídeo inteiro) | ~1 min |
| Render final (overlay a compose) | 222 s (110 s de quadros, 109 s de compose) |
| `musicgen.py --from-track` / `music.py scan` / `music.py apply` | 15 s / 11 s / 6 s |
| `review.py --summary` | 197 s |

## O que melhoraria no ClipForge

Em ordem de ganho:

1. **Corrigir a rampa do `build.py`, que repete 1 quadro a cada 6.** Trocar o concat com `duration` em `ramp_plate` por uma sequência numerada (`-framerate fps -i f%05d.png`), como no `retime.py`, e acrescentar um teste que conte quadros repetidos na placa. Afeta a rampa da Pixel já entregue.
2. **Rampa que acelera e desacelera no `picture.speed`.** Aceitar `from > to` (ease-out: acelerado chegando a 1x no corte) e `from > 1`. Quando a média passa de 1x, escolher quadros da fonte nativa em vez de usar o `minterpolate`. Elimina o `retime.py` deste lote.
3. **Posição da legenda por trecho no edit.** Um campo `takes[].captionY` (ou `captions.y` por grupo de trechos) aplicado pelo `engine.js` e medido pelo `capfit`/probe. Evita o truque do `!important` inline no `timeline.js`.
4. **Conferência «legenda × rosto e pescoço» no `review.py`.** Usar o recorte quando a fonte tem `matte`, e a pele com limiar estrito nas tomadas com fundo; falhar quando a legenda cobre cabeça ou pescoço. Mais uma prancha com as caixas desenhadas. Teria pego o problema do 001 antes da entrega.
5. **Faixa de pele com limiar próprio por pessoa no `face.py`.** Medir o Cr do rosto no centro detectado e usar um limiar relativo, para que roupa creme e cabelo com luz não entrem como pele.
6. **Aviso de conflito entre «abaixo do pescoço» e área segura no `preview.py`.** Quando o pescoço medido fica abaixo de y 1248, dizer na hora que não há posição segura abaixo dele e sugerir o reenquadramento (`frame.scale`/`cropY`) que a cria. Teria poupado a rodada 3.
7. **Cache de palavras compartilhado entre pastas** (já pedido na nota da frente A). Aqui custou copiar 259 MB para reaproveitar 9 de 10 trechos.
8. **Medição de BPM da faixa derivada sem dobra.** No `musicgen.py`, comparar a medição também com 2x e 0,5x do andamento do gerador antes de acusar divergência.
