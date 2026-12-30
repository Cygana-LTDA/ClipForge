# Duelo no galpão

- **Canal:** AtomX.
- **Vídeo aprovado:** `atomx-historia-v1.mp4`, 50 s, vertical, sem voz e sem música. Aprovado em 22/12/2026: «e sim aprovo os videos».
- **Estúdio:** o de hoje desenha igual. Em 24/12/2026, 215 desenhos (oito por plano, em todos os planos) saíram idênticos, pixel por pixel, aos do vídeo aprovado. O código é o do commit que trouxe esta pasta.

```bash
python pixelstudio/historias/atomx-duelo-no-galpao/video.py planos     # o tempo de cada plano, sem desenhar
python pixelstudio/historias/atomx-duelo-no-galpao/video.py final      # pede a vez da máquina e grava atomx-historia-v1.mp4 aqui
```

`roteiro.md` é o roteiro de que o vídeo saiu; onde o vídeo difere dele, vale o `video.py`. `tempos.json` traz o começo e a duração de cada plano e fala do vídeo aprovado. O MP4, as folhas e o `cache/` que saírem aqui ficam fora do Git.

## Som

Aprovado em 28/12/2026 no vídeo com vozes de teste, de 45,9 s: «Aprovadas» para as vozes, «Aprovados» para a música e os efeitos. O estúdio guarda a música e a lista de efeitos, em `audio/acervo/`; aqui não há cópia. As vozes eram do plano grátis do ElevenLabs, só para teste, e não estão aqui.

```bash
python -m audio compor atomx_faroeste <vídeo>-tempos.json <pasta>/musica.wav
python -m audio mixar <vídeo>.mp4 <vídeo>-tempos.json <vozes> <saida>.mp4 --trilha <pasta>/musica.wav --efeitos audio/acervo/sons/listas/atomx_duelo_no_galpao.json --cama
```

Os tempos daquele vídeo estão em `audio/tests/tempos.json`. O `video.py` daqui lê só as falas do roteiro: para o vídeo seguir a duração das vozes, troque a linha do `Video` por `falas=falas_atual(AQUI,'atomx')`, com `from voz import falas_atual`, depois de `voz.py medir`.
