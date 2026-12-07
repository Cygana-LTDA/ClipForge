# Notas do fluxo: Pixel «O chamado que todo T.I. recebe» (07/12/2026)

- **Roteiro:** «Mesmo problema, dois chamados» (03/12).
- **Bruto:** um zip do Drive com 14 MOV curtos, 4K HLG.
- **Entrega aprovada:** `004 - O chamado que todo T.I. recebe.mp4` (24,3 s, com trilha gerada e aprovada) e `004 - capa.jpg`, em `Clips/Prontos/Pixel/Pixel - O chamado que todo T.I. recebe/`.
- **Cópias:** esta nota fica versionada em `docs/notas-fluxo/`. Há uma cópia na pasta de trabalho `artifacts/vertical-ad/pixel-mesmo-problema/`.

## Como foram as versões

| Versão | O que mudou | Resultado |
| --- | --- | --- |
| 001 | Montagem alternando os planos de cada fala. Título e capa «O chamado que todo T.I. recebe», loop sem tela final, chamado vago contra checklist. | «Bem fora de ordem»: a fala da cliente aparecia sobre o Leon fazendo a cliente, e o plano do chão sobrava. |
| 002 | Fala da cliente sobre o T.I. reagindo (contraplano). «Ah, desde ontem» sobre a parede. O plano deitado no chão saiu. | «Quase»: a abertura ainda mostrava o Leon olhando para a Elen enquanto ela gravava. |
| 003 | Abertura com a voz da Elen sobre o primeiro quadro do T.I. ao telefone, congelado até ele responder. | O congelado «ficou levemente estranho». |
| 004 | Três testes só da abertura: A, câmera lenta; B, congelado com zoom; C, câmera lenta acelerando. Entrou a C, de 8% até a velocidade real no corte. | Aprovada, com a trilha. As versões 001 a 003 foram para a Lixeira a pedido. |

Foram quatro renders completos, cada um com cerca de 5 a 6 minutos, mais a revisão automática.

## Dificuldades

### Material e transcrição

1. **Zip com pasta terminada em espaço.** A pasta do zip era `O mesmo problema, 2 chamados `, com espaço no fim, e o `Expand-Archive` falhou no meio. Extraí com Python, limpando cada parte do caminho.
2. **Bruto em várias tomadas curtas.** Eram 14 MOV de 2 a 9 s, dois deles a 60 fps, mais uma subpasta «Áudio Elen». A Skill partia de um bruto longo, com o `speakers.py` rodando por arquivo. Escrevi um script avulso que carregava o Whisper uma vez.
3. **O `initial_prompt` do Whisper vazou nas tomadas sem fala.** Em IMG_0215 e IMG_0219, ele voltou como texto («T.I., chamada, computador»).
4. **Duas vozes no mesmo nível.** As vozes da Elen e do Leon ficaram perto de −20 dB, então o nível não separava. A altura separou: ~240–300 Hz contra ~120–180 Hz.
5. **Palavra duvidosa.** O roteiro diz «Qual máquina?», mas as 4 decodificações ouviram «A máquina?». A legenda segue a fala e o card mantém «Qual máquina».
6. **Eu não ouço o áudio.** Meço nível, transcrição e cortes, mas «Ah,» fraco, «pra/para a» e a trilha dependem da sua escuta. Toda entrega saiu com «medido, não ouvido».

### Montagem

7. **Liberdades criativas não registradas.** A versão 2 do chamado e a frase da foto não foram gravadas. Entraram tomadas novas (parede, chão, pé na lente, corredor, escada, tela «sem internet»), e só a análise do vídeo mostrou isso.
8. **Eu li errado quem era cada plano.** Este foi o maior custo: três rodadas de revisão.
   - O Leon aparece nos dois papéis: como cliente, na mesa branca e na mesa do 0205, com a voz da Elen; e como T.I., ao telefone.
   - Eu montei cada fala sobre o plano de quem fala. O pedido era o contrário: toda vez que a cliente fala, aparece o T.I. reagindo.
   - Não confirmei os papéis antes do primeiro render.
9. **Pouco material para cobrir a abertura.** Antes da primeira fala do T.I., a tomada tem só 0,45 a 0,5 s, contra 3,2 s da fala da Elen:
   - o congelado ficou parado demais;
   - a câmera lenta pura precisaria esticar 7 vezes;
   - a rampa resolveu, mas a aceleração se concentra nos últimos 0,3 a 0,4 s.
10. **Cada ajuste custava um render completo.** A abertura só ficou rápida quando passei a testar o trecho sozinho, com 5 s e sem interface. Fazer isso desde a 003 teria economizado um render.

### Ferramentas

