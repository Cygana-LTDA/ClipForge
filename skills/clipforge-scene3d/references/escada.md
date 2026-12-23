# Escada de prévias N0–N7 e os dois portões

Conteúdo:

- [Primeiro portão: o agente se confere](#primeiro-portão-o-agente-se-confere)
- [Segundo portão: o usuário vê todos os níveis](#segundo-portão-o-usuário-vê-todos-os-níveis)
- [Cache e o que é refeito](#cache-e-o-que-é-refeito)
- [Riscos que a escada pega](#riscos-que-a-escada-pega)

Cada take sobe uma escada de prévias, da mais barata à mais cara
(`docs/index.html#cenario-3d-escada`). O nível é um perfil do render, nunca um
campo do documento: a prévia e a entrega leem o mesmo documento.

| Nível | O que é | Comando | Custo (take de 8 s, F0) | Para julgar |
|---|---|---|---|---|
| N0 Lint | Validador e projeção da câmera em todos os quadros | `scene3d.lint` | segundos | Tempos, referências, pessoa no quadro e na área segura, caixas dos objetos, pilastra, flash previsto |
| N1 Esboço | Workbench 540×960, quadros-chave, recorte real e guias | `scene3d.boards --profile N1` | ~2,4 s | Composição, câmera, escala, lugar da pessoa |
| N2 Animatic | Workbench a 30 fps com o áudio dos takes | `scene3d.boards --profile N2 --video` | ~12 s | Ritmo, velocidade do deslize, luz na palavra certa |
| N3 Aparência | EEVEE 540×960, quadros-chave | `scene3d.boards --profile N3` | ~4,4 s | Luz geral, cor, materiais, legenda × rosto, contraste |
| N4 Quadro de prova | 1 a 3 quadros por take em Cycles 1080×1920 | `scene3d.boards --profile N4` | ~22 s | Material, sombra, borda do recorte a 100%, ruído |
| N5 Trecho final | 1 a 2 s críticos em qualidade de entrega | `scene3d.render --profile N5 --range a:b` | ~6 min | Cintilação, tremor da borda, paralaxe |
| N6 Rascunho completo | A peça inteira em 540×960, montada no anúncio | `scene3d.boards --profile N6 --video` e o build pela fonte `scene3d` | ~73 s por take | A peça em movimento, com legenda e trilha |
| N7 Entrega | 1080×1920 em Cycles, render novo do mesmo documento | build com a fonte em `N7` | ~25 min por take | Tudo |

As pranchas (`scene3d.boards`) passam pelo comando de render (fila, cache,
hashes) e gravam `boards/<take>-<nível>.png` (uma por take), `boards/peca-<nível>.png`
(a peça inteira, 1 ou 2 quadros por take) e `boards-<nível>.json`. Cada quadro
traz take, número, tempo no anúncio e o motivo da escolha (início, meio, fim,
antes do corte, evento de luz antes/durante/depois, pilastra, gesto, cabeça mais
alta, trocas de legenda). A pessoa é composta por cima em camada, aproximada:
o N6 montado no anúncio é a referência. Do N3 em diante o quadro sai com a cor do anúncio, e
`boards/cor-<nível>.png` mostra os mesmos quadros sem e com ela: julgue a luz da sala na coluna sem
cor e o resultado na outra (`docs/index.html#cenario-3d-prancha-cor`). A partir da 2ª
rodada, `--before <pasta>/boards-<nível anterior>.json` põe antes e depois nos
mesmos quadros. Vídeo é MP4, nunca GIF (a paleta engana a luz).

## Primeiro portão: o agente se confere

Em cada nível, antes de mostrar:

1. Rode as checagens automáticas (vêm no `boards-<nível>.json` e no terminal):
   - schema, referências e licença;
   - pessoa dentro da área segura e legenda fora da cabeça e do pescoço, em
     **todos** os quadros (pela projeção no N0 e depois pelo alfa da pessoa,
     nunca por cor de pele: madeira e luz âmbar passam por pele no 3D);
   - caixas dos objetos (`prop.box_out_of_room`, `prop.overlap`, `prop.person_overlap`,
     `prop.hides_person`, `prop.out_of_frame`; `docs/index.html#cenario-3d-caixas`): são avisos,
     porque a caixa não é o objeto. Conserte com `prop move`, ou diga por que fica;
   - móvel na frente da pessoa (`props[].front`): `person.top_strip` (a faixa do tampo em que o
     quadril aparece) e `prop.front_hides_head`. A máscara só existe do N3 em diante: no N1 e no N2
     a pessoa ainda sai na frente do móvel. Na prancha do N3, olhe a borda da frente do tampo e as mãos;
   - luz na pessoa (`cast[].relight`): no N1 e no N2 é estimativa; do N3 em diante, medida. Na prancha do
     N3, olhe um quadro de cada evento de luz: ela tem de escurecer junto com a sala;
   - texto impresso dos modelos (`prop.text_legible`): gire o lado do texto ou afaste o objeto;
   - contraste da legenda, exposição, histograma, quadro preto, regra de flash
     e trecho parado;
   - borda do recorte em resolução cheia, e os pés na marca (`person.feet_off_mark`: rode `person fit`);
   - hash de quadro por perfil (determinismo).
2. Abra cada prancha (os quadros incluem o gesto mais aberto, a cabeça mais alta e a legenda do
   `captions.json` do build) e olhe o que a checagem não vê: a pessoa «senta» na sala
   (escala, pé no chão, luz do mesmo lado)? Tem cara de maquete (sala limpa
   demais)? A sombra é plausível? Há marca de terceiros nas telas ou nos
   objetos?
3. Corrija o que conseguir com `scene3d.author` (`prop`, `light`, `event`, `set`; uma revisão por
   correção, com a diferença) e refaça só aquele nível e aquele take.
4. Repita até ficar satisfeito, **no máximo 3 voltas**. Depois da 3ª, mostre
   mesmo assim, dizendo o que ainda falha e por quê.

Aviso que você decidiu manter é dito ao usuário, com o motivo. Nunca esconda.

## Segundo portão: o usuário vê todos os níveis

- O N0 chega como lista de checagens (erros e avisos).
- Do N1 ao N6, as pranchas por take, a prancha da peça e os MP4 (N2, N5, N6).
- Pediram a sala sem ninguém, nem a sombra (compor à mão, comparar)? `scene3d.render
  --clean-plate`. Ela não substitui o render da peça: o N7 e a aprovação a recusam.
- O usuário comenta por take e quadro («take 2, quadro 3»). Cada comentário vira
  revisão (`set`/`event` na sala daquele take); comentário sobre fala ou corte
  vai para o `edit.json`.
- Aprovação por take nos níveis de prévia e da peça no N6, sempre com a frase
  literal dele:

```powershell
& $py -m scene3d.approval record --document cena/scene.json --take R1 --level N4 `
    --words <work>/words.json --phrase "<o que ele disse>"
& $py -m scene3d.approval record --document cena/scene.json --piece --level N6 `
    --words <work>/words.json --phrase "<o que ele disse>"
& $py -m scene3d.approval status --document cena/scene.json --words <work>/words.json
```

O arquivo `<cena>.approval.json` fica ao lado do documento, fora do Git, e só
cresce. Cada aprovação guarda a frase, a data com fuso, o nível, a sala, o take,
o `takeHash` da sala e o SHA-256 do take no `edit.json`: se um dos dois mudar, a
aprovação daquela sala cai sozinha. Aprovar não autoriza publicar.

## Cache e o que é refeito

A chave de cada quadro e de cada pedaço junta o hash do take resolvido (a sala,
os eventos já em quadros, o deslocamento no deslize, os campos globais, os
SHA-256 dos assets e, com pessoa recortada, o material da gravação), o perfil e
as versões do Blender e do construtor. Mudar uma sala refaz só o take dela (e,
no deslize, as que ela desloca). Mudar a legenda não refaz a sala; trocar a
gravação refaz, porque a sombra da pessoa vem do alfa dela.
`--takes R2` nos perfis de intervalo renderiza só o take mudado; a peça inteira
depois vem do cache.

## Riscos que a escada pega

- O EEVEE muda a luz indireta e a sombra em relação ao Cycles: o N4 no motor da
  entrega é obrigatório antes de aprovar a luz.
- A resolução baixa esconde o serrilhado do recorte: a borda é medida no
  `pha.mp4` em resolução cheia.
- A cintilação do denoise só aparece em movimento: é o N5.
- Quadros-chave perdem o que acontece entre eles: as checagens geométricas rodam
  em todos os quadros.
