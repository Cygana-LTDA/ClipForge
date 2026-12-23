# Perfil da Lotus para carrossel (opcional)

**Só quando o pedido for da Lotus Squad ou de um braço dela** (Pixel, Cygana, AtomX, Shiva Labs, IRISAC). É o estilo que o usuário aprovou em 14/12/2026: ofereça-o em uma linha como ponto de partida, e ele aceita, ajusta ou pede outro. Aceito, valem os itens abaixo sem perguntar de novo. A ficha do canal é [`canais/lotus.md`](../../../canais/lotus.md). O modelo aprovado é o carrossel da AtomX «Ninguém acha o cabo?» (`scripts/modelo_checklist.py` com `scripts/modelo_ilustracoes.py`). Comandos, posições e ordem de trabalho estão em [scripts.md](scripts.md#cards-ilustrados-manual-e-trilha-do-banco-padrão-de-14122026).

1. **Ilustração em todo card.** Capa, itens, virada e fecho levam um desenho do assunto do card, e não só do tema principal. O desenho é feito em HTML/SVG com `scripts/ilustracao.py`, sai em PNG pelo Chrome headless e fica num card translúcido do manual. Nos itens, o número vai para a linha do sobretítulo (`cabecalho_item`) e a ilustração ocupa a zona de conteúdo.
2. **Prévia antes do render.** Mande ao usuário a prancha das ilustrações (`ilustracao.prancha`) e a prancha de quadros do `create`. Só renderize depois da aprovação.
3. **Manual da marca do braço.** Leia o PDF `Manual da Marca - <Braço>.pdf` (o usuário guarda os manuais fora do repositório; se não achar, peça a ele) e aplique tudo o que o motor faz:
   - logotipo na versão preferencial para fundo escuro;
   - sobretítulo com traço e caixa alta espaçada;
   - títulos em SemiBold;
   - pílula de ação no vermelho do kit;
   - pílula secundária com contorno branco a 25 %;
   - card translúcido;
   - fundo com grade e brilho.

   Só o degradê de título fica de fora.

   **Exceção: IRISAC.** O manual dele não usa o vermelho, os cinzas nem a grade da Lotus. Use `TEMA_IRISAC` e troque:
   - sobretítulo marcado pela estrela de quatro pontas do logotipo, sem o traço: gere o PNG com `ilustracao.estrela_irisac(pasta)`, ponha-o em `midias` e passe o asset em `overline(..., estrela=a["estrela"])`. Sem `estrela`, o helper desenha o traço, também com `TEMA_IRISAC`;
   - títulos em Urbanist Bold 700, com a palavra-chave em `#F07A8D`;
   - pílula de ação em `#DA4A61`, com branco só em título ou botão; com texto menor, `#C63651`;
   - fundo com curvas finas que se cruzam no lugar da grade (o `create` já gera assim) e o brilho rosa longe do texto;
   - cantos dos cards de 10 a 22 px;
   - logotipo vertical branco no fundo escuro.
4. **Trilha com energia, do Banco de Músicas.** Nada de música de fundo apagada («música de elevador»). Com `scripts/trilha_banco.py`, mande ao usuário de 3 a 5 prévias já cortadas, com o drop no corte da virada e o volume final, e espere a escolha. Depois ajuste a virada para o fecho cair na batida (`quadros_virada`).
5. **Faixas animadas não repetem o card.** Ticker e sobretítulo trazem informação nova, sem repetir o título.
6. **Tipografia e abertura.** Exo 2 em Pixel, Cygana, AtomX e Shiva Labs; Urbanist no IRISAC. O gancho completo aparece já no quadro 0 da capa, e só os elementos secundários se movem.
7. **Entrega** em `Clips\Prontos\<Braço>\<Braço> - <Título> (carrossel motion)\`, nunca em `Clips\Testes` ([scripts.md](scripts.md#pasta-de-entrega)).

Para um carrossel só tipográfico (modelo de 10/12/2026), use `scripts/exemplo_carrossel.py`.
