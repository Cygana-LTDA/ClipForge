# Notas do fluxo: Shiva Labs «Desbloqueando um Switch», Parte 2 (09/12/2026)

- **Pedido do Leon (09/12):** editar a Parte 2, a conclusão do desbloqueio (Parte 1 em `artifacts/vertical-ad/shiva-switch/`). Primeiro, análise e plano. Depois da aprovação: tirar o que é arriscado e acelerar o «um minuto de tela preta» em que o console demora a ligar.
- **Brutos:** `Clips/Originais/Shiva/Shiva - Desbloqueio Switch Part 2/`:
  - `IMG_0326.MOV`: 2:08, 1080×1920 a 30 qps, HLG. Bidu de frente, depois câmera na mão com o console;
  - `IMG_0327.MOV`: 3,8 s, o CTA do Bidu.
- **Entregas** (em `Clips/Prontos/Shiva/Shiva Labs - Desbloqueando um Switch - Parte 2/`):
  - `001 - Desbloqueando um Switch - Parte 2.mp4` (25,2 s);
  - `002 - …` (25,2 s): a 001 com o selo «✓ Desbloqueado» na abertura, a versão indicada.
  - Saíram com a trilha `musicgen-tech-pulse-123bpm-a-minor-s1-25s`, reajuste da faixa da Parte 1 com a aprovação herdada.
  - Sem capa desenhada.
- **Pasta de trabalho:** `artifacts/vertical-ad/shiva-switch-p2/`, com `PLANO.md`, `edit.json`, `timeline.js`, `scene.html`, `scene.css`, as pranchas em `sheets/` e as prévias em `review/`.
- **Etapas (relógio):**
  - análise, transcrição e plano: 11:39 às 11:46;
  - espera da aprovação do Leon;
  - medição dos cortes e montagem: 12:40 às 12:53;
  - render 001 e revisão: 12:54 às 12:57;
  - 002: 12:58 às 13:01.

## O que foi feito

1. **Análise.**
   - Pranchas de quadros com tonemap: 1 quadro a cada 4 s do bruto inteiro, 1 por segundo nos trechos-chave e quadros com grade de 100 px para medir posições.
   - `speakers.py` nos dois brutos e `takes.py` nos trechos falados.
2. **Fica de fora (decisão do Leon, 09/12).** O bruto mostra pirataria de forma explícita:
   - a fala «Atmosphere, que é o sistema craqueado»;
   - as telas de dois packs de terceiros, com marca própria;
   - «isso não é incentivo à pirataria… mas se quiserem fazer»;
   - uma loja com dezenas de capas de jogos comerciais e a fala «biblioteca enorme de jogo… de graça».
   O que sobrou: abertura do Bidu, entrega do console, espera, dual boot (só «original e online»), tela de bloqueio do sistema e CTA.
3. **Espera de ~1 min acelerada com cronômetro.**
   - O console é entregue em 10,55 s do bruto, e a tela de bloqueio aparece em 71,4 s.
   - A1 (10,55–19,0) e A2 (25,25–34,6) vão em rampa de 4x a 3,5x.
   - Entre os dois, a fala do dual boot (R2, áudio de 36,35–42,6) entra em 1x sobre a tela preta de 19,0–25,25, por `takes[].picture`. Assim o menu do pack nunca aparece.
   - Um cronômetro no topo mostra o tempo real do bruto (0:00 → 0:24 «ligando · 4x», «ligando» em 1x) e, na tela de bloqueio, «1:00 · ligou ✓».
4. **Card «Dual boot»** reto, dentro da área segura (x 120–780, y 740–1130), sobre a tela preta, com «Sistema original · online» aceso na palavra «original».
5. **Marca no CTA.** O logotipo todo vermelho da Shiva Labs, com «Cuidado dos deuses», entra em «chama a gente». O card cobre o console que o Bidu levanta, com a marca do fabricante.
6. **Legenda.**
   - R1 e C: y 1180, no peito, conferido nos quadros.
   - R2: y 1200, abaixo do card. Em y 690 ficava sobre a parede clara, com pouco contraste.
