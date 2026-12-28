# Como funciona um HD?

- **Canal:** Shiva Labs.
- **Vídeo aprovado:** `shiva-hd-por-dentro-som-A-seca.mp4`, 28 s, vertical, sem fala, com som, feito para dar a volta. Aprovado em 28/12/2026: «Aprovo com o A», depois de «Gostei aprovado» no vídeo mudo e «Aprovo com os dois» em dois ajustes da imagem. O A é o encaixe seco.
- **Estúdio:** o de hoje desenha igual. Em 28/12/2026, os 336 desenhos saíram idênticos aos do vídeo aprovado, pixel por pixel; o MP4 refeito tem os mesmos quadros (`-map 0:v -f md5`: `3d2d5c6f77f05182ba970ce72018e80b`), e a trilha refeita é o mesmo arquivo WAV, byte por byte.
- **Falta conferir:** a parte técnica, com um HD de mesa aberto na bancada (número de bobinas e polos, medidas do eixo e do braço, rampa), e a leitura das etiquetas num celular de verdade.

```bash
python pixelstudio/historias/shiva-hd-por-dentro/video.py planos      # o tempo de cada plano, sem desenhar
python pixelstudio/historias/shiva-hd-por-dentro/video.py final       # pede a vez da máquina e grava o MP4 mudo aqui
python pixelstudio/historias/shiva-hd-por-dentro/trilha.py som        # a trilha, em WAV, em uns dez segundos
python pixelstudio/historias/shiva-hd-por-dentro/trilha.py video pixelstudio/historias/shiva-hd-por-dentro/shiva-hd-por-dentro.mp4      # junta os dois num MP4 novo
```

- `video.py` tem os tempos dos planos; `filme_hd.py` desenha o quadro inteiro (`quadro(n)`, 12 por segundo), porque a câmera, as peças e a letra atravessam os planos sem corte.
- `trilha.py` diz onde cada som cai e mistura num anel de 28 s: a cauda do fim entra no começo, e o vídeo emenda sem estalo.
- O HD, o fio, os efeitos, os sons e a música estão no acervo e são importados de lá.

`roteiro.md` é o roteiro de que o vídeo saiu; onde o vídeo difere dele, vale o código. `tempos.json` traz o começo e a duração de cada plano. O MP4, o WAV e o `cache/` que saírem aqui ficam fora do Git.
