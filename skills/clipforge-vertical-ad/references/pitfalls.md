# Armadilhas conhecidas

Cada item abaixo custou uma refação ou uma iteração no piloto IRISAC.

1. **O bruto tem ditado fora de quadro.**
   - **O que acontece:** o diretor dita cada frase e o apresentador repete. No 002, os takes do recado e da fila eram o ditado, e o usuário pediu para refazer.
   - **Como separar:**
     - pelo nível de cada palavra: o apresentador, na lapela, fica perto de −20 dB; quem dita fica perto de −32 dB;
     - pelo olhar: ele olha para o lado enquanto ouve e para a câmera quando fala;
     - pela boca: na Cygana, a apresentadora olha para a câmera enquanto ouve o ditado, então o olhar não basta. A boca parada durante uma voz é o sinal (`mouthMotion` do `speakers.py --gaze`). É indício, não prova: na AtomX, em plano aberto, ele mexe a boca acompanhando o ditado de cabeça baixa.
   - **Como conferir:** `speakers.py`, `takes.py` e, no fim, a retranscrição de `voice.wav` em `review.py`.
   - **Limiar sem piso parte uma voz só:** num take curto só com o apresentador (Pixel IMG_0016), os dois grupos do k-means eram as palavras fortes e fracas dele, e metade da fala saiu como ditado. O `speakers.py` só separa quando o grupo baixo fica abaixo de −30 dB e a 6 dB ou mais do alto.
   - **Uma passada do Whisper junta ditado e repetição:** quando o apresentador repete a frase ditada, a passada única transcreve a frase uma vez só e estica uma palavra sobre as duas leituras (Shiva Labs: "manda" de 91,5 a 95,6 s, cobrindo o ditado). Dentro de um mesmo trecho, o Whisper também pula a voz baixa logo depois da alta. O `speakers.py` transcreve isolada cada região de fala, partida onde o nível cruza o piso por 0,8 s ou mais.
   - **Tira de olhar com recorte fixo:** o recorte `ih*0.3` cortava o rosto de quem senta mais baixo (Cygana) e deixava o rosto minúsculo em plano aberto (AtomX). As tiras agora são centradas no rosto; a detecção automática é aproximada (cor de pele e movimento) e erra com câmera em movimento sobre fundo cor de pele, mão cobrindo o rosto ou mais de uma pessoa. Nesses casos, passe `--face x,y` ou `--edit`. No IRISAC de 09/12, as tiras saíram todas no antebraço tatuado: com o `opencv-python-headless` no `.venv`, o detector Haar acha o rosto de frente (veja os pré-requisitos do SKILL.md).
2. **A transcrição do ClipForge perde a fala do apresentador.**
   - **O que acontece:** o worker usa `vad_filter=True`. No IRISAC isso descartou 29–35, 48–52, 64–70 e 141–143 s e manteve o ditado.
   - **Solução:** transcrever sem VAD, cada trecho isolado.
3. **O Whisper erra as bordas das palavras.**
   - **O que acontece:** a primeira palavra começa de 0,25 a 0,34 s antes do real; a última se estica até 0,8 s.
   - **Solução:** `build.py` corrige as duas pela energia do áudio. Os tempos de palavra de uma passada sem VAD no arquivo inteiro podem vir borrados ("do 64,72–68,98"), então use a transcrição por trecho.
4. **O Whisper erra a marca e as palavras.**
   - **O que acontece:** "IRISAC" saiu como "Wilsack", "ILSAQ" e "ele sai que".
   - **Solução:** o texto verificado do trecho é a autoridade da grafia; o Whisper só dá os tempos (`align_text`). Confira palavras duvidosas com duas decodificações. No 003, ele dizia "a próxima pergunta" e "no link", e não o que estava no roteiro.
5. **O apresentador vira a cabeça no fim da fala.** Depois da última palavra, ele olha para quem dita. Cubra com uma transição em tela cheia que entre antes da virada (no 003, a transição de tempo entra 0,55 s antes do corte) ou termine o trecho mais cedo, sem cortar a palavra.
6. **Volume diferente entre takes.** No 002, o CTA estava 15 dB mais alto. O build iguala cada trecho a −20 LUFS antes da mixagem.
7. **HDR do iPhone.** Sem a conversão para SDR, a imagem fica cinza e chapada. O build detecta HLG/PQ e converte.
8. **Cores e manual da marca.** O briefing trazia o vermelho da Lotus (`#BE1622`), mas o manual do cliente manda. As fontes embutidas no PDF do manual são subconjuntos sem acentos; baixe a fonte oficial (com licença) e guarde-a no kit.
9. **Áreas do Reels.** Na abertura, a mensagem do celular invadia a faixa de baixo. A transição para o apresentador abria para preto até o take começar; por isso o vídeo do primeiro trecho começa `videoLead` segundos antes, por baixo da transição.
10. **Tratamento de cor claro demais.** A parede cinza ficou chapada perto da referência. Use `lotus-dark`.
11. **Trilha em alta e conta comercial.** As músicas em alta do Instagram não são liberadas para conta comercial nem para anúncio. Use faixas do Pixabay sem Content ID, escolhidas pelo usuário, e guarde a licença.
12. **Primaries "unknown".** As opções do x264 sozinhas não gravaram o BT.709. O build aplica `h264_metadata` no bitstream.
13. **Bash no Windows.** Escreva scripts com a ferramenta de arquivo, não com heredoc. Barras invertidas em heredoc quebraram o JavaScript. O `drawtext` do FFmpeg dá segfault sem fontconfig, então as pranchas não usam texto do FFmpeg.
14. **PNGs da interface com formatos misturados.**
    - **O que acontece:** o Chrome grava quadros 100% opacos como `rgb24` e os outros como `rgba`. A cada troca de formato, o FFmpeg reconfigura a composição e, de forma aleatória (duas composições iguais saem diferentes), repete, pula ou atrasa um quadro da interface, ou solta um quadro preto. No lote 30/11, isso aconteceu na Shiva Labs (quadro preto e atraso) e também, sem ninguém notar, nas entregas da AtomX, da Cygana e da Pixel.
    - **Como conferir:** o `review.py` compara cada quadro de saída com `base.mp4` + `ov/` e acusa quadro preto e overlay fora de sincronia. As pranchas de 2 qps não mostram isso.
