---
name: clipforge-vertical-ad
description: Edita anúncios verticais 9:16 de clientes da Lotus no padrão aprovado do IRISAC 003 (só a fala do apresentador, legenda de 1 a 3 palavras com palavra-chave em pílula, elementos de interface animados, glitch de marca, trilha gerada por código ou licenciada com abaixamento e tela final; variante orgânica e ganchos alternativos). Use quando o usuário pedir para editar, refazer ou montar um vídeo/anúncio vertical a partir de um bruto gravado com apresentador e roteiro; não use para cortes automáticos de candidatos do ClipForge, para publicar ou para usar música sem licença confirmada nem aprovação.
metadata:
  version: "1.2.0"
  contract: "clipforge.vertical-ad-edit/v2 (also reads v1)"
---

# Anúncio vertical no padrão Lotus

O fluxo foi validado no anúncio IRISAC "Quem responde no sábado?" (`examples/irisac-003/`). O usuário aprovou o resultado em 30/11/2026 e pediu que os próximos vídeos sigam o mesmo esquema. O vídeo inteiro é descrito por um `edit.json` e por um `timeline.js`. Os scripts geram base, áudio, legenda, UI e composição a partir deles, sem passar pelo banco do ClipForge.

Antes de começar, leia [references/style.md](references/style.md) (o padrão visual e sonoro) e [references/pitfalls.md](references/pitfalls.md) (erros que já custaram uma refação). Use [references/edit-json.md](references/edit-json.md) ao escrever o `edit.json` e [references/plan-template.md](references/plan-template.md) para o plano.

