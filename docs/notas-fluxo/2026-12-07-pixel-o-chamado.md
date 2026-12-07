# Notas do fluxo: Pixel «O chamado que todo T.I. recebe» (07/12/2026)

Roteiro «Mesmo problema, dois chamados» (03/12). O bruto foi um zip do Drive com 14 MOV curtos, 4K HLG. Entregas em `Clips/Prontos/Pixel/Pixel - O chamado que todo T.I. recebe/`. Cópia versionada em `docs/notas-fluxo/2026-12-07-pixel-o-chamado.md`.

## Dificuldades

1. **Zip com pasta terminada em espaço.** A pasta do zip era `O mesmo problema, 2 chamados `, com espaço no fim, e o `Expand-Archive` falhou no meio. Extraí com Python, limpando cada parte do caminho.
2. **Bruto em várias tomadas curtas.** Eram 14 MOV de 2 a 9 s, dois deles a 60 fps, mais uma subpasta «Áudio Elen». A Skill partia de um bruto longo, com o `speakers.py` rodando por arquivo. Escrevi um script avulso que carregava o Whisper uma vez.
3. **O `initial_prompt` do Whisper vazou nas tomadas sem fala.** Em IMG_0215 e IMG_0219, ele voltou como texto («T.I., chamada, computador»).
4. **Quem fala sem rosto falando.** A cliente (Elen) aparece só como voz, e o Leon aparece ouvindo. As duas vozes ficaram perto de −20 dB, então o nível não separava. A altura separou: ~240–300 Hz contra ~120–180 Hz.
5. **Recorte depois da rotação.** O `crop` exigiu tentativa e erro. Uma prancha de 6 quadros por tomada resolveu melhor.
6. **Liberdades criativas não registradas.** A versão 2 do chamado e a frase da foto não foram gravadas, e entraram tomadas novas:
   - escorregar na parede;
   - palmas no chão;
   - pé na lente;
   - pulo no corredor;
   - escada filmada de cima;
   - tela «sem internet».

   Só a análise do vídeo mostrou isso. A comparação A×B passou para a interface: um chamado vago contra a checklist do chamado bom.
7. **Palavra duvidosa.** O roteiro diz «Qual máquina?», mas as 4 decodificações (medium e small, beam 1 e 5) ouviram «A máquina?». A legenda segue a fala e o card mantém «Qual máquina».
8. **B-roll não existia no contrato.** Cada trecho passava pelo Whisper, e uma tomada sem fala parava o build («no speech recognized»). O áudio também seria nivelado a −20 LUFS, subindo palmas e ruído.
9. **Âncora sem acento.** `R9:maquina` deu KeyError sem dica: as âncoras mantêm o acento.
10. **Capa por cópia.** O gerador de capa era copiado de pasta em pasta (Lote 30-11, Lote 03-12, pixel-backup-v3, pixel-cta-fornecedor), cada cópia com seus próprios ajustes.
11. **Prancha de capa pedindo quadro além do fim.** Numa tomada de 9,0 s, o quadro em 9,0 s não existe, e a célula saiu vazia.
12. **Legendas na coluna do TikTok.** No render final, 5 grupos de legenda invadiam a coluna de botões, o pior em +86 px («qual o computador?»). Quebrei os grupos («qual o|*computador?», «no|computador?», «desde|*quando?», «tem três|coisas.»), e o QC passou a 0 saídas.
13. **Trilha recusada por arredondamento.** O `musicgen --edit` gravou o drop com 3 casas (17,333), e a âncora R8 vale 17,3333…. Por isso o `music.py apply` recusou com «dropAt is earlier than the anchor».
14. **Teste do Core quebrado por um arquivo local.** `Real_workspace_edits_remain_valid_when_present` falha em `artifacts/vertical-ad/shiva-labs-0212-v3/edit.json` (falta `music.license`). Esse arquivo é anterior a este trabalho e fica fora do Git.

