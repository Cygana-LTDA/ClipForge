# Máscara de cor

Use quando a cor deve valer só para uma parte da imagem: o rosto, a pele, a pessoa, o fundo, uma roupa. É opção do usuário, nunca passo automático. Formato, limites e contas estão em [Máscaras](../../../docs/index.html#cor-mascaras); as rotas, em [Cor](../../../docs/index.html#api-cor). O resto da cor segue [Cor pela API](cor-pela-api.md).

## Escolha a máscara

| O que separar | Parte |
|---|---|
| Um lugar da imagem | `ellipse`, `rectangle` ou `polygon` |
| Céu ou chão, com passagem suave | `gradient` |
| Uma roupa ou objeto de cor própria | `range`; `POST …/sequence/color/range` mede um ponto do quadro e devolve os números da faixa |
| Quem aparece, ou tudo menos quem aparece | `person`, com `invert` na máscara para o fundo |
| A pele | a máscara de `color/skin-mask` |

Se a faixa de cor pega algo parecido em outro canto, cruze com uma janela (`combine: "intersect"`). As medidas são partes da gravação, não da tela.

## Na ordem

1. **Rosto que se move.** Peça a revisão `mask-follow` do trecho e use `part` na máscara. Leia `unseen`: nesses quadros a janela fica parada, então confira e ajuste as chaves à mão. Com mais de um rosto, marque o certo com `reframeRegion`.
2. **Pessoa.** Peça antes a revisão `person-mask` do trecho. Demora cerca de 0,1 s por quadro da gravação, uma vez só. Se faltar o arquivo de pesos, avise o usuário: não baixe nada.
3. **Veja a máscara.** `POST …/segments/{segmentId}/color/mask` devolve a imagem em preto e branco. Olhe pelo menos o começo, o meio e o fim do trecho. Se ela falha, a cor falha junto.
4. **Veja a cor** na rota de quadro, com o mesmo ajuste, e depois **Assistir a um pedaço**: borda que treme só aparece em movimento.

A imagem de `color/mask` vale para um quadro e um ajuste. Peça outra ao mudar de quadro ou a máscara e, com faixa de cor, ao mudar uma camada anterior ou o halo. O que uma tela ao vivo não mostra está em [Máscaras numa tela ao vivo](../../../docs/index.html#cor-mascaras-ao-vivo).

## Pele

Peça a rota [`color/skin`](cor-pela-api.md#corrigir-igualar-ou-acertar-a-pele): ela mede, corrige o branco e devolve o ajuste já com a máscara. Mande em `face` a `part` de `mask-follow` quando braços e mãos devem ficar de fora, ou quando não há recorte da pessoa. Confira a máscara: cabelo, madeira e roupa de cor parecida podem entrar.

À mão, corrija o branco primeiro. Meça a pele na imagem já com o branco certo, numa bochecha ou testa sem sombra dura nem brilho, e só então peça a máscara a `color/skin-mask`. O ajuste é pequeno, igual para a tomada inteira, e nunca clareia nem escurece a pele. Vale do mesmo jeito para pele clara e escura. Com duas pessoas, faça uma camada para cada uma, com a janela no rosto dela.

## O que é recusado

| Pedido | O que fazer |
|---|---|
| Máscara na cor da sequência inteira ou numa conversão | ponha numa camada do trecho |
| Seguir o rosto por cima de um corte de cena | divida o trecho nesse quadro |
| Outra camada com `input: base` e mistura diferente depois de uma com máscara | ponha essa camada antes |
| Máscara no `grade` de um anúncio vertical | desligue a camada: o anúncio ainda não a desenha |
| Exportar em `.cube` uma cor com janela ou pessoa | desligue a camada: a tabela não guarda lugar |
