# Agentes: quem faz o quê

Um vídeo só pode ser feito por quem conversa com o usuário. Com dois ou mais, ou com muita peça nova, divida em subagentes, sempre coordenados daqui:
os portões, o envio de arquivos e a conversa são do coordenador.

## Divisão

| Fase | Agentes | Escreve em | Modelo e esforço |
|---|---|---|---|
| Roteiros | Um para o lote todo, para as histórias não se repetirem | `roteiro.md`, `.falas.json` | O melhor em escrita, esforço alto |
| Peças comuns | Um por assunto (corpo, rosto, lugares), **antes** dos vídeos | `pixelstudio/` | O melhor em código, esforço alto |
| Vídeos | Um por vídeo, ao mesmo tempo | Só a pasta da história | O melhor em código, esforço alto |
| Tarefa mecânica (catálogo, folhas) | Um | Só o arquivo pedido | Modelo menor, esforço médio |

Siga a preferência de modelo e esforço do usuário, se houver.

## Instrução de cada agente

Todo pedido traz, nesta ordem:

1. **Meta** e a frase literal do usuário que a originou.
2. **O que ler**, por caminho: contexto, roteiro aprovado, `reuso.md`, `pixelstudio/README.md` e só as references desta Skill que ele vai usar.
3. **Onde pode escrever.** Quem faz vídeo não edita `pixelstudio/`: contorna na própria pasta e relata.
4. **O que já foi recusado** pelo usuário, na ficha do canal.
5. **Máquina:** no máximo 2 processos nas folhas e prévias; `final` por `pixelstudio/comandos/final.py <pasta>/video.py`, que pede a vez da máquina (um de cada vez); `timeout` e entrada fechada em todo comando; `confere` e `final` de vídeo inteiro em segundo plano, porque passam dos 2 min que o terminal espera (um vídeo de 50 s já passa); parar só os próprios processos.
6. **Limites:** sem commit, sem rede, sem baixar, sem nome de pessoa.
7. **Entrega** e o modelo de relatório.

## Relatório

Em português, em `relatorio.md`: o que ficou pronto; o que mudou do roteiro e por quê; pendências (do usuário, técnicas, não verificado, planos fracos);
melhorias; dificuldades usando o sistema, com correção proposta; peças que valem ir ao acervo.

## O que o coordenador faz

- Olha a folha de cada vídeo antes de mostrar ao usuário. Relatório não substitui ver.
- Manda cada vídeo assim que fica pronto, com os pontos fracos.
- Defeito da base achado por um agente: conserta uma vez, na base, e avisa os outros.
- No fim, junta os relatórios nas pendências e tira o que foi resolvido.