11. **B-roll não existia no contrato.** Uma tomada sem fala parava o build («no speech recognized») e teria o som de palma e ruído nivelado a −20 LUFS.
12. **Contraplano, congelamento e rampa não existiam.** A imagem e o som de um trecho vinham sempre do mesmo arquivo e do mesmo tempo.
13. **Âncora sem acento.** `R9:maquina` deu KeyError sem dica: as âncoras mantêm o acento.
14. **Capa por cópia.** O gerador de capa era copiado de pasta em pasta, cada cópia com seus próprios ajustes. A prancha de candidatos também pedia um quadro além do fim da tomada.
15. **Legendas na coluna do TikTok.** A prévia mostrou 1 saída de +9 px, mas o render mostrou 5, até +86 px. Quebrei os grupos de legenda.
16. **Trilha recusada por arredondamento.** O drop gravado com 3 casas (17,333) ficou antes da âncora (17,3333…).
17. **Trilha refeita a cada mudança de duração.** A faixa é gerada para o comprimento exato, então cada versão pediu outra trilha (27 s, 24,33 s, 24,27 s). O id com a duração colidiu na 004, que precisou de `--id`.
18. **Teste do Core quebrado por um arquivo local.** `Real_workspace_edits_remain_valid_when_present` falha em `artifacts/vertical-ad/shiva-labs-0212-v3/edit.json` (falta `music.license`). Esse arquivo é anterior a este trabalho e fica fora do Git.

## Como eu poderia ter chegado sozinho ao que o Leon pediu

Cada correção tinha um sinal no material. Vale para os próximos esquetes.

| O que o Leon pediu | O sinal que eu tinha | O que fazer da próxima vez |
| --- | --- | --- |
| A fala da cliente sobre o T.I. reagindo, e não sobre quem fala. | O roteiro previa «plano médio de cada um, alternados como numa ligação», mas a funcionária nunca foi gravada. A voz da cliente tem 240–300 Hz, e quem aparece na tela é o Leon. Eu mesmo medi isso e montei assim mesmo. | Se a voz que se ouve não é da pessoa na tela (altura, gênero, boca parada ou dublando), aquele plano não fica sob a fala. A fala vai sobre quem escuta (contraplano), de preferência sobre o pré-roll da tomada seguinte dessa pessoa. |
| Tirar a abertura (0205). | No 0205, o Leon olha para fora da câmera, sorri e põe a mão na boca enquanto a Elen grava. É bastidor, não atuação. A regra da memória já dizia: olhar fora da câmera é defeito. | Tomada em que a voz é de outra pessoa e o rosto olha para fora da câmera não entra. Conferir o olhar com o `gaze` em toda tomada sem fala própria. |
| «Ah, desde ontem» sobre a parede. | O roteiro tinha «Leon apoia a testa na mesa. Segure 0,5 s» exatamente nessa fala. A parede substituiu esse momento, e eu mesmo anotei isso no `timeline.js`, mas pus a parede depois da fala. | Toda tomada nova que não está no roteiro deve ser ligada ao momento do roteiro que ela substitui, e entrar onde esse momento estava, junto da fala. |
| Tirar o plano deitado no chão. | Dois B-rolls de reação seguidos (parede e chão) somavam 3,7 s sem fala, e o chão não correspondia a nenhum momento do roteiro. | Reações seguidas com a mesma função: fica a mais forte. Trecho sem fala e sem momento no roteiro que estica a fase do problema acima de ~2 s vira candidato a corte, e eu proponho o corte antes de renderizar. |
| Câmera lenta acelerando, em vez de congelado. | Havia só 0,45 s de material para 3,2 s de fala, e um quadro parado por 3 s quase sempre parece travado. | Quando falta material para cobrir uma fala, preferir movimento: rampa de câmera lenta até a velocidade real no corte (`picture.speed`). Antes do render completo, mostrar 2 ou 3 testes curtos só do trecho. |
| Apagar as versões rejeitadas. | Ficaram 3 versões completas na pasta de entrega. | Na aprovação, perguntar se as versões anteriores podem ir para a Lixeira. |

### O que muda no meu processo

1. **Montagem no papel antes do primeiro render.** Em esquete, mostro uma tabela com, para cada fala: o tempo, o áudio (de quem é a voz), a imagem (quem aparece e fazendo o quê), o momento do roteiro e o motivo. Uma correção nessa tabela custa uma resposta. No vídeo, custou um render de 5 a 6 minutos cada vez.
2. **Testes curtos para decisões de linguagem** (abertura, câmera lenta, congelamento, transição): 2 ou 3 opções de 5 s lado a lado, e só depois o render completo.
3. **Ler o roteiro como intenção, não como lista.** Quando a gravação muda, procuro o momento do roteiro que cada plano novo substitui, em vez de montar na ordem dos arquivos.

### Como a equipe pode ajudar

- **Bilhete da gravação no Drive:** quem faz cada papel, quem só empresta a voz, o que mudou do roteiro e qual tomada substitui qual cena.
- **Marcar as tomadas de bastidor:** por exemplo, «0205 = Leon olhando a Elen gravar, não usar». Pode ser no nome do arquivo ou no bilhete.
- **Avisar a ordem pretendida**, quando ela não for a ordem dos arquivos.

