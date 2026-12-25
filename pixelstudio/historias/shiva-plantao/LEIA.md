# Plantão

- **Canal:** Shiva Labs.
- **Vídeo aprovado:** `shiva-historia-v1.mp4`, 49,9 s, vertical, sem voz e sem música. Aprovado em 22/12/2026: «e sim aprovo os videos».
- **Estúdio:** o de hoje desenha igual. Em 24/12/2026, 256 desenhos (oito por plano, em todos os planos) saíram idênticos, pixel por pixel, aos do vídeo aprovado. O código é o do commit que trouxe esta pasta.

```bash
python pixelstudio/historias/shiva-plantao/video.py planos     # o tempo de cada plano, sem desenhar
python pixelstudio/historias/shiva-plantao/video.py final      # pede a vez da máquina e grava shiva-historia-v1.mp4 aqui
```

`roteiro.md` é o roteiro de que o vídeo saiu; onde o vídeo difere dele, vale o `video.py`. `tempos.json` traz o começo e a duração de cada plano e fala do vídeo aprovado. O MP4, as folhas e o `cache/` que saírem aqui ficam fora do Git.
