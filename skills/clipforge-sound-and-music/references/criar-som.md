# Criar som por código

Conteúdo: [Trilha por clima](#trilha-por-clima) · [Música escrita para um vídeo](#música-escrita-para-um-vídeo) · [Efeito novo](#efeito-novo) · [O que o usuário aprova](#o-que-o-usuário-aprova)

Só Python e numpy, sem amostra e sem download. O formato de cada arquivo e os testes que o conferem estão em [Áudio](../../../audio/README.md#onde-entra-cada-coisa-nova).

## Trilha por clima

```powershell
& .venv\Scripts\python.exe -m audio clima --mood calm-tech --duration 30 --drop-at 12 --out faixa.wav
& .venv\Scripts\python.exe -m audio clima --mood calm-tech --bpm 72 --key E --scale 0,2,3,7,8 --chords 0,3,0+5+8,1,4,2 --duration 40 --register
```

- `--out` grava onde você disser; `--register` guarda em `Clips\_trilhas`, no catálogo que os anúncios e as animações leem. Os dois escrevem ao lado a nota de licença, com o que é preciso para refazer a faixa.
- `--drop-at` marca o segundo da virada. `--cuts` escolhe um andamento em que os cortes caem na batida, e `--hit-at` põe um acento.
- A mesma `--seed` dá sempre a mesma faixa; outra dá uma variação.
- **Clima seu:** `--modelo punchy` escreve um clima de fábrica para copiar e mudar, e `--mood-file` o usa.
- **O vídeo mudou de duração:** `--from-track <id> --duration S` refaz a mesma faixa. Se a original estava aprovada e o andamento mudou até 3%, a aprovação é herdada; senão, volta a ficar pendente.
- **Sob medida para um anúncio:** `verticalad/scripts/trilha/generate_track.py` tira a duração e a virada do próprio anúncio.

Escala, acordes, final e os limites de andamento: [trilha](../../clipforge-vertical-ad/references/trilha.md).

## Música escrita para um vídeo

Serve para a história em que a música acompanha as viradas. É um arquivo em `audio/acervo/musicas/`, com `partitura()` presa aos planos e às falas e `tema(segundos)`, para outro vídeo da mesma marca.

1. Leia uma música pronta e a ficha dela para ver o formato, não o estilo.
2. Antes de gerar som, `python -m audio provar <música> <tempos.json>` simula falas mais curtas e mais longas e mostra onde o encaixe quebra.
3. `python -m audio compor <música> <tempos.json> musica.wav` gera o som e um `-quebras.json`, com o pulso de cada trecho, que os efeitos podem seguir.
4. `python -m audio medido <música> <tempos.json>` escreve o bloco `medido` da ficha. Música sem ficha completa não entra no acervo.

Os tempos vêm do arquivo que o render do vídeo grava. Mudou a voz, mudou a duração: componha de novo com o arquivo novo.

Vídeo que dá a volta: `compor` apaga os últimos 0,45 s, e a emenda ficaria com um buraco. A saída está em [Áudio](../../../audio/README.md#comandos).

## Efeito novo

Uma função `nome(rng)` que devolve o som e o segundo do ataque, num arquivo por assunto em `audio/acervo/sons/`, com a ficha: semente, ataque, duração, volume, o quanto soa e direitos. Vale uma receita nova ou `variantes` de uma que existe. O som de um vídeo só fica na pasta daquela história.

Depois, grave as medidas com os dois comandos de [Áudio](../../../audio/README.md#comandos). Eles recusam mudança em som já aprovado.

## O que o usuário aprova

Você mede: volume, pico e cliques, com `python -m audio medir`. Medida não diz se é bom. Mande o som, de preferência dentro do vídeo, diga que não ouviu e espere. Só depois do sim ele vai para uma entrega e para o acervo, com as palavras dele em `aprovacao`.
