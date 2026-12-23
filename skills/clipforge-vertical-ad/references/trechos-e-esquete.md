# Passo 3: escolha dos trechos e esquete

Detalhe do passo 3 do [SKILL.md](../SKILL.md#fluxo): `takes.py`, limites pela energia da voz (`bounds.py`), B-roll sem fala, esquete de diálogo com montagem no papel (`paperedit.py`), as regras que vieram da Pixel e as tiras de olhar.

**Escolha dos trechos.** Para cada frase do roteiro, escolha uma fala do apresentador completa, olhando para a câmera e que termine em fim de frase. Confira palavras, bordas, margens e olhar:
```powershell
& .venv\Scripts\python.exe verticalad/scripts/material/takes.py "<bruto>" --work artifacts/vertical-ad/<slug> 59.5:64.5 82.3:86.2
```
O `takes.py` transcreve cada trecho com 0,5 s do áudio real antes dele, descarta as palavras desse contexto e começa a primeira palavra onde a voz começa (`startShiftMs` diz quanto andou). Um trecho que corta uma palavra ao meio mostra a palavra se mais da metade estiver dentro.

**Limites pela energia da voz.** Com o `edit.json` montado e as palavras em cache (etapa `words` ou `ingest.py`), `verticalad/scripts/material/bounds.py <edit.json> --work <build>` sugere o `start`/`end` de cada trecho pela energia da voz em volta das palavras (as bordas do Whisper adiantam o início e esticam o fim), aponta pausas de 0,8 s ou mais onde o trecho pode virar dois e, onde a fala emenda sem pausa, o ponto de corte (vale de energia ou início da fricativa, 3–8 kHz). `--cut R2:imagens` pede o corte depois de uma palavra. Roda fora da fila do Whisper, grava `review/bounds.json` e não muda o edit: ouça e copie os números.

**B-roll sem fala** (escorregar na parede, palmas, tela inserida) entra como trecho com `"audio": "ambient"` (som do bruto no nível original) ou `"mute"` (trecho de fala sem som nenhum para o build com «o take R1 não tem som»), sem `text`: não passa pelo Whisper nem pela legenda e não é nivelado a −20 LUFS ([edit-json.md](edit-json.md)).

**Esquete de diálogo** (uma pessoa fora de quadro, ou a mesma pessoa em dois papéis): antes do primeiro render, mostre ao usuário a montagem no papel e espere o ok. Para cada fala, informe o tempo, de quem é a voz, quem aparece e fazendo o quê, e o momento do roteiro. A montagem sai pronta de `verticalad/scripts/material/paperedit.py <edit.json> --work <build> --roles "IMG_0205=Cliente,IMG_0208=T.I."`, sem render nenhum: os quadros vêm dos brutos.
- **Saída na pasta de trabalho.** `paper-edit.png` é a prancha para mandar ao usuário como imagem: uma linha por fala, com os quadros de entrada, meio e saída, o tempo, quem aparece, quem fala e a legenda, abaixo do bilhete. `paper-edit.html` e `.md` trazem a tabela completa: quadros, tempo, quem aparece e quem fala, trecho do roteiro, imagem com corte, rampa ou congelamento, voz, fala ouvida no `words.json`, legenda e avisos («fala ≠ legenda», enquadramento que não cabe, voz fora de quadro sobre o próprio plano). As miniaturas ficam em `paper-edit/`.
- **Quadros.** Cada quadro é decodificado do bruto com o enquadramento, o zoom, a cor e o tonemap do take, como no `base`. No contraplano, o quadro vem da fonte de `picture`; na rampa, do tempo da rampa. Ficam em cache, e uma nova rodada só decodifica o que mudou. Na Pixel (13 falas, 4K HLG), a primeira rodada levou cerca de 1 min com o PC ocupado. Nas seguintes, os quadros saem do cache em menos de 1 s, e só a prancha é redesenhada. `--frames 1` faz só o quadro de entrada.
- **Quem fala.** Com `ingest.json` ou `speakers.json` na pasta, a coluna mostra a voz grave ou aguda e a voz fora de quadro.
- **Roteiro e bilhete.** Escreva o trecho do roteiro e a ação de cada fala num `paper-notes.json` ao lado do `edit.json` (ou `--notes`). O formato está no cabeçalho do `paperedit.py`: `roles`, `takes.<id>.script/action/appears/speaks` e `note.text/cast/outtakes/changes`. Chave desconhecida ou take inexistente é erro. Em esquete, o bilhete sai sozinho com os papéis, «a fala de X vai sobre Y reagindo», os bastidores e tomadas fora da montagem e as mudanças em relação ao roteiro. Isso inclui as falas sem momento do roteiro.

Regras que vieram da Pixel de 07/12, que levou três rodadas de revisão:
- a fala de quem não aparece, ou de quem aparece dublando, vai sobre quem escuta reagindo, com `takes[].picture`;
- tomada em que o rosto olha para fora da câmera enquanto outra pessoa grava é bastidor e não entra;
- cada plano novo entra no lugar do momento do roteiro que ele substitui, junto da fala;
- de duas reações seguidas com a mesma função, fica a mais forte;
- quando falta material para cobrir uma fala, use a rampa `picture.speed`, e não um quadro congelado, e mostre 2 ou 3 testes curtos do trecho antes do render completo (`build.py --range`, passo 7).

Abra as tiras em `gaze/`. Elas são centradas no rosto de cada trecho (o mesmo `--face`; com `--edit`, o enquadramento do take que cobre o trecho; senão o rosto, ou o bloco do `faceTrack`, do `speakers.json` do mesmo bruto; senão a detecção automática no próprio trecho), com 10 quadros por linha. Sem `--threshold`, as palavras baixas são marcadas pelo limiar do `speakers.json` do mesmo bruto (pelo piso, quando `split=false`). Se o apresentador não gravou uma frase do roteiro, use a versão que ele falou e avise o usuário; nunca use o ditado. A legenda segue a fala real.
