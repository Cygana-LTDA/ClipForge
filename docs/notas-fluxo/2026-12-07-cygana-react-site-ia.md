# Notas do fluxo: Cygana, react «site feito por IA» (07–08/12/2026)

- **Pedido:** react espontâneo da Sabrina (sem roteiro) sobre um site feito por IA, comparado a um site bom de verdade. O rosto, gravado no iPhone, entra sem fundo sobre a gravação de tela. Duas tomadas mantêm o fundo: a abertura «Olha isso aqui. Vem ver.» e a da caveira.
- **Bruto:** 3 gravações de tela do OBS, 720p com som do microfone do PC; 9 MOV do iPhone (HLG); 1 HEIC. Tudo foi organizado em `Clips/Originais/Cygana/React - site feito por IA (07-12)/`, com o mapa de encaixe em `LEIA-ME - mapa de encaixe.md`.
- **Entregas** em `Clips/Prontos/Cygana/cygana-site-ia/`. Cada vídeo sai em duas versões, sem trilha e «(trilha para ouvir)», e tem capa própria. As trilhas ainda dependem da escuta do Leon.

  | Vídeo | Duração |
  | --- | --- |
  | `001 - Parte 1 - Site feito por IA` | 57,1 s |
  | `001 - Curto - Site feito por IA` | 27,4 s |
  | `001 - Parte 2 - Site bom de verdade` | 36,9 s |

- **Trabalho:** `artifacts/vertical-ad/cygana-react-site-ia/`. Lá estão `PLANO.md`, `BRIEF.md` (briefing único das frentes) e `tools/` (`matte.py`, `matte_all.ps1`, `mobile_map.cjs`, `mobile_scroll.cjs`, `mobile_shot.cjs`, `plate.py`).
- **Divisão:** fiz a coordenação, a sincronia, o recorte e as ferramentas de placa. As entregas foram montadas por dois subagentes em paralelo, cada um com sua nota:
  - [frente A, Parte 1 e Curto](2026-12-07-cygana-react-site-ia-frente-a.md);
  - [frente B, Parte 2](2026-12-07-cygana-react-site-ia-frente-b.md).

  Esta nota cobre o que ficou fora delas: material, sincronia, recorte, layout e orquestração.

## Como foram as versões do layout

| Rodada | O que mudou | Resultado |
| --- | --- | --- |
| Plano | Página do desktop (1266×582) ampliada 1,6× na metade de cima, Sabrina recortada embaixo, fundo preto da marca com brilho vermelho. | Recusado: «um negócio vermelho junto com ela, seguindo um retângulo estranho». |
| 2 | Site em tela cheia na versão de celular, renderizado por código, com a Sabrina sem fundo no canto inferior esquerdo, a 52%. Uma faixa cinza marcava o lugar da legenda. | Aprovado, sem a faixa cinza («remover esse negócio cinza»). |
| 3 | A legenda padrão (y 1180) ficava sobre a cabeça dela. Foi para y 900, com fonte de 46 px, por `scene.css` do vídeo. | Aprovado: «Legenda aparecer em cima da cabeça dela fica estranho», «Diminui o tamanho da fonte». |
| Prévias | As prévias de teste mostraram três problemas: legenda branca ilegível sobre o texto do site, mão cortada em linha reta na borda direita do quadro do iPhone e encosto da cadeira semitransparente atrás da cabeça. | Ajustes aprovados: contorno e sombra na legenda; esmaecimento de 220 px e níveis na máscara (alfa 120→0, 235→255) no `plate.py`. |

## Dificuldades

### Material

1. **A pasta FaceCam estava vazia.** Os MOV estavam em zips do Drive, em Downloads, e foram extraídos com .NET `ZipFile`.
2. **Sem roteiro nem claquete.** Para saber em que ponto da tela cada fala do iPhone entrava, foi preciso cruzar o áudio.
3. **A IMG_0252 foi gravada com pausas.** O iPhone (iOS 18+) junta os pedaços num arquivo só. A correlação do arquivo inteiro deu 0,22, e isso parecia «narração fora de sincronia», uma premissa errada que precisei corrigir no plano.
   - Os cortes saíram com `scdet`: limiar 8 para a maioria e 3 para o corte de 135,77 s.
   - A sincronia foi feita pedaço por pedaço: 13 pedaços, 3 telas diferentes e offsets de −62,77 a +194,07 s.
