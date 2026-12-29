# Cor pela API

Cor é opção: sem pedido, a imagem sai como foi gravada. Quem escolhe o estilo é o usuário ou a ficha do canal. O programa sugere a conversão de uma gravação HDR ou Log, e só ela, e nunca a aplica sozinho. [Camadas e controles](../../../docs/index.html#cor) · [Rotas](../../../docs/index.html#api-cor) · [O painel da tela](cor-na-tela.md)

## Na ordem

1. **A gravação.** `GET /api/projects/{id}/sequence/color/source` diz como ela foi feita. Com `hint` nulo, siga adiante. `hdr` é certo. `log` é suspeita: mostre o motivo e os perfis ao usuário e pergunte qual a câmera usou.
2. **O trecho.** Ponha em `finish-video`, no campo `grade`, a camada de `layers` que serve e, depois dela, os ajustes. Converta todos os trechos da mesma gravação: o vídeo inteiro passa a sair em cor comum.
3. **A sequência inteira.** `{"op": "grade-sequence", "settings": {…}}` põe uma cor sobre todos os trechos, depois da de cada um. `settings: null` tira. Os quadros-chave contam os quadros da sequência e não andam quando um trecho muda de lugar.
4. **Os avisos.** Mande o ajuste a `color/notices` e leia `conversions` antes de entregar. Nenhum aviso bloqueia; conte ao usuário.
5. **A imagem.** Compare um **Quadro** com e sem a cor, na pele e no ponto mais claro. Medir não aprova: quem aprova é o usuário.

Legenda, título, gráfico e B-roll não recebem cor. Para tratar um B-roll, prepare o arquivo antes.

## Corrigir, igualar ou acertar a pele

Três rotas medem a gravação e propõem números. Nada é gravado até você enviar a `operation`. [Campos e estados](../../../docs/index.html#api-cor) · [O que cada conta sabe](../../../docs/index.html#cor-automatico)

| O usuário pediu | Rota, depois de `…/revisions/{id}/` |
|---|---|
| Corrigir branco, luz ou véu cinza | `color/auto` |
| Deixar cinza um ponto escolhido, como o conta-gotas da tela | `POST /color/white`, que devolve `temperature` e `tint` para a camada ([corpo](../../../docs/index.html#api-cor)) |
| Deixar uma tomada com a cor de outra | `color/match` |
| Acertar a pele de uma pessoa | `color/skin` |

**Não use** sem pedido, sobre cor feita de propósito (noite, luz colorida, estilo), antes de converter HDR ou Log, nem entre tomadas sem nada em comum. Para um estilo, use o ajuste que o usuário escolheu.

1. **Marque regiões.** Abra o PNG de `color/frame` e dê o quadro e o retângulo, de 0 a 1. No `auto`, algo branco ou cinza. No `match`, de duas a seis coisas que estão nas duas tomadas, paradas e em luz parecida.
2. **Com gente na imagem, marque as peles.** `same-person` só se for a mesma pessoa. `different-people` nunca entra na conta. Sem regiões, a imagem inteira pode ficar mais parecida e o rosto, pior.
3. **Leia `status` e conte `notes` ao usuário.** Com `needs-conversion`, ponha a conversão e peça de novo. `nothing` é uma boa resposta: não force um número.
4. **Mostre antes e depois.** Envie `grade` com `POST …/segments/{segmentId}/color/frame`, que devolve o quadro com o ajuste sem gravar nada, e olhe a pele, o branco e as sombras. Em `match`, uma região com `after` maior que `before` piorou. A nota «A proposta parou antes» diz o que ficou de fora para não estragar os pretos ou as luzes: conte ao usuário e não force o contraste.
5. **Aceito?** Envie a `operation` de cada trecho pelo fluxo normal. Vários trechos cabem num lote.

**Duas câmeras, dois projetos.** No `match` e no `skin`, `reference` aceita `projectId` e `revisionId` do outro projeto, que é só lido. [Regras](../../../docs/index.html#cor-outro-projeto)

- As regiões da referência saem do `color/frame` dela, no projeto dela.
- Se a resposta disser que falta converter, ponha a conversão naquele projeto, grave e use a versão nova. Isso muda o outro projeto: peça antes ao usuário.
- `notLog: true` só quando o usuário disser que a gravação não é Log. Nunca suponha.
- Se a referência veio de HDR ou de outra conversão, olhe também o fundo que não foi marcado.

A pele vem em duas camadas: o branco, para a imagem toda, e o ajuste, já dentro da [máscara](mascara-de-cor.md#pele). Sem `face`, a máscara usa a pessoa recortada: peça a revisão `person-mask` do trecho antes de mostrar o quadro. Se faltam os pesos do recorte, mande em `face` a janela de `mask-follow`.

## O que é recusado

| Pedido | O que fazer |
|---|---|
| Animar uma camada `hdr` ou `log` | deixe a conversão parada e anime um `adjust` depois dela |
| `hdr`, `log` ou LUT técnica na sequência inteira | ponha a conversão em cada trecho |
| Chave depois do fim da sequência | traga para dentro dela |
| Máscara na sequência inteira | ponha numa camada do trecho |
| LUT que não está no computador | peça o arquivo e importe de novo, ou tire a camada |

A resposta traz em `refusal` o código, a camada, a parte da máscara e os limites: corrija por eles, e não pelo texto de `error` ([os campos](../../../docs/index.html#cor-recusas)).

## LUT importada

Só um arquivo `.cube` que o usuário tem e autorizou. Você não busca nem baixa. Antes de importar, pergunte o que o arquivo não diz:

- quem fez, com que licença e com que autorização, nas palavras dele;
- se ela é **técnica** (converte a gravação de uma câmera) ou **criativa** (dá um estilo);
- que cor ela espera e que cor entrega. Se ele não sabe, escreva `unknown`.

Envie `file` e `metadata` a `POST /api/color/luts` e use o `sha256` devolvido em `table`, com o mesmo `role`, `expects` e `produces`. Ela serve para todos os projetos. `GET` na mesma rota lista as LUTs. `DELETE /api/color/luts/{sha256}` a retira: some da lista e não muda vídeo salvo.

## Halo e grão de filme

São opções do estilo: só entram quando o usuário ou a ficha do canal pede, e sem pedido ficam fora. Vão no mesmo `grade`, em `halation` e `grain`, ao lado de `layers`, no trecho ou na sequência inteira. [Controles e limites](../../../docs/index.html#cor-halo-grao)

- Os valores de fábrica são um começo discreto. Mude `strength` (halo) ou `amount` (grão) antes dos outros.
- O halo só aparece onde há luz forte: lâmpada, janela, reflexo, sol. Numa cena sem isso, ele não muda nada.
- O grão do trecho toma o lugar do grão da sequência. Para tirar de um trecho só, mande `"grain": {"enabled": false}` nele.
- Legenda, título, gráfico e B-roll nunca recebem nenhum dos dois.
- A tela ao vivo não mostra os dois. Confira com `color/frame?frame=N&final=true`, que devolve o quadro como sai no vídeo, e olhe o grão no tamanho real, sem reduzir a imagem.
- O grão aumenta o arquivo. Mande o ajuste a `color/notices` e conte ao usuário o que vier em `video` antes de exportar.

## Estilos salvos

`PUT /api/color/styles/{uuid novo}` com `name` e `grade` guarda um ajuste para usar de novo. Salve só o que o usuário pediu para salvar, com o nome que ele der. `GET /api/color/styles` lista os guardados, e `DELETE /api/color/styles/{id}` retira um da lista, a pedido do usuário. Para aplicar, leia o estilo e copie o `grade` para `finish-video` ou `grade-sequence`. O vídeo fica com a cópia: mudar ou retirar o estilo depois não muda nada nele. Se `missingTables` não vier vazio, falta importar uma LUT.

## Levar a cor para outro programa

`POST …/sequence/color/cube` devolve um `.cube`. Diga ao usuário o que `export`, em `color/notices`, avisa que ficou de fora, como a animação. Se houver LUT importada, a rota só responde com `licenseConfirmed=true`. Envie isso apenas depois de o usuário dizer que a licença deixa repassar.