7. **Revisão (`review.py --summary`):**
   - −14,1 LUFS, pico −1,4 dBTP, trilha 22,8 dB sob a voz, voz 1,00;
   - nenhuma saída de área segura e nenhuma pendência de escuta;
   - 7 avisos na 001, 8 na 002 (o oitavo diz que a voz não foi retranscrita): o falso positivo de legenda × rosto (ver abaixo), o ritmo da abertura (5,5 s sem evento na 002, 7,7 s na 001) e a cor por trecho (o Bidu de camiseta preta contra a câmera sobre o piso branco).

## Dificuldades

1. **Não há como esconder parte do quadro.** A Skill não tem desfoque nem tarja por região.
   - A primeira tentativa foi um card girado 19° sobre a tela do console. Como o console se mexe na mão, a prévia mostrou os ícones do pack escapando por cima do card (17,7 s e 19,2 s).
   - A solução foi reordenar: a voz do dual boot passou para cima da tela preta. Funcionou porque havia 6 s de tela preta sobrando, mas nem sempre vai haver.
   - Custou ~10 min e uma base refeita (110 s).
2. **A rampa vai só até 4x e exige `from` ≠ `to`.** A espera de 24 s ainda daria 6 s de tela preta a 4x. Foi preciso partir em dois trechos com salto de tempo e usar 4 → 3,5 só para satisfazer a validação. Ao acelerar, cada quadro de saída usa o quadro nativo, sem interpolação, então o teto de 4x não tem motivo técnico.
3. **O cronômetro reconstrói à mão a relação entre o tempo da saída e o do bruto.** O `timeline.js` tem uma tabela `SEG`, com início e fim de cada trecho no bruto, e interpola em linha reta, embora a rampa seja curva. O `TIMING` não expõe o tempo do bruto por quadro.
4. **Pranchas do bruto feitas à mão.**
   - O `ingest.py` só faz pranchas para o zip de tomadas curtas. Para um bruto longo, foi `ffmpeg` com a cadeia de tonemap copiada, `drawtext` e `drawgrid`.
   - No Windows, o `drawtext` sem `fontfile` falha com «Fontconfig error» e a prancha sai sem nada.
   - Esse `ffmpeg` não aceita mais `-vsync`; use `-fps_mode`.
5. **Falso positivo de legenda × rosto.** O `capface.py` acusou «sobre o rosto (207 px)» em todo o R1 e «rosto e pescoço» no R2, que é só console e mãos. Ele tomou as mãos pelo rosto. Nos quadros, a legenda está no peito. Não há como marcar o aviso como conferido, então ele volta em toda revisão.
6. **O logotipo todo vermelho não chega ao overlay.** O `stage_overlay` copia só `logos.vertical`, que no kit da Shiva é a versão clara. Desde 07/12, a regra é o logotipo todo vermelho em fundo escuro. O SVG vermelho foi embutido no `scene.html`.
7. **`takes.py` com janelas que se sobrepõem dá tempos diferentes para a mesma palavra.** «vou» saiu em 8,65 s numa janela e em 8,40 s («Eu vou») na outra. A solução foi juntar R1 num trecho só (1,95–10,55).
8. **Rótulo da revisão.** Com `build.py --output 002…`, o `review.py --summary` ainda escreve «QC 001 - …» no cabeçalho, porque lê o `output` do edit.
9. **Ruído no PowerShell.** O `whisper_lock.py` escreve no stderr, e o PowerShell 5.1 transforma cada linha em `NativeCommandError` vermelho, o que parece erro sem ser.
10. **Transcrição de um bruto com conversa fora de quadro.** O `speakers.py` levou 245 s para 128 s de bruto. Metade era conversa da equipe ao fundo, com alucinações («Somália», «pirata IEM 20»). Separou bem o apresentador (−24,8 dB) da voz de fora (−36,6 dB).

### Tempos

| Etapa | Tempo |
| --- | --- |
| Pranchas do bruto (5 pranchas, `ffmpeg`) | ~2 min, contando a refeita por causa da fonte |
| `speakers.py` IMG_0326 / IMG_0327 (com a fila) | 245 s / ~20 s |
| `takes.py` (3 janelas + 1) | 49 s + 16 s |
| `build.py` words, overlay, base (1ª / após reordenar) | 190 s / 110 s |
| `preview.py` | 22,6 s / 14,5 s |
| `musicgen.py --from-track` | ~10 s |
| Render 001 (overlay a compose) | 141 s (48 s de quadros, 86 s de compose) |
| Render 002 (só a interface) | 140 s |
| `review.py --summary` | 90 s |