15. **Quem aparece em cada fala (revisão do Leon).** A versão 001 alternava os planos de cada fala: Leon fazendo a cliente na mesa branca, com a voz da Elen, e Leon como T.I. ao telefone. O pedido foi outro:
    - toda vez que a cliente fala, aparece o T.I. reagindo;
    - «Ah, desde ontem» vai sobre o plano na parede;
    - o plano deitado no chão batendo palma sai, e a parede corta direto para os pés na mesa.

    Na segunda revisão, ele pediu para tirar também a abertura. O plano 0205 era ele olhando para a Elen enquanto ela gravava. Como a fala dela vem antes do pré-roll do T.I., a solução foi congelar o primeiro quadro dele ao telefone durante a voz e descongelar quando ele responde (`picture.freeze`, versão 003). O congelado «ficou levemente estranho». Antes de renderizar de novo, comparei três testes só da abertura (5 s, sem interface): câmera lenta, congelado com zoom e câmera lenta acelerando. O Leon escolheu a rampa: 8% acelerando até a velocidade real no corte (`picture.speed`, versão 004). Testar só a abertura economizou dois renders completos.

    Esse contraplano não existia no contrato: imagem e som de um trecho vinham sempre do mesmo arquivo e do mesmo tempo. Eu também não confirmei quem era cada plano antes do primeiro render.

## O que virou recurso da Skill (versão 1.1.0)

- **`scripts/ingest.py`**, com o contrato `clipforge.vertical-ad-ingest` v1. Ele:
  - descompacta normalizando os nomes, recusa `..` e nunca sobrescreve;
  - faz o probe de cada tomada e gera a prancha por tomada e a geral;
  - carrega o Whisper uma só vez, pela fila do `whisper_lock`, sem `initial_prompt`;
  - mede nível e altura por palavra e marca `speech: false` abaixo de −40 dB;
  - agrupa as vozes por altura (cobre as dificuldades 1 a 5).
- **`takes[].audio`** (`voice`, `ambient` ou `mute`) para B-roll. O trecho fica sem Whisper, sem legenda e sem nivelamento. O ClipForge.Core espelha o campo (dificuldade 8).
- **Dica de âncora** que sugere a grafia com acento (dificuldade 9).
- **`scripts/cover_frames.py`**: prancha de candidatos e `--pick` com tonemap bt.2446a, limitado ao último quadro (dificuldades 10 e 11).
- **`covers/cover.js`**: o gerador de capa genérico, com um `capa.json` por vídeo (dificuldade 10).
- **Tolerância de 2 ms** no drop da trilha (dificuldade 13).
- **`takes[].picture`** (contraplano): a imagem do trecho sai de outra fonte, e o áudio, as palavras e a legenda continuam dele. O ClipForge.Core espelha o campo (dificuldade 15). Na versão 002, R3 e R5 usam o pré-roll da tomada seguinte do T.I. (plano contínuo até a resposta), e R7 fica sobre a parede.
- Novos itens 16 a 21 no `pitfalls.md` e os passos 1, 3 e 9 do `SKILL.md`.

## Ideias ainda não feitas

- **Confirmar os papéis antes do primeiro render.** Num diálogo em que uma pessoa faz dois papéis, mostrar uma prancha com «quem é cada plano» e esperar o ok economiza um render.
- **Bilhete da gravação.** Pedir à equipe um bilhete curto no Drive com «o que mudou do roteiro» e a ordem pretendida das tomadas. Isso economiza a etapa de adivinhar a montagem (dificuldade 6).
- **Separação por altura no `speakers.py`** (`--by pitch`) para brutos longos. Hoje ela só existe no `ingest.py`.
- **Prévia das áreas seguras com as legendas reais** antes do render completo. A prévia mostrou 1 saída de +9 px, e o render mostrou 5. Outra opção é quebrar sozinho o grupo que passa da largura segura do TikTok.
- **Teste de workspace do Core.** Ele deveria pular ou avisar quando o `edit.json` local for de um formato antigo, em vez de falhar a suíte.
