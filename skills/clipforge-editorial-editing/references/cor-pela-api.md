# Cor pela API

Cor é opção: sem pedido, a imagem sai como foi gravada. Quem escolhe o estilo é o usuário ou a ficha do canal. O programa sugere a conversão de uma gravação HDR ou Log, e só ela, e nunca a aplica sozinho. [Camadas e controles](../../../docs/index.html#cor) · [Rotas](../../../docs/index.html#api-cor) · [O painel da tela](cor-na-tela.md)

## Na ordem

1. **A gravação.** `GET /api/projects/{id}/sequence/color/source` diz como ela foi feita. Com `hint` nulo, siga adiante. `hdr` é certo. `log` é suspeita: mostre o motivo e os perfis ao usuário e pergunte qual a câmera usou.
2. **O trecho.** Ponha em `finish-video`, no campo `grade`, a camada de `layers` que serve e, depois dela, os ajustes. Converta todos os trechos da mesma gravação: o vídeo inteiro passa a sair em cor comum.
3. **A sequência inteira.** `{"op": "grade-sequence", "settings": {…}}` põe uma cor sobre todos os trechos, depois da de cada um. `settings: null` tira. Os quadros-chave contam os quadros da sequência e não andam quando um trecho muda de lugar.
4. **Os avisos.** Mande o ajuste a `color/notices` e leia `conversions` antes de entregar. Nenhum aviso bloqueia; conte ao usuário.
5. **A imagem.** Compare um **Quadro** com e sem a cor, na pele e no ponto mais claro. Medir não aprova: quem aprova é o usuário.

Legenda, título, gráfico e B-roll não recebem cor. Para tratar um B-roll, prepare o arquivo antes.

## O que é recusado

| Pedido | O que fazer |
|---|---|
| Animar uma camada `hdr` ou `log` | deixe a conversão parada e anime um `adjust` depois dela |
| `hdr`, `log` ou LUT técnica na sequência inteira | ponha a conversão em cada trecho |
| Chave depois do fim da sequência | traga para dentro dela |
| LUT que não está no computador | peça o arquivo e importe de novo, ou tire a camada |

## LUT importada

Só um arquivo `.cube` que o usuário tem e autorizou. Você não busca nem baixa. Antes de importar, pergunte o que o arquivo não diz:

- quem fez, com que licença e com que autorização, nas palavras dele;
- se ela é **técnica** (converte a gravação de uma câmera) ou **criativa** (dá um estilo);
- que cor ela espera e que cor entrega. Se ele não sabe, escreva `unknown`.

Envie `file` e `metadata` a `POST /api/color/luts` e use o `sha256` devolvido em `table`, com o mesmo `role`, `expects` e `produces`. Ela serve para todos os projetos. Retirar esconde da lista e não muda vídeo salvo.

## Halo e grão de filme

São opções do estilo: só entram quando o usuário ou a ficha do canal pede, e sem pedido ficam fora. Vão no mesmo `grade`, em `halation` e `grain`, ao lado de `layers`, no trecho ou na sequência inteira. [Controles e limites](../../../docs/index.html#cor-halo-grao)

- Os valores de fábrica são um começo discreto. Mude `strength` (halo) ou `amount` (grão) antes dos outros.
- O halo só aparece onde há luz forte: lâmpada, janela, reflexo, sol. Numa cena sem isso, ele não muda nada.
- O grão do trecho toma o lugar do grão da sequência. Para tirar de um trecho só, mande `"grain": {"enabled": false}` nele.
- Legenda, título, gráfico e B-roll nunca recebem nenhum dos dois.
- A tela ao vivo não mostra os dois. Confira com `color/frame?frame=N&final=true`, que devolve o quadro como sai no vídeo, e olhe o grão no tamanho real, sem reduzir a imagem.
- O grão aumenta o arquivo. Mande o ajuste a `color/notices` e conte ao usuário o que vier em `video` antes de exportar.

## Estilos salvos

`PUT /api/color/styles/{uuid novo}` com `name` e `grade` guarda um ajuste para usar de novo. Salve só o que o usuário pediu para salvar, com o nome que ele der. Para aplicar, leia o estilo e copie o `grade` para `finish-video` ou `grade-sequence`. O vídeo fica com a cópia: mudar ou retirar o estilo depois não muda nada nele. Se `missingTables` não vier vazio, falta importar uma LUT.

## Levar a cor para outro programa

`POST …/sequence/color/cube` devolve um `.cube`. Diga ao usuário o que `export`, em `color/notices`, avisa que ficou de fora, como a animação. Se houver LUT importada, a rota só responde com `licenseConfirmed=true`. Envie isso apenas depois de o usuário dizer que a licença deixa repassar.
