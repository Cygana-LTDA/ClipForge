# Não pisca

- **Canal:** Cygana.
- **Vídeo aprovado:** `cygana-nao-pisca-v1.mp4`, 49,9 s, vertical, sem voz. Imagem aprovada em 23/12/2026: «Eu achei mt foda». A música `cygana_assalto` foi escolhida em 24/12/2026: «B». As vozes eram teste e não estão aqui.
- **Estúdio:** o de hoje desenha igual. Em 24/12/2026, 132 desenhos (seis por plano, em todos os planos) saíram idênticos, pixel por pixel, aos do estúdio da véspera (commit `8dfa969`) com o código original da história. O código é o do commit que trouxe esta pasta.

```bash
python pixelstudio/historias/cygana-nao-pisca/video.py planos     # o tempo de cada plano, sem desenhar
python pixelstudio/historias/cygana-nao-pisca/video.py final      # pede a vez da máquina e grava cygana-sexta.mp4 aqui
```

`roteiro.md` é o roteiro de que o vídeo saiu; onde o vídeo difere dele, vale o `video.py`. `tempos.json` traz o começo e a duração de cada plano e fala do vídeo aprovado. O MP4, as folhas e o `cache/` que saírem aqui ficam fora do Git.

## Som

O estúdio já guarda a música e a lista de efeitos, em `acervo/`; aqui não há cópia:

```bash
python pixelstudio/comandos/sons.py compor cygana_assalto pixelstudio/historias/cygana-nao-pisca/tempos.json <pasta>/musica.wav
python pixelstudio/comandos/sons.py pista pixelstudio/acervo/sons/listas/cygana_nao_pisca.json pixelstudio/historias/cygana-nao-pisca/tempos.json <pasta>/som.wav --musica <pasta>/musica.wav
```

## O que mudou do roteiro

As falas, a ordem e a ideia dos planos são as mesmas. O desenho mudou para se ler no celular: relógio, cartaz e «CLIC.» maiores (planos 2, 4 e 5), o bilhete
erguido acima do olho (9), o vendedor soterrado na frente (11), mãos e vírgula no alto, contra a janela (16), e a faixa pendurada embaixo do avião (22).