Para aplicar títulos na área segura, enquadramento vertical ou diferença de ganho entre voz e fundo em uma sequência já montada na área Edição, use a [Skill de edição editorial](../clipforge-editorial-editing/SKILL.md#aplique-acabamento-à-sequência). Aplique o acabamento à revisão da sequência e confira o recibo de prévia e exportação.

## Pré-requisitos

- **Python:** `.venv` do ClipForge (numpy e faster-whisper `medium`, já em cache).
- **FFmpeg e ffprobe:** precisam estar no PATH.
- **Navegador:** Chrome ou Edge instalado. Se estiverem em outro caminho, defina `CHROME_PATH`.
- **Renderizador:** uma vez por máquina, rode `npm install --prefix skills/clipforge-vertical-ad/renderer`. Ele instala o `puppeteer-core` fixado e não baixa navegador.
- **Kit de marca:** precisa existir em `brands/<marca>/` (`brand.json`, logos SVG, fonte com licença). Se não existir, crie a partir do manual da marca e confirme as cores com o usuário. Nunca use a paleta da Lotus no lugar da do cliente.

Trabalhe numa pasta em `artifacts/vertical-ad/<slug>/` (ignorada pelo Git). Rode os comandos a partir da raiz do repositório.

## Lote: vídeos em paralelo, uma transcrição por vez

Este é o método padrão para vários vídeos, aprovado pelo usuário no lote "Originais" de 01/12/2026: cinco vídeos ficaram prontos em cerca de 1h35.

- **Um agente por vídeo, todos ao mesmo tempo.** Todos seguem um `BRIEF.md` único, em `artifacts/vertical-ad/_lote-<nome>/`, com o mapa bruto → aba do roteiro → pasta de entrega. O prompt de cada agente aponta para esse BRIEF e exige esta Skill, com seus scripts e `Scenes.*`, e não um pipeline próprio.
- **Uma transcrição Whisper por vez na máquina.** Todo comando que carrega o Whisper passa por `scripts/whisper_lock.py`, uma fila em ordem de chegada:
  ```powershell
  & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/whisper_lock.py -- .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/speakers.py "<bruto>" --work artifacts/vertical-ad/<slug> ...
  ```
  - **Passam pela fila:** `speakers.py`, `takes.py`, `review.py` (a menos que use `--no-transcribe`) e `build.py` quando `--stages` inclui `words` ou é omitido.
  - **Build:** rode em duas chamadas. Passe `--stages words` pela fila do Whisper e execute `--stages overlay,base,audio,frames,compose` diretamente pelo `build.py`.
  - **Rodam livres:** `preview.py` e `music.py`.
  - **Enquanto espera:** adiante o plano, o `edit.json` e o `timeline.js`.
- **Um render por vez por usuário do sistema.** O próprio `build.py` entra na fila FIFO ao receber `base`, `frames` ou `compose`. Os agentes podem preparar outros vídeos enquanto esperam, e o render conserva dois workers de quadros por padrão. Use `scripts/render_lock.py` para ver quem está rodando e quem está na fila. Ao cancelar à força, finalize a árvore inteira para que nenhum FFmpeg órfão continue consumindo CPU.
- **Fila em `artifacts/vertical-ad/_whisper-lock/`.** Para trocar a pasta, use `--lock-dir` ou `CLIPFORGE_WHISPER_LOCK_DIR`. `--status` lista quem está rodando e quem espera.
- **Processo que morre** solta a vez sozinho. Já matar só o wrapper deixa o Whisper filho rodando fora da fila: pare a árvore inteira.
- **Transcrição que já começou fora da fila:** segure a vez por ela com `whisper_lock.py -- powershell -NoProfile -Command "Wait-Process -Id <pid>"`.

## Fluxo

1. **Material.** Localize o bruto, o roteiro e a referência visual. Se houver um projeto no ClipForge, use a transcrição dele só como pista: ela usa VAD e pode ter perdido a fala do apresentador.
   - **Gravação em várias tomadas curtas** (o zip do Drive com dezenas de MOV de poucos segundos): comece pelo `ingest.py`. Ele descompacta normalizando os nomes (pasta terminada em espaço quebra o `Expand-Archive`), faz o probe de cada tomada (tamanho já girado, fps, HDR), grava uma prancha de 6 quadros por tomada (`sheets/`) e transcreve todas numa carga só do Whisper, pela fila, com nível (dB) e altura (Hz) por palavra. Quando há duas vozes no mesmo nível (a cliente ao telefone e o apresentador), a altura separa (`voice: low|high`). Tomada sem palavra acima de −40 dB sai `speech: false`: o Whisper inventa texto em silêncio.
     ```powershell
     & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/ingest.py "<zip ou pasta>" --work artifacts/vertical-ad/<slug> --hotwords "<marca> <termos>"
     ```
   - **Compare o roteiro com o que foi gravado.** A equipe toma liberdades: falas trocadas, cenas novas, cenas do roteiro que não foram gravadas. O plano parte do material, não do roteiro, e as diferenças entram nas correções de premissa.
2. **Quem fala.** Rode o mapa de vozes. O apresentador usa lapela e fica perto de −20 dB; quem dita fora de quadro fica entre −32 e −48 dB. Só o apresentador entra no vídeo.
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/speakers.py "<bruto>" --work artifacts/vertical-ad/<slug> --hotwords "<marca> <termos>" --gaze
   ```
   - **Saída:** `speakers.json` (`clipforge.speaker-map` v1), lido também pelo app. Cada região de fala é transcrita isolada, sem VAD, e partida onde a voz muda de nível: numa passada única, o Whisper junta o ditado com a repetição do apresentador e pula a voz baixa logo depois da alta.
   - **Duas vozes só com folga:** o mapa separa (`split=true`) só quando o grupo baixo fica abaixo do piso (`--floor`, padrão −30 dB) e a pelo menos 6 dB do grupo alto (`--min-sep`). Senão, todas as palavras são do apresentador; um take curto de voz única não é mais partido ao meio.
   - **Duas vozes no mesmo nível: `--by pitch`.** Quando as duas vozes chegam perto do mesmo nível (esquete com voz ao telefone, dois atores de lapela), separe pela altura da voz: `--by pitch` mede o F0 mediano de cada palavra (`f0`, a mesma medida do `ingest.py`) e só separa quando os dois grupos ficam a pelo menos 1,35x (`--pitch-min-sep`). O apresentador é o grupo mais alto em nível (a lapela está nele), ou o que `--presenter low|high` indicar; palavra sem voz (sopro, chiado) fica com a palavra vozeada mais próxima. O padrão continua `--by level` e o `speakers.json` mantém o formato v1: `threshold` e `floorDb` seguem como evidência de nível, `split` e os rótulos vêm da altura, e os campos aditivos `by: "pitch"` e `pitch` dizem isso. O `takes.py` então usa só o piso, não o limiar de nível, para marcar voz baixa.
   - **Rosto:** `--face x,y` (pixels do quadro decodificado, já girado), `--edit <edit.json>` (converte o `frame.face` efetivo do trecho que cobre a janela, ou de `--take R1`; em v2, desfaz também a normalização para 1080 de largura) ou, sem os dois, uma detecção aproximada por cor de pele e movimento. Confira a detecção com `face.py "<bruto>" --preview face.png`.
   - **`--gaze`:** grava uma tira do rosto por frase (`gaze/p_NNNN.png`) e o movimento da boca por palavra (`mouthMotion`; 1,0 = parado como de costume). Fala alta com a boca parada, ou fala baixa com a boca mexendo, sai com `?` no log. O campo `gaze` fica `unknown`: não há detector de olhar, as tiras são para você olhar.
   - **Bruto longo:** `--start`/`--end` limitam a análise a uma janela; os tempos continuam os do bruto. Com `--gaze` numa janela longa, o rosto automático é localizado a cada ~30 s (`faceTrack`), porque o apresentador muda de posição na cadeira.
3. **Escolha dos trechos.** Para cada frase do roteiro, escolha uma fala do apresentador completa, olhando para a câmera e que termine em fim de frase. Confira palavras, bordas, margens e olhar:
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/takes.py "<bruto>" --work artifacts/vertical-ad/<slug> 59.5:64.5 82.3:86.2
   ```
   **B-roll sem fala** (escorregar na parede, palmas, tela inserida) entra como trecho com `"audio": "ambient"` (som do bruto no nível original) ou `"mute"`, sem `text`: não passa pelo Whisper nem pela legenda e não é nivelado a −20 LUFS ([edit-json.md](references/edit-json.md)).

   **Esquete de diálogo** (uma pessoa fora de quadro, ou a mesma pessoa em dois papéis): antes do primeiro render, mostre ao usuário a montagem no papel e espere o ok. Para cada fala, informe o tempo, de quem é a voz, quem aparece e fazendo o quê, e o momento do roteiro. A tabela sai pronta de `scripts/paperedit.py <edit.json> --work <build> --roles "IMG_0205=Cliente,IMG_0208=T.I."` (`paper-edit.md` e `.html` na pasta de trabalho: tempo no vídeo, imagem com corte, rampa ou congelamento, voz, fala ouvida no `words.json`, legenda e o aviso «fala ≠ legenda»); acrescente o que cada um faz e o momento do roteiro. Regras que vieram da Pixel de 07/12, que levou três rodadas de revisão:
   - a fala de quem não aparece, ou de quem aparece dublando, vai sobre quem escuta reagindo, com `takes[].picture`;
   - tomada em que o rosto olha para fora da câmera enquanto outra pessoa grava é bastidor e não entra;
   - cada plano novo entra no lugar do momento do roteiro que ele substitui, junto da fala;
   - de duas reações seguidas com a mesma função, fica a mais forte;
   - quando falta material para cobrir uma fala, use a rampa `picture.speed`, e não um quadro congelado, e mostre 2 ou 3 testes curtos do trecho antes do render completo (`build.py --range`, passo 7).

   Abra as tiras em `gaze/`. Elas são centradas no rosto de cada trecho (o mesmo `--face`; com `--edit`, o enquadramento do take que cobre o trecho; senão o rosto, ou o bloco do `faceTrack`, do `speakers.json` do mesmo bruto; senão a detecção automática no próprio trecho), com 10 quadros por linha. Sem `--threshold`, as palavras baixas são marcadas pelo limiar do `speakers.json` do mesmo bruto (pelo piso, quando `split=false`). Se o apresentador não gravou uma frase do roteiro, use a versão que ele falou e avise o usuário; nunca use o ditado. A legenda segue a fala real.
4. **Plano para aprovação.** Monte a tabela de [references/plan-template.md](references/plan-template.md) com tempo, fala, legenda, elemento visual, motivo, efeito sonoro e cor. Defina a variante (anúncio ou orgânico) e os destinos (Reels, anúncio da Meta, TikTok, Shorts), que decidem a tela final e as áreas seguras. **Ritmo:** um evento visual novo a cada ~1,5–3 s (corte, punch-in, B-roll ou elemento; troca de legenda não conta), só com informação nova; frase de impacto segura o plano; glitch só nas viradas reais (no máximo 2). Diga o que falta (trilha, fonte, dados) e **espere a aprovação do usuário antes de renderizar**.
5. **Trilha.** Ofereça até três faixas populares do Pixabay sem o selo "Content ID Registered" e deixe o usuário escolher. Pergunte antes de baixar. Guarde a faixa e uma nota de licença em `Clips\_trilhas\`. Sem licença confirmada, não há trilha. Se o usuário preferir pôr a música depois, no app de publicação, omita `music` no `edit.json`: o vídeo sai só com voz e efeitos.
   - **Trilha gerada por código (padrão da agência desde 02/12/2026).** `scripts/musicgen.py` sintetiza a faixa só com numpy, sem samples nem material de terceiros, e por isso ela pode ser usada sem risco de licença no Instagram, Facebook, TikTok, YouTube e em anúncios. Escolha o clima pelo cliente: `tech-pulse` (corporativo/eletrônico animado, menor, ~122 BPM), `calm-tech` (suave, maior com sétimas, ~96 BPM) ou `punchy` (energético para marca de consumo, ~128 BPM). A estrutura é introdução, subida, virada em `--drop-at`, groove e cadência que termina no fim do compasso, sem fade. Ela deixa a região de 1 a 4 kHz livre para a voz. A mesma `--seed` gera sempre a mesma faixa; troque a seed para ter outra variação.
     ```powershell
     # sob medida para o vídeo: duração = total do edit, virada na palavra da marca
     & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/musicgen.py --mood tech-pulse --edit <edit.json> --work artifacts/vertical-ad/<slug>/build --drop-on "R1:IRISAC" --seed 1 --register
     # ou genérica: --duration 30 --drop-at 5 (de 20 a 30 s: a cadência começa em outroAt, para a emenda de ending)
     & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/musicgen.py --mood punchy --duration 30 --drop-at 5 --seed 2 --register
     ```
     - **Registro.** `--register` grava `<id>.wav` (48 kHz, estéreo, 24 bits) e `<id> - licença.txt` em `Clips\_trilhas\` e adiciona a faixa ao catálogo. Ele nunca sobrescreve: se o arquivo existe, sai com código 2. A nota registra a origem ("gerada por código (ClipForge musicgen), uso livre em todas as plataformas e anúncios"), as plataformas, os parâmetros, a seed, o BPM, a virada e o início da cadência (`outroAt`). Para ajustar a faixa ao vídeo, o BPM pedido pode variar até 15%. Se a virada ficar muito perto do fim, a cadência vira um compasso de 2 tempos.
     - **Ouvir e aprovar antes de entregar.** Toda faixa gerada nasce com `Aprovação: pendente` na nota e `approved: false` no catálogo. Mande a faixa ou um `music.py apply` de escuta para o usuário e **só use numa entrega depois que ele ouvir e aprovar**. Depois, troque a linha da nota por quem aprovou e quando e rode `music.py scan`. O `apply` avisa quando a faixa gerada ainda está pendente.
     - **Reajuste: a faixa aprovada acompanha a edição.** Quando o corte muda de duração, gere a mesma faixa de novo com `--from-track <id>` (ou o WAV) e a nova duração: mood, BPM, tom, escala e seed vêm da nota da original, e só a duração e a virada mudam (`--duration S [--drop-at S]`, sem `--drop-at` fica a virada da original; ou `--edit/--work [--drop-on]`). A nota nova ganha `Derivada de: <id>` (campo `derivedFrom` no catálogo). Se a original estava aprovada e o andamento reajustado mudou no máximo 3%, a aprovação é herdada: `Aprovação: herdada de <id>, mesmos parâmetros, só a duração mudou`. Se o andamento mudou mais, a nota fica pendente e o script sugere as viradas que mantêm o BPM exato (compassos inteiros até o fim). Com o id ocupado, ganha `-2`, `-3`...; nada é sobrescrito, e `Clips\_trilhas` só recebe arquivos novos.
       ```powershell
       & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/musicgen.py --from-track musicgen-tech-pulse-127bpm-a-minor-s7-24s-v004 --edit <edit.json> --work artifacts/vertical-ad/<slug>/build --register
       ```
   - **Catálogo.** Depois de guardar faixa e nota, rode `music.py scan`. Ele mede duração, BPM e virada (`dropAt`) de cada faixa e atualiza `Clips\_trilhas\catalogo.json` (`clipforge.track-catalog` v1), sem tocar em faixas e notas. Faixa sem nota fica com `licenseNote: null` e não pode ser aplicada. BPM e virada são medidos, não ouvidos: confirme a virada no vídeo. Campos aditivos (o v1 continua válido): `origin` (`generated` ou `licensed`; `null` sem nota), `platforms` (da linha `Plataformas:` da nota), `approved` (da linha `Aprovação:`) e, nas faixas geradas, `outroAt` e, no reajuste, `derivedFrom` (da linha `Derivada de:`). Nas faixas geradas, BPM, virada e `outroAt` vêm exatos da nota, e a medição só aparece no log.
   - **Trilha depois, sem refazer o vídeo.** Para pôr ou trocar a trilha de um vídeo já renderizado, use `music.py apply`. Ele monta `music.wav` com a virada na âncora (padrão: `music.dropOn` do edit ou o início do último trecho), refaz a mixagem com os parâmetros de `mix` e remuxa o vídeo com `-c:v copy` (de `stems/video.mp4` ou, em workspaces antigos, do MP4 entregue). Leva segundos e não sobrescreve nada:
     ```powershell
     & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/music.py apply <edit.json> --work artifacts/vertical-ad/<slug>/build --track <id> --output "Clips\<Projeto>\NNN - Título (trilha).mp4"
     ```
6. **`edit.json` e `timeline.js`.** Copie `examples/irisac-003/` e ajuste:
   - **brutos:** com mais de um bruto, use a v2 (`sources` + `source` por trecho, tempos de cada bruto; não concatene) e, se o apresentador muda de lado entre brutos, `frame` por trecho. Em v2 cada bruto é normalizado para 1080 px de largura no fps de saída antes do `frame` (um 4K60 usa a mesma escala de um 1080p). Para converter um edit v1: `scripts/migrate_edit.py IN.json OUT.json`. Detalhes em [references/edit-json.md](references/edit-json.md);
   - **trechos:** com o texto verificado, `|` para quebrar a legenda e `*` para marcar a palavra-chave;
   - **zoom por trecho**, **virada da trilha** e **efeitos sonoros** ancorados em palavras;
   - **`CONTENT`:** os textos fictícios da interface;
   - **coreografia:** os momentos, ancorados com `word('R1','recado')`.
   - **variante, destinos e ganchos:** `variant` (`ad` ou `organic`: tela final de 1,5–2,5 s ou `"endCard": "none"` para loop), `destinations` (áreas seguras) e, para Trial Reels ou teste de anúncio, `hooks[]` com 2 ou 3 aberturas sobre o mesmo miolo (outro título, outros trechos de abertura com os mesmos ids, outra introdução). Cada gancho vira uma entrega `<output> - <id>.mp4`. Detalhes e exemplo em [references/edit-json.md](references/edit-json.md#ganchos-hooks);
   - **cor e som pelo `edit.json`:** em uma edição nova, comece com `"grade": "neutral"`. Ajuste exposição e balanço de branco antes de contraste, saturação ou look. `grade` aceita um objeto com `exposure`, `temperature`, `tint`, `contrast`, `saturation` e `vignette` depois do preset. Preserve o grade de uma entrega histórica ao alterar só o áudio ou o texto. O nível da trilha é `mix.musicDb` (padrão −11, ~19–21 dB sob a voz; omita o campo em vídeos novos).
   - **Prévia de cor antes do render:** rode `color_preview.py <edit.json> --work <work>` e abra `review/color-preview.png`. Cada linha mostra o mesmo quadro da tomada, com o perfil neutro à esquerda e o grade do edit à direita. As medidas estão em `review/color-preview.json`. Use `--take R1` para iterar só no trecho desejado ou `--hook <id>` para a variante. Confira exposição e clipping no rosto e escolha uma referência realmente neutra antes de corrigir a dominante. Compare de novo após ajustar o grade. A prévia usa somente o FFmpeg e não exige transcrição nem MP4 final.
   - **cenas de interface:** antes de escrever DOM à mão, use a biblioteca `Scenes.*` (planta, esteira, fluxograma, termômetro, explorador de arquivos, chat, checklist, card de serviço, card de pendências e chip), alimentada pelo `CONTENT`. O catálogo, os marcos e onde pôr cada cena estão em [references/scenes.md](references/scenes.md); o exemplo é `examples/scenes-demo/`. DOM próprio do vídeo vai em `scene.html`/`scene.css` (`overlay.html`/`overlay.css` no `edit.json`), não no template.
7. **Build.**
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/build.py <edit.json> --work artifacts/vertical-ad/<slug>
   ```
   Etapas: `words`, `overlay`, `base`, `audio`, `frames` e `compose`. Para refazer só a camada visual com as palavras já preparadas, use `--stages overlay,frames,compose` depois de editar o `timeline.js`. A saída nunca é sobrescrita sem `--overwrite`. `--output` e `--cover-output` trocam o destino do MP4 e da capa sem editar o `edit.json` (por exemplo, para renderizar uma regressão em `artifacts/vertical-ad/_regressao/`). O `compose` grava também `stems/video.mp4` (vídeo sem áudio) e `stems/stems.json`; o MP4 entregue é só o remux desse vídeo com `mix.wav`. Cores por vídeo (`colors`) e cena própria (`overlay.html`/`overlay.css`) estão em [references/edit-json.md](references/edit-json.md). O `frames` grava também `rects.json` (caixa de cada elemento por quadro, para áreas seguras e ritmo) e `frames-sigs.json`.

   **Ganchos.** Com `hooks[]`, o build gera a versão principal e depois cada gancho em `<work>/hooks/<id>/`; `--hook main,<id>` escolhe as versões. O gancho reaproveita o cache de Whisper e de placas (`<work>/cache/`) e copia os quadros de interface idênticos aos da principal, então um gancho que só troca o título re-renderiza só a abertura. Rode a principal primeiro. Na fila do Whisper, o gancho só transcreve os trechos novos.

   **Revisões incrementais.** Use o mesmo `--work` com um MP4 numerado novo. O build verifica as entradas e arquivos produzidos antes de reaproveitar a base, o mix, a interface ou a imagem final. Mexer só no grade preserva áudio e interface válidos. Mexer só na abertura do `timeline.js` preserva base, áudio e palavras, mas volta a renderizar a interface da versão modificada. Se a imagem ficar igual, o novo MP4 é gerado por remux. Sem `--blocks`, a base e a imagem final são codificadas inteiras quando mudam. O terminal mostra o reaproveitamento e os segundos por etapa. Use uma pasta `--work` nova para comparar com um build sem cache. A interface volta a renderizar se a página carregar recursos fora da pasta `overlay/`.

   **Blocos (`--blocks`).** Para corrigir legenda, enquadramento ou placa de uma tomada sem recodificar o vídeo inteiro, rode as etapas `base` e `compose` com `--blocks` (ou defina `CLIPFORGE_VERTICAL_AD_BLOCKS=1` na máquina; `--no-blocks` desliga). A linha do tempo é cortada em blocos: abertura, cada tomada (dividida a cada 4 s) e tela final. Cada bloco é codificado à parte e guardado em `<work>/cache/blocks/`, com uma chave do que ele usa: placa, quadros de interface, glitch e codificador. A base e o `stems/video.mp4` são montados por cópia dos blocos, sem nova codificação. Só os blocos alterados são recodificados; os outros saem idênticos, quadro a quadro, aos da exportação anterior. Um corte que desloca animações presas ao tempo absoluto também recodifica os blocos seguintes. O log lista os blocos reaproveitados e os recodificados, com os tempos. Numa cópia do AtomX «cabo da mesa» (34 s), mudar a interface de uma tomada recompôs a imagem final em 28 s, contra 149 a 224 s da codificação única. O MP4 por blocos tem qualidade equivalente, mas bytes diferentes da codificação única. Por isso, o modo é opcional e uma entrega aprovada refeita sem `--blocks` sai igual. Se a base não foi montada por blocos, o `compose --blocks` avisa e usa a codificação única. A pasta `cache/blocks/` só cresce; apague-a para liberar espaço.

   **Gravação segura.** Placas, blocos, `base.mp4`, `ov/`, `rects.json` e as saídas são gravados com nome temporário e só entram no lugar no fim. Blocos, base, quadros de interface e vídeos têm antes a contagem de quadros conferida. Um build interrompido mantém os arquivos da versão anterior. Uma placa mais curta que a tomada para o build antes de trocar a `base.mp4`.

   **Prévia antes do render completo.** Depois de `--stages words,overlay` (e, se possível, `base`), confira ~12 quadros-chave em vez de renderizar os ~800 quadros:
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/preview.py <edit.json> --work artifacts/vertical-ad/<slug> [--frames 12,40,95 | --sample 12]
   ```
   Ele renderiza só esses quadros numa única sessão do navegador (`renderer/frames.js --list`), compõe sobre `base.mp4` com o mesmo glitch do `compose` (sem `base.mp4`, usa fundo cinza e avisa) e grava `review/preview.png` (áreas cobertas de cada destino do edit em vermelho, mais escuro onde mais plataformas cobrem; colunas de ações em amarelo; faixa de legenda em ciano, centrada em y 1180; rótulo com quadro, tempo e motivo) e `review/preview.json`. As áreas seguras são conferidas em **todos** os quadros, com os mesmos `rects.json` e a mesma regra do `review.py` (0,2 s ou mais), e não só nos quadros da prancha: na Pixel de 07/12, a prancha mostrou uma legenda saindo +9 px e o review do render, cinco, até +86 px, porque no início de cada trecho a legenda tem só a primeira palavra. O terminal e o `preview.json` (`safeZones`) listam o que sai da área segura e, para legenda, a quebra sugerida (medida na própria página por `renderer/capfit.js`). Para aplicar sem editar os textos, use `"captions": {"fitSafe": true}` ([edit-json.md](references/edit-json.md)). `--destinations reels,tiktok` troca os destinos; `--hook <id>` mostra um gancho. Os quadros padrão são a capa, o início de cada trecho, o meio de cada glitch, a tela final, o último quadro e momentos ancorados com `word(...)` no `timeline.js`. Leva cerca de 30 s a 1 min. Itere no `timeline.js` com `--stages overlay` + prévia e só rode `frames,compose` quando a prancha estiver certa.

   **Prévia de um trecho em vídeo (`--range`).** Para decidir abertura, câmera lenta, congelado ou transição, renderize só o intervalo, com as placas reais (inclusive `picture` com `freeze` ou rampa), a interface, as legendas e o áudio mixado:
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/build.py <edit.json> --work artifacts/vertical-ad/<slug> --range 0:5 --stages overlay,base,audio,frames,compose
   ```
   - **Intervalo:** segundos da saída (`0:5`, `2.5:7`) ou âncoras (`R1:R2+1.0`, `R1:máquina..end`). Use `..` quando uma âncora com palavra deixar o `:` ambíguo. O intervalo é arredondado ao quadro e cortado no fim do vídeo.
   - **Saída:** `<work>/preview/range-<a>-<b>.mp4` (segundos com 2 casas). Uma prévia do mesmo intervalo é substituída. Nunca grava o `output` do edit, nem `base.mp4`, `ov/`, `stems/` ou os recibos do build completo; `--output` e `--cover-output` são recusados. Com ganchos, escolha uma versão com `--hook`.
   - **Caches:** `words`, `overlay` e `audio` rodam como no build (o mix é medido no vídeo inteiro, então o trecho toca no nível da entrega). Só as placas dos trechos tocados são feitas, pelo cache de placas. A interface vem do render completo quando o recibo dele ainda vale; senão, só os quadros do intervalo são renderizados. Na Pixel de 07/12, os 5 s da abertura com a rampa saíram em 20 s, contra 5 a 6 min do render completo, com os quadros da rampa idênticos aos da entrega.
   - **Fila:** com `words` nas etapas, passe pela fila do Whisper como no build; sem `words`, as palavras vêm do `timing.js` já gerado.
   - Para comparar 2 ou 3 opções, salve cada edit numa pasta própria ou renomeie a prévia antes de gerar a seguinte.
8. **Revisão como espectador.** Comece pelo resumo de QC: uma tabela curta em vez de abrir quadros e formas de onda (o log completo vai para `review/review.log`):
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/review.py <edit.json> --work artifacts/vertical-ad/<slug> --summary [--hook <id>]
   ```
   O resumo traz: LUFS integrado e pico real da entrega (problema fora de −14 LUFS / −1,5 dBTP), **distância da trilha sob a voz** enquanto a voz fala (aviso abaixo de 18 dB; corrija em `mix.musicDb`), **cor por trecho** medida em `base.mp4` (luma, % de pretos e brancos estourados, saturação e **branco** R−G/B−G das áreas claras; aviso único quando o branco do vídeo tem dominante, com a direção e o campo de `grade` que corrige, e aviso no trecho que destoa da mediana; corrija com `grade`), **áreas seguras** de cada destino (legenda, card, CTA e texto da tela final por 0,2 s ou mais dentro de uma área coberta), **ritmo** (entradas de interface a menos de 1,2 s em média ou mais de 4 s sem evento visual antes da tela final), número de glitches (aviso acima de 2), problemas e fila de escuta. Os mesmos dados ficam em `review/review.json` (`audio`, `color`, `safeZones`, `rhythm`, `style`). Avisos não bloqueiam: decida, corrija no `edit.json`/`timeline.js` ou explique na entrega. Para a comparação com a referência:
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/review.py <edit.json> --work artifacts/vertical-ad/<slug> --reference "<referência.mp4>" --compare 2.5:7.0,16.0:12.0
   ```
   Abra `review/sheet.png` (áreas cobertas dos destinos em vermelho) só quando o resumo apontar algo visual, `review/cuts.png` (viradas de cabeça e saltos nos cortes) e `review/compare.png`. O `review.py` retranscreve cada trecho isolado de `voice.wav` e compara com o texto aprovado dele: trecho com similaridade abaixo de 0,8 é problema automático. Também são problemas automáticos quadro preto inesperado e overlay fora de sincronia com a base (quadro repetido, pulado ou atrasado). Elisões conhecidas (pra/para, "usa assim"/"usa sim", artigo ou preposição curta a mais ou a menos) não são problema. Elas vão, com as outras divergências de legenda, o ditado a menos de 0,25 s de um corte no bruto e a capa em animação (aviso não bloqueante), para a fila de escuta `review/listen.json` (`clipforge.listening-queue` v1). Ouça cada item pendente; as decisões ficam em `review/listen-decisions.json`, que o app grava, e marcam os itens como resolvidos na próxima revisão. A composição só é checada se `base.mp4` e `ov/` estiverem na pasta de trabalho. `--no-transcribe` pula o Whisper. Itere até a revisão passar. Para conferir quadros isolados, use `preview.py --frames N,M` (substitui o antigo `renderer/frames.js --from N --to N`).
9. **Capa.** Escolha o quadro numa prancha (`cover_frames.py`, que já converte HDR com libplacebo bt.2446a) e componha a capa com `covers/cover.js` e um `capa.json` na pasta do vídeo: rosto de boca fechada olhando para a câmera, plano médio nítido, título de até 5 palavras com pílula, só cores do kit, degradê neutro.
   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/cover_frames.py "<bruto>" --out <pasta>/capa/work --from 1.0 --to 3.2 --count 12
   & .venv\Scripts\python.exe skills/clipforge-vertical-ad/scripts/cover_frames.py "<bruto>" --out <pasta>/capa/work --pick 2.58
   node skills/clipforge-vertical-ad/covers/cover.js <pasta>/capa/capa.json --guias
   ```
   O `capa.json` aceita `brand`, `image` (o quadro do `--pick`) ou `base` + `at`, `face` [x, y] nos pixels da imagem, `zoom` (1,5), `offset`, `logo`, `logoH`, `kicker`, `lines` (`*palavra*` vira pílula), `out` e `outAbs`. Exemplo: `artifacts/vertical-ad/pixel-mesmo-problema/capa/capa.json`. Nada é sobrescrito.
10. **Entrega.** Gere um MP4 com número novo em `Clips\<Projeto>\` (`NNN - Título.mp4`) e a capa, sem sobrescrever nada; com ganchos, uma entrega por gancho (`NNN - Título - <id>.mp4`). Escreva uma nota curta com o que funcionou e o que deveria virar recurso do ClipForge. Relate os testes feitos e o que não foi verificado (por exemplo: áudio medido, não ouvido).

## Limites

- Não publique, não envie e não impulsione nada. A aprovação do vídeo não autoriza publicação.
- Não apague, mova ou sobrescreva arquivos em `data/`, `Clips/`, `videos/` ou `pacotes/`. As entregas usam nomes novos.
- Não faça commit sem pedido explícito.
- Dados da interface são sempre fictícios e identificados ("Simulação · dados fictícios").
- Use só o logo, as cores e a fonte do manual do cliente. Use só música com licença confirmada pelo usuário ou gerada por `musicgen.py` e aprovada pelo usuário depois de ouvir. Os efeitos sonoros são sintetizados por `sfx.py`.
- O fluxo roda fora do ClipForge. Ele não grava no SQLite nem altera transcrições ou revisões do app.
