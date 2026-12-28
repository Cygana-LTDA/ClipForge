# Áudio: música, Sonify, mix e loudness

Conteúdo:

- [O que entra no áudio final](#o-que-entra-no-áudio-final)
- [Música](#música)
- [Sonify](#sonify)
- [Conferir](#conferir)

Como pôr som num `clipforge.animation-document` v2 e o que a API faz com ele.
A especificação normativa está em `docs/index.html#animacao-audio` e
`#animacao-documento`. O documento v1 continua válido: ele só aceita
`audio.narration`.

## O que entra no áudio final

| Fonte | Campo | Observação |
|---|---|---|
| Narração | `audio.narration` | WAV da revisão de narração, a partir do quadro 0. Cenas por palavras exigem narração. |
| Música | `audio.music` (v2) | Faixa do catálogo de trilhas (`Clips/_trilhas/catalogo.json`, `clipforge.track-catalog`). Desce 12 dB sob a fala. |
| Sonify | `audio.sonify` (v2) | Tom sintetizado que segue a linha das cenas DataSound. |

Os três campos são opcionais e independentes. Com qualquer um deles, a API
monta um WAV 48 kHz estéreo do tamanho exato do documento antes do render,
normalizado em −14 LUFS integrado e −1 dBTP (duas passadas de `loudnorm`), e o
renderer só o codifica: AAC 128 kbps no `draft`, AAC-LC 320 kbps no `delivery`.
Sem nenhum, o MP4 sai mudo.

## Música

```json
"audio": {
  "music": { "trackId": "base-calma-01", "volume": 0.2, "duckUnderSpeech": true, "startSeconds": 0 }
}
```

- `trackId` é o nome do arquivo da faixa sem extensão, como aparece no
  catálogo. Os demais campos são opcionais; os valores acima são os padrões.
- `volume` (0–1) é o ganho da música antes do loudness. Como as fontes são
  somadas sem normalizar, ele é a proporção real entre música e narração:
  0,15–0,25 deixa a voz na frente; com Sonify, 0,1–0,15 evita disputa.
- `duckUnderSpeech` baixa a música 12 dB durante as palavras da transcrição da
  narração (ataque de 120 ms antes da palavra, volta em 350 ms; palavras a
  menos de 250 ms viram uma região). Sem narração, não há o que abaixar.
- `startSeconds` pula o início da faixa (0–3600). A música não repete: se ela
  acabar antes do documento, a validação avisa (`audio.music.ends_early`) e o
  fim fica sem música. Há fade de 1 s no fim do documento.

### Como escolher a faixa

1. Leia o catálogo: `Get-Content Clips/_trilhas/catalogo.json | ConvertFrom-Json`.
   Use só faixas com nota de licença e arquivo presente (as "aplicáveis"); a
   validação recusa as outras (`audio.music.track_unavailable`).
2. Prefira faixa com `durationSeconds` maior que o documento mais
   `startSeconds`. Para 24 s de animação, uma faixa de 30 s ou mais.
3. Energia e andamento vêm do estilo aprovado (BPM e virada estão no catálogo).
   Com Sonify, confira se a faixa não encobre os sons dos dados.
4. Faixa nova entra pelo fluxo do catálogo (`music.py scan` da Skill de anúncio
   vertical), nunca copiando áudio de terceiros para a pasta.

## Sonify

```json
"audio": {
  "sonify": { "enabled": true, "mode": "pitch", "scale": "series", "waveform": "triangle", "minHz": 220, "maxHz": 880, "volume": 0.5 }
}
```

- Soa só nas cenas `data-sound.metric` e `data-sound.sequence`, em toda versão; ligado sem
  elas é aviso (`audio.sonify.no_data_scenes`). Camadas `data.line-chart` não
  soam.
- Cada métrica é um trecho: o tom recomeça no corte (fase zerada, fade-in de
  5 ms e fade-out de 10 ms), como o gráfico recomeça do zero.
- `mode: "pitch"`: a altura segue o nível da cabeça da linha, de 0 a 1:
  `f = minHz · 2^(nível · log2(maxHz / minHz))`. 220–880 Hz são duas oitavas.
- `scale` define o nível:
  - `series` (padrão): valor da cabeça na escala final da métrica, que é a
    escala do gráfico com `yScale: "fixed"` (o padrão dos templates). O tom
    segue a altura da cabeça como desenhada: sobe quando o dado sobe e desce
    quando cai. `series` ≡ gráfico fixo, bit a bit.
  - `screen`: altura da cabeça como desenhada num gráfico com
    `yScale: "rescale"`. Como esse eixo se reescala para manter o pico no
    topo, uma série que só sobe vira um tom quase fixo no agudo. Use só para
    comparar.
  - `range`: valor da cabeça entre o menor e o maior da série. Use quando o dado varia pouco longe do zero (disponibilidade de
    99,9% para 98,1%): em `series` a queda quase não se ouve.
  - O `scale` do Sonify é do documento e não lê o `yScale` das cenas: com
    `yScale: "rescale"`, `series` continua seguindo o valor (não a altura
    desenhada). Para som e imagem contarem a mesma história, use o par padrão
    (`fixed` + `series`).
- `waveform`: `sine` (suave), `triangle` (suave com mais presença, bom padrão
  para celular), `square` e `sawtooth` (mais ásperos). Todas são limitadas em
  banda.
- `volume` (0–1): pico de 0,5 × `volume` antes do loudness. Com narração,
  0,2–0,35 deixa o Sonify como textura.
- `minHz` e `maxHz` vão de 40 a 4000, e `maxHz` precisa ser maior que `minHz`
  (`audio.sonify.frequency_range_inverted`, conferido mesmo com
  `enabled: false`).
- `scenes` (1 a 100 itens) dá um som próprio a uma cena: `{ "scene": "<id da cena>", … }` com os campos acima que mudam; o resto
  é o do documento. Id que não é de uma cena DataSound, ou repetido, é erro (`audio.sonify.scene_invalid`).
- O som é determinístico: o mesmo documento gera o mesmo PCM, bit a bit.

## Conferir

- Valide (`POST /api/animation/validate`): os erros e avisos de `audio.music`
  e `audio.sonify` estão em
  [`document-contract.md`](document-contract.md#música-e-sonify-v2).
- Confira o tom sem renderizar: `GET /api/animation/projects/{id}/revisions/{rev}/tone` devolve um CSV com uma linha por quadro
  (`frame`, `seconds`, `scene`, `metric`, `series`, `value`, `level`, `hz`, `volume`).
- Renderize um `draft` e ouça. O resultado do job traz `output.audio`: as
  fontes (`narration`, `music` ou `music-ducked`, `sonify`), o tipo de
  normalização (`linear`, `dynamic` ou `skipped_silent`) e a loudness medida
  na entrada e na saída.
- Falhas do job:

| Código | O que fazer |
|---|---|
| `audio.source_missing` | O WAV da narração ou o arquivo da faixa sumiu do disco. Restaure ou troque a faixa e salve outra revisão. |
| `audio.loudness_failed` | O FFmpeg não mediu o mix. Repita; se persistir, guarde `stderrTail` e avise quem mantém o motor. |
| `audio.mix_failed` | O FFmpeg falhou ou o WAV saiu fora do formato. Confira se a faixa abre (`ffprobe`) e repita. |
| `audio.timeout` | Uma passada passou de 10 min. Máquina sobrecarregada: feche outras cargas e repita. |