## O que melhoraria no ClipForge

Em ordem de ganho:

1. **Tarja ou desfoque por região, com quadros-chave.** Por exemplo: `takes[].redact: [{"at": 0.0, "box": [x, y, w, h]}, {"at": 1.5, "box": [...]}], "mode": "blur" | "fill"`. As caixas seriam interpoladas no tempo do trecho e aplicadas na placa, antes do overlay. A prévia desenharia as caixas. Serve para tela de terceiros, marcas, dados de clientes no painel e placas de carro.
2. **Aceleração livre na rampa.** Aceitar `speed` constante (`"speed": 8`) e `from`/`to` acima de 4 quando a rampa nunca fica abaixo de 1x, que já usa só quadros nativos. Acabam o salto de tempo e o 4 → 3,5.
3. **Tempo do bruto no `TIMING`.** Exportar por trecho a curva da imagem (`TIMING.takes[i].picture = {source, start, end, speed}`) e um auxiliar `srcTime(t)` no `engine.js`. Cronômetros, contadores e etiquetas de etapa ficam exatos sem tabela à mão.
4. **`sheet.py` para brutos longos.** Recebe `<bruto> [--every 4] [--range a:b] [--grid 100] [--width 270]`, usa o tonemap do build, põe o tempo em cada quadro com a fonte do kit (sem fontconfig) e grava em `<work>/sheets/`. É o primeiro passo de toda análise de POV ou processo.
5. **Logotipo por vídeo.** Copiar todos os logotipos do kit para o overlay (`logo-vertical-red.svg`, `logo-vertical-color.svg`) e aceitar `"logo": "red"` no edit. Melhor ainda: tornar o todo vermelho o padrão em fundo escuro, como pede a decisão de 07/12.
6. **Legenda × rosto: confirmar e calar.** Aceitar `takes[].caption.faceChecked: true`, que registra no `review.json` quem conferiu e quando, e não testar como rosto as manchas de pele abaixo do `frame.face` informado, que costumam ser as mãos.
7. **Cabeçalho da revisão com o arquivo certo.** O `review.py` deve ler o último MP4 gravado pelo build (o recibo do `compose`), não o `output` do edit.
8. **Checagem de conteúdo arriscado no plano.** Acrescentar ao passo 1 da Skill uma lista do que conferir no bruto: telas de terceiros, pirataria ou contorno de proteção, marcas em destaque, dados de clientes e palavrões. O plano deve listar o que fica de fora e por quê.
9. **Logs no PowerShell.** O `whisper_lock.py` e o `render_lock.py` devem escrever o andamento no stdout, ou a Skill deve documentar o `*> arquivo.log`.

## O que facilitaria na gravação

- **Esperas longas:** deixar a câmera parada no console e avisar em voz alta quando ligar. A edição acelera e marca o tempo; não precisa narrar a espera.
- **Explicações técnicas:** o Bidu de frente para a câmera, ou a tela do **sistema original**, não a de terceiros. Uma tomada de 3 s do sistema original online daria a prova do «dual boot» sem esconder nada.
- **Sem telas de jogos, lojas ou packs de terceiros, e sem falas sobre pirataria**, nem como piada: tudo isso sai na edição e leva junto o material em volta.
- **Console na mão:** segurar firme e um pouco mais alto no quadro, para que card e legenda fiquem sobre ele dentro da área segura (y 288–1248).
- **CTA:** gravar com o console de frente (tela ligada), não de costas com a marca do fabricante.

## Pendências

- Capa desenhada: Bidu de boca fechada olhando para a câmera e a pílula «Parte 2: ligou?».
- Confirmar com o Laboratório que a Shiva oferece o desbloqueio como serviço. O CTA «chama a gente» é oferta direta.
- O Leon assiste com som antes de publicar. A trilha herdou a aprovação da Parte 1, mas é um reajuste.
- Na tela de bloqueio (19,5–21,5 s), o bloco «Em destaque» do sistema mostra uma miniatura pequena de notícia de jogo. Ficou como está.