4. **Gravação de tela em 720p, com a barra de tarefas e a barra do navegador.** Ampliar para 1080×1920 deixava o texto ilegível, e o Leon pediu que as barras não aparecessem. Em vez de recortar o vídeo, a página foi renderizada de novo na versão de celular (ver o item 11).
5. **HEIC em grade.** O FFmpeg dava erro ao combinar filtro simples e grafo complexo. Decodifiquei para PNG primeiro. A frente A pegou o mesmo problema na capa.
6. **Diretora falando ao fundo.** O «Localização» em −54 dB é a voz de quem dirige, e o Whisper o pôs na fala da Sabrina. O review não marca voz de fundo baixa como «outra pessoa».

### Sincronia e recorte

7. **Sincronia por correlação de envelope.** Usei NCC por FFT em saltos de 10 ms, entre o áudio do iPhone e o microfone do PC do OBS, baixo e com eco. Funcionou: correlação de 0,89 a 0,98. Mas foi um script avulso (`sync_last.py`), com um bug de índice no fim do vetor.
8. **O ClipForge não tem recorte de vídeo.** Usei RVM (`rvm_mobilenetv3_fp32.onnx`, GPL-3.0) no onnxruntime da CPU, com `downsample_ratio` 0,25, estados recorrentes e aquecimento.
   - O aquecimento nunca atravessa uma pausa da IMG_0252, porque o estado recorrente de um pedaço vazaria no seguinte.
   - O HLG passa por `adlib.TONEMAP_HDR` na mesma ordem das fontes v2: fps → escala → tonemap.
9. **O recorte é lento na CPU.** O teste deu 0,44 s por quadro; com rolagens e builds rodando ao mesmo tempo, ficou entre 0,62 e 2,16. Os 14 trechos (2 798 quadros) levaram cerca de 49 minutos.
10. **O recorte deixa resíduos.** O encosto da cadeira fica semitransparente (alfa de ~10 a 100) e, onde a mão sai do quadro do iPhone, o corte fica reto. O esmaecimento de 80 px não bastou, e só as prévias mostraram isso. Corrigi com níveis na máscara e um esmaecimento de 220 px em curva suave.

### Composição

11. **Site de celular quadro a quadro.** A captura em tempo real perdia quadros com a CPU ocupada pelo recorte. O `mobile_scroll.cjs` faz o seguinte em cada quadro:
    - rola até a posição exata (easeInOutSine entre chaves);
    - pausa as animações CSS infinitas e as posiciona no tempo do quadro;
    - termina os reveals depois de uma passada pela página.

    Cada rolagem levou ~0,33 s por quadro, de 1 a 3 min por trecho.
12. **`smooth scroll` e argumentos vazios.**
    - O `scrollY` lia 0 por causa do `scroll-behavior: smooth`, então forcei `auto`.
    - O PowerShell 5.1 descarta argumento vazio, por isso «-» passou a significar o topo no `mobile_shot`.
    - O `Get-Content`/`Set-Content` corrompeu os acentos de um `.ps1` em UTF-8.
13. **Duas camadas por trecho não existem no edit.json.** O `takes[].picture` só troca a imagem inteira. A saída foi a «placa» (`plate.py`): site + `fgr`/`pha` com `alphamerge` + áudio do iPhone em PCM num MOV, sem atraso de AAC. A placa entra como fonte comum e o build cuida de legenda, voz, trilha e revisão.
14. **A legenda tem posição fixa no template.** Mudar a altura e o tamanho pediu `!important` no `scene.css` do vídeo. Num site em tela cheia não há lugar «vazio» para a legenda: ela sempre passa sobre conteúdo.

### Orquestração

15. **Duas frentes e uma CPU.** Recorte, rolagens, placas, builds e outro projeto (AtomX) dividiram a máquina. As filas de render e do Whisper evitaram colisão, mas a frente A ficou ~33 min parada atrás de um build da AtomX. Cada frente levou cerca de 2 h até as prévias e mais ~45 min do ajuste até a entrega.
16. **O `ingest.py` lê a pasta no lugar.** Não dá para reorganizar os arquivos enquanto ele roda, e depois os caminhos do `ingest.json` ficam velhos.
17. **Transcrição longa do áudio da tela.** Precisou de script próprio, porque a Skill parte do rosto e não do microfone da gravação de tela.

## O que melhoraria no ClipForge

