# Padrão dos carrosséis da Lotus

Vale para todo carrossel novo da Lotus Squad e dos braços (Pixel, Cygana, AtomX, Shiva Labs, IRISAC). Os carrosséis saem assim sem que o usuário precise pedir. O modelo aprovado é o carrossel da AtomX «Ninguém acha o cabo?» (`scripts/modelo_checklist.py` com `scripts/modelo_ilustracoes.py`). Comandos, posições e ordem de trabalho estão em [scripts.md](scripts.md#cards-ilustrados-manual-e-trilha-do-banco-padrão-de-14122026).

1. **Ilustração em todo card.** Card só com texto não serve. Capa, itens, virada e fecho levam um desenho do assunto do card, e não só do tema principal. O desenho é feito em HTML/SVG com `scripts/ilustracao.py`, sai em PNG pelo Chrome headless e fica num card translúcido do manual. Nos itens, o número vai para a linha do sobretítulo (`cabecalho_item`) e a ilustração ocupa a zona de conteúdo.
2. **Prévia antes do render.** Mande ao usuário a prancha das ilustrações (`ilustracao.prancha`) e a prancha de quadros do `create`. Só renderize depois da aprovação.
3. **Manual da marca do braço.** Leia o PDF em `Downloads\Manual\` e aplique tudo o que o motor faz:
   - logotipo na versão preferencial para fundo escuro;
   - sobretítulo com traço e caixa alta espaçada;
   - títulos em SemiBold;
   - pílula de ação no vermelho do kit;
   - pílula secundária com contorno branco a 25 %;
   - card translúcido;
   - fundo com grade e brilho.

   Só o degradê de título fica de fora.
4. **Trilha com energia, do Banco de Músicas.** Nada de música de fundo apagada («música de elevador»). Com `scripts/trilha_banco.py`, mande ao usuário de 3 a 5 prévias já cortadas, com o drop no corte da virada e o volume final, e espere a escolha. Depois ajuste a virada para o fecho cair na batida (`quadros_virada`).
5. **Faixas animadas não repetem o card.** Ticker e sobretítulo trazem informação nova, sem repetir o título.
6. **Entrega** em `Clips\Prontos\<Braço>\<Braço> - <Título> (carrossel motion)\`, nunca em `Clips\Testes` ([scripts.md](scripts.md#pasta-de-entrega)).

Para um carrossel só tipográfico (modelo de 10/12/2026), use `scripts/exemplo_carrossel.py`.