## O que virou recurso da Skill (commits 3d9b2e0, 477c64f, a3185f8 e b9bbffb)

- **`scripts/ingest.py`** (`clipforge.vertical-ad-ingest` v1). Ele:
  - descompacta com segurança;
  - faz o probe de cada tomada e gera as pranchas;
  - carrega o Whisper uma só vez, pela fila, sem `initial_prompt`;
  - mede nível e altura por palavra e descarta texto abaixo de −40 dB;
  - agrupa as vozes por altura.

  Cobre as dificuldades 1 a 4.
- **`takes[].audio`** (`voice`, `ambient` ou `mute`): B-roll sem Whisper, sem legenda e sem nivelamento (dificuldade 11).
- **`takes[].picture`**: contraplano. A imagem sai de outra fonte e o som continua do trecho (dificuldades 8 e 12). Opções:
  - `freeze`: segura um quadro;
  - `end` + `speed {from, to}`: rampa de câmera lenta que acelera até a velocidade real no corte, com interpolação a 240 quadros/s.
- **Dica de âncora** com a grafia acentuada (dificuldade 13).
- **`scripts/cover_frames.py`** e **`covers/cover.js`**: prancha de capa com tonemap bt.2446a e o gerador de capa único, com um `capa.json` por vídeo (dificuldade 14).
- **Tolerância de 2 ms** no drop da trilha (dificuldade 16).
- Todos os campos têm espelho no ClipForge.Core, com testes. Também entraram:
  - `pitfalls.md` 16 a 22;
  - `edit-json.md`;
  - os passos 1, 3 e 9 do `SKILL.md`.

## Ideias ainda não feitas

- **Confirmar os papéis antes do primeiro render.** Num diálogo, mostrar uma prancha com «quem é cada plano e quem fala» e esperar o ok. A regra já está na memória do assistente. Na Skill, isso poderia virar um passo do `SKILL.md` com uma prancha gerada pelo `ingest.py`.
  - **Feito em parte (07/12, `49b19fa`):** `scripts/paperedit.py` gera a tabela da montagem no papel (tempo, imagem, voz, fala ouvida, legenda, aviso «fala ≠ legenda») e o passo do esquete no `SKILL.md` aponta para ela. A prancha com as imagens de cada plano continua por fazer.
- **Prévia de um trecho com as placas reais.** Um `build.py --range 0:5` que renderiza só um intervalo, com interface e legenda, para testar abertura, rampa ou corte em segundos. Hoje o teste foi feito à mão com FFmpeg.
  - **Feito (07/12, `2e6564d`):** `build.py --range A:B` grava `<work>/preview/range-<a>-<b>.mp4` com placas reais, interface, legenda e áudio mixado, reaproveitando os caches. Na Pixel, a prévia 0:5 bateu quadro a quadro com a entrega na rampa de abertura.
- **Prévia das áreas seguras com as legendas reais** antes do render completo, ou quebra automática do grupo que passa da largura segura do TikTok.
  - **Feito (07/12, `95d2a96`):** prévia e revisão usam agora os mesmos rects (todos os quadros) e a mesma regra, e sugerem a quebra por palavra; com `"captions": {"fitSafe": true}` o estágio `overlay` aplica a quebra. Na Pixel sem as quebras manuais, as duas dão «TikTok actions +86 px» com as mesmas 8 sugestões.
- **Trilha que acompanha a edição.** Na `music.py apply`, ajustar uma faixa gerada a uma nova duração sem registrar outra no catálogo, mantendo a aprovação quando só o comprimento muda.
  - **Feito de outro jeito (07/12, `62b7a21`):** o reajuste ficou no `musicgen.py --from-track <id>` e registra uma faixa nova no catálogo, com `derivedFrom` e a aprovação «herdada de <id>, mesmos parâmetros, só a duração mudou» quando o andamento muda no máximo 3%. O catálogo ganha uma entrada por reajuste, mas nada é sobrescrito.
- **Bilhete da gravação.** Pedir à equipe um bilhete curto no Drive com «o que mudou do roteiro», a ordem das tomadas e quem faz cada papel.
- **Separação por altura no `speakers.py`** (`--by pitch`) para brutos longos. Hoje ela só existe no `ingest.py`.
  - **Feito (07/12, `2459301`):** `speakers.py --by pitch` com as funções do `ingest.py`; o padrão continua por nível e o `speakers.json` mantém o formato v1. Testado só com sinais sintéticos.
- **Teste de workspace do Core.** Ele deveria pular ou avisar quando o `edit.json` local for de um formato antigo, em vez de falhar a suíte.
  - **Feito (07/12, `8a00b2a`):** o teste `Real_workspace_edits_remain_valid_when_present` lista os workspaces legados com o motivo (hoje só `shiva-labs-0212-v3`) e os mostra como aviso; os demais continuam obrigados a ser válidos.
