# Armadilhas conhecidas

Cada item abaixo custou uma refação ou uma iteração no piloto IRISAC.

1. **O bruto tem ditado fora de quadro.**
   - **O que acontece:** o diretor dita cada frase e o apresentador repete. No 002, os takes do recado e da fila eram o ditado, e o usuário pediu para refazer.
   - **Como separar:**
     - pelo nível de cada palavra: o apresentador, na lapela, fica perto de −20 dB; quem dita fica perto de −32 dB;
     - pelo olhar: ele olha para o lado enquanto ouve e para a câmera quando fala.
   - **Como conferir:** `speakers.py`, `takes.py` e, no fim, a retranscrição de `voice.wav` em `review.py`.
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
