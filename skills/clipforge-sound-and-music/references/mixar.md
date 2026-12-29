# Juntar vozes, música e efeitos

`mixar` serve ao vídeo que tem o arquivo de tempos, o `-tempos.json` que o render da história grava ao lado do MP4. Os outros módulos misturam por conta própria: veja a tabela no [SKILL.md](../SKILL.md#trocar-a-trilha-de-um-vídeo).

```powershell
& .venv\Scripts\python.exe -m audio mixar video.mp4 video-tempos.json vozes saida.mp4 --trilha musica.wav --efeitos lista.json
```

- As vozes são um arquivo por fala, com o id no nome. Vídeo sem fala: escreva `-` no lugar da pasta.
- **`--trilha`** sozinha é uma faixa qualquer: repete se for curta e desce embaixo da fala. `--volume-trilha` muda a força dela.
- **`--cama`** é para a música composta para este vídeo, com efeitos acertados com ela: os dois andam juntos.
- **A lista de efeitos** prende cada som a um plano ou a uma fala, e não ao segundo: quando a voz muda de duração, a lista continua certa. Dá para calar tudo num plano, calar só a música, mudar a força de uma fala, pôr uma voz em `ouvido`, `sala pequena`, `sala média`, `rua` ou `estação`. O formato inteiro está no começo de `audio/editar/pista.py`; `python -m audio pista` ouve só os efeitos.
- Nada é igualado sozinho. Uma fala bem mais alta ou mais baixa, ou encoberta pela música, vira aviso com a linha pronta. Sussurro e grito podem ser de propósito: quem decide é quem ouve.

A mistura não mexe na imagem nem nos tempos. Mudou só o som? Misture de novo, sem render.

Confira com `python -m audio medir saida.mp4`, diga o volume e o pico que leu e que não ouviu, e peça a audição. Os cuidados que as primeiras histórias ensinaram estão em [voz e som](../../clipforge-story-animation/references/voz-e-som.md).