Em ordem de ganho. Os itens das frentes (cache de palavras compartilhado, overlay preso à página, prévias com prioridade na fila, `Scenes.avoid` para selos, limites de corte pela energia, gravação atômica) estão nas notas delas.

1. **Fonte em camadas no edit.json v2.**
   - **Proposta:** `takes[].layers: [{source, matte, scale, x, y, feather, alpha}]` sobre a imagem do trecho, compondo no estágio base do `build.py`.
   - **Resolve:** os itens 13 e 10; a placa vira detalhe interno, com os ajustes de borda e alfa no edit.
2. **Recorte nativo na Skill.**
   - **Proposta:** `scripts/matte.py` com o ONNX baixado sob demanda, cache por hash do arquivo e intervalo, aquecimento que respeita os cortes de pausa e `--still` para fotos (capa).
   - **Resolve:** o item 8 e o `matte_still.py` da frente A.
   - **Licença:** RVM é GPL-3.0; vale avaliar a licença antes de versionar, ou baixar o modelo fora do repositório.
3. **Sincronia multicâmera por áudio.**
   - **Proposta:** `scripts/sync.py <ref> <takes...>`, com NCC de envelope, detecção de pausas do iPhone (`scdet` + quebra de correlação) e uma tabela `take → offset` por pedaço, que vá direto para o `LEIA-ME` e para o edit.
   - **Resolve:** os itens 2, 3 e 7.
4. **Site como fonte.**
   - **Proposta:** `sources[].kind: "site"` com `url`, `viewport: "mobile"` e `scroll: [{t, y | "#seletor"}]`, renderizado quadro a quadro (o `mobile_scroll.cjs`, com `waitImages`, `settle` e `padBottom`) e com cache por hash da especificação.
   - **Resolve:** os itens 4, 11 e 12, e a reorganização das ferramentas do lote, que hoje vivem copiadas em `tools/`.
5. **Contraste da legenda no review.**
   - **Feito em parte (1.3.0):** `captions.style` e `takes[].caption` já têm `y`, `size`, `outline` e `shadow`, sem `!important` em CSS por vídeo.
   - **Falta:** uma checagem de contraste no `review.py`.
   - **Limitação:** mesmo com contorno, palavras brancas sobre texto branco do site ainda disputam a leitura (por exemplo, «são simples» sobre «Maria S.»). Para sites em tela cheia, vale testar uma pílula escura translúcida por palavra.
6. **Prévia do layout antes de tudo.**
   - **Proposta:** um `layout_test` que compõe 3 quadros (rosto + site + legenda) a partir do primeiro recorte pronto, já com os parâmetros de borda e alfa.
   - **Resolve:** os itens 10 e 14 teriam aparecido no layout e não só nas prévias das frentes.
   - **Já existe (1.3.0):** a montagem no papel com miniaturas (`paperedit.py`) e o aviso de legenda sobre rosto no `preview.py`. Falta compor o recorte com o site.
7. **`ingest.py` com caminhos estáveis.**
   - **Proposta:** registrar o hash e aceitar uma pasta reorganizada depois, procurando o arquivo pelo hash.
   - **Resolve:** o item 16.
8. **Voz de fundo no review.**
   - **Proposta:** marcar palavras 25 dB ou mais abaixo da mediana da voz como «fundo», fora da legenda.
   - **Resolve:** o item 6.

## Como eu poderia ter chegado sozinho ao que o Leon pediu

| O que o Leon pediu | O sinal que eu tinha | O que fazer da próxima vez |
| --- | --- | --- |
| Tirar o fundo vermelho e o retângulo; o site na tela toda e ela no canto. | O pedido era «o rosto dela adicionado na tela sendo gravada», sem moldura nem fundo de marca. A gravação de 720p não sustenta ampliação. | Em react de site, partir do site de celular em tela cheia, com a pessoa recortada num canto. |
| A legenda fora da cabeça e menor. | O topo da cabeça ficava em y ~1220 e a legenda padrão em 1180. Dava para ver no primeiro layout. | Conferir a legenda contra a caixa do rosto no teste de layout e ajustar antes de mostrar. |
| Mão cortada, cadeira e legenda ilegível. | O teste de recorte usou um trecho sem mão na borda. A legenda branca já passava sobre texto nos testes de layout. | Testar o recorte num trecho com gesto e com a cadeira visível, e testar a legenda sobre a parte mais carregada do site. |
