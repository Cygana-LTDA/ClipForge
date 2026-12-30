# Mudar o código da cor

## Onde mora

| Parte | Pasta | Cuida de |
|---|---|---|
| Conta | `backend/src/ClipForge.Core/Color` | Toda fórmula, limite e recusa. Não abre arquivo nem roda programa |
| Servidor | `backend/src/ClipForge.Api/Services/Editing/Color` | Ler a gravação, desenhar no FFmpeg, medir, responder à tela |
| Tela | `frontend/src/color` | Área Cor, prévia ao vivo, frases de aviso |
| Anúncio | `backend/tools/ClipForge.Color` e `verticalad/scripts/comum/adcolor.py` | Pedir as tabelas ao Core. Nenhuma conta de cor |

As exceções e o porquê de cada uma estão em [`#cor-codigo`](../../../docs/index.html#cor-codigo).

## Na ordem

1. **Comece pela conta, no Core, com o teste dela.** Só depois servidor e tela.
2. **Estilo ou efeito de cor novo é uma camada nova:** um arquivo com uma classe que herda de `GradeLayerType`. O registro a
   encontra sozinho, e força, quadros-chave, tabela e a lista que a tela lê já passam a valer. Se precisou editar um `switch`
   ou uma lista de tipos no Core, pare: há outro caminho.
3. **Mudou o resultado de uma fórmula, ou um valor de fábrica? É outro `mathVersion`.** O anterior continua respondendo igual,
   senão um vídeo já aprovado muda de cor. A conta nova entra só em ajuste novo: `currentMath`, em `sequenceColor.ts`, decide na
   tela, e a camada guarda a sua em `mathVersion` quando ela difere da do documento. A curva que mudou declara a conta nova no seu
   `GradeCurveSpec`, e a tela lê de lá. Confira também o salto entre cores vizinhas (`NeighboursStayNeighboursAfterTheTurn`).
4. **Recusa nova começa pelo caso** em `backend/tests/Shared/edit-refusals.json`. O servidor e a tela leem o mesmo arquivo; a
   frase da pessoa nasce na tela, com o código, nunca procurando palavra no texto do servidor.
5. **Ligação nova entre a cor e o resto da Edição reprova** em `ColorBoundaryTests` ou no teste de fronteira da tela. Primeiro
   veja se dá para evitar. Se for mesmo preciso, ponha na lista e escreva o motivo no commit.
6. **Compare a prévia com o vídeo final.** As duas saem da mesma tabela. Se diferem, o defeito está em como ela é aplicada.
7. **Olhe a imagem.** Teste verde não mostra pele alaranjada nem preto lavado. Quem aprova um visual é o usuário.

## Não faça

- Conta de cor em Python, em TypeScript ou num filtro do FFmpeg.
- Trocar o formato da tabela animada para números inteiros: o `haldclut` lê errado.
- `zscale` para mudar a matriz: o resultado depende do número de threads. A conversão é só do `scale`.
- Exportar sem a LUT quando ela falta. A exportação é recusada com o nome dela.

## Testes

Enquanto mexe, só o que cobre a mudança. A primeira linha é da conta e a segunda, do anúncio, que usa a mesma conta:

```powershell
python scripts/run_tests.py core -- --filter "FullyQualifiedName~Color"
python scripts/run_tests.py vertical-ad -- test_ad_color.py
```

No fim, uma vez, `python scripts/run_tests.py --changed`: ele chama as suítes do que mudou. Os testes que geram vídeo ficam de
fora e só rodam na validação completa de quem coordena; se a mudança toca o vídeo final, diga isso no relatório.