15. **Whisper e silêncio.** Numa passada única sobre `voice.wav`, o Whisper pulou o gancho da AtomX depois de 2 s de abertura silenciosa. O `review.py` retranscreve cada trecho isolado; elisões como "usa assim"/"usa sim" e "é essa decisão"/"é essa a decisão" vão para a fila de escuta, não para os problemas.
16. **Zip do Drive com pasta terminada em espaço.** O zip da Pixel de 07/12 tinha `O mesmo problema, 2 chamados /…`. O Windows não cria pasta com espaço no fim e o `Expand-Archive` falha no meio. O `ingest.py` normaliza cada parte do caminho e recusa `..`.
17. **`initial_prompt` vira transcrição em tomada silenciosa.** Numa tomada só com ruído (−50 dB), o Whisper devolveu o próprio prompt («T.I., chamada, computador») e, em outra, «Obrigado.». Use `hotwords` (o `adlib.transcribe` já usa), nunca `initial_prompt`, e descarte palavras de tomada cuja palavra mais alta fique abaixo de −40 dB (`ingest.py`).
18. **Duas vozes no mesmo nível.** Na Pixel de 07/12, a cliente (voz ao telefone, gravada perto do celular) e o apresentador ficaram ambos perto de −20 dB, e o `speakers.py`, que separa por nível, não distinguiria. A altura separou: ~240–300 Hz contra ~120–180 Hz (`ingest.py`, `voice`). Hoje o mapa faz isso: `speakers.py --by pitch`.
19. **Âncora sem acento.** `R9:maquina` não acha «máquina»: as âncoras mantêm o acento (`e` e `é` são palavras diferentes). O erro agora sugere a grafia certa.
20. **B-roll nivelado como fala.** Um trecho sem fala passava pelo Whisper (`no speech recognized` parava o build) e seria nivelado a −20 LUFS, subindo palma ou ruído em 30 dB ou mais. Use `"audio": "ambient"` ou `"mute"`.
21. **Uma passada do Whisper não decide palavra curta duvidosa.** «A máquina?» contra «Qual máquina?» do roteiro: decodifique o trecho isolado (com 1 s de silêncio de cada lado) com `medium` e `small`, `beam` 1 e 5. Se todas concordam, a legenda segue a fala, e o card pode manter o texto do roteiro.
22. **Diálogo com uma voz só fora de quadro.** Na Pixel de 07/12, a primeira versão alternava os planos de cada fala: Leon fazendo a cliente na mesa (com a voz da Elen) e Leon como T.I. ao telefone. O Leon pediu que, toda vez que a cliente fala, apareça o T.I. reagindo. Monte a fala de quem não aparece com `takes[].picture` sobre o plano de quem escuta (o pré-roll da tomada seguinte do T.I. dá um plano contínuo até a resposta), e confirme com o usuário quem é cada plano antes do primeiro render.
23. **Montar o esquete pela ordem dos arquivos e pelo plano de quem fala.** Na Pixel de 07/12, eu tinha todos os sinais: a voz feminina sob o rosto do Leon, o 0205 olhando para fora da câmera, a «testa na mesa» do roteiro exatamente na fala que a parede substituiu, e dois B-rolls de reação seguidos. Mesmo assim montei e renderizei antes de mostrar a montagem no papel. Isso custou três renders completos. Veja o passo 3 do SKILL.md (esquete de diálogo).
24. **Prévia das áreas seguras só nos quadros-chave.** Na Pixel de 07/12, a prévia acusou 1 legenda saindo +9 px na coluna do TikTok, e o review do render, 5, até +86 px. A medida era a mesma, mas a prévia olhava ~12 quadros: no início de cada trecho a legenda tem só a primeira palavra, e a largura do grupo inteiro nunca aparecia. As quebras foram feitas à mão depois do render. Hoje a prévia confere todos os quadros, como o review, sugere a quebra, e `captions.fitSafe` a aplica.
