# Casa comigo?

- **Canal:** IRISAC.
- **Vídeo aprovado:** `irisac-historia-v2.mp4`, 49,9 s, vertical, sem voz. Aprovado em 22/12/2026: «e sim aprovo os videos». A música `irisac_orquestra` foi escolhida depois: «Gostei da terceira». A versão com vozes ainda não foi aprovada e não está aqui.
- **Estúdio:** o de hoje desenha igual. Em 24/12/2026, 184 desenhos (oito por plano, em todos os planos) saíram idênticos, pixel por pixel, aos do vídeo aprovado. O código é o do commit que trouxe esta pasta.

```bash
python pixelstudio/historias/irisac-casa-comigo/video.py planos     # o tempo de cada plano, sem desenhar
python pixelstudio/historias/irisac-casa-comigo/video.py final      # pede a vez da máquina e grava irisac.mp4 aqui
```

`roteiro.md` é o roteiro de que o vídeo saiu; onde o vídeo difere dele, vale o `video.py`. `tempos.json` traz o começo e a duração de cada plano e fala do vídeo aprovado. O MP4, as folhas e o `cache/` que saírem aqui ficam fora do Git.

## Som

O estúdio já guarda a música e a lista de efeitos, em `acervo/`; aqui não há cópia:

```bash
python pixelstudio/comandos/sons.py compor irisac_orquestra pixelstudio/historias/irisac-casa-comigo/tempos.json <pasta>/musica.wav
python pixelstudio/comandos/sons.py pista pixelstudio/acervo/sons/listas/irisac_casa_comigo.json pixelstudio/historias/irisac-casa-comigo/tempos.json <pasta>/som.wav --musica <pasta>/musica.wav
```

A música e a lista foram ajustadas à versão com vozes, que tem outros tempos. Elas seguem os planos, mas ninguém ouviu o resultado com os tempos desta.
