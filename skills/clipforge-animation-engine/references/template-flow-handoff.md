# Template `flow.handoff` v3 — «Empurra-empurra»

Nasceu da primeira animação da Lotus Squad (roteiro 01, aprovado em
15/12/2026). Serve a qualquer história em que **um caso passa de mão em mão
entre partes que não conversam**, o defeito está **na ligação entre duas
delas**, alguém segue o fio e conserta, e as partes viram um time:

- chamado sem dono entre fornecedores (Lotus, Pixel);
- rede de visitantes na mesma rede do caixa (AtomX);
- dado digitado duas vezes entre dois sistemas (Cygana).

Código: `animation/src/templates/flow/handoff/` (`manifest.ts`, `logic.ts`
com o modelo puro, `Handoff.tsx` que só pinta, `icons.ts`). Exemplo:
`animation/examples/flow-handoff-demo.json` (kit `lotus`; o "logo" do exemplo é
um placeholder de `examples/assets`). Golden: suíte `flow-handoff`. A v2 é a v1 com
a legenda da `text.caption` v5; a v3 é a v2 com a base do ícone `laptop` fechada (`diagram.icon-draw` v2);
a v4 é a v3 com a legenda da `text.caption` v7.

## Um palco, sete fases

Toda cena recebe **as mesmas props da história** e escolhe uma `phase`. O
primeiro quadro de cada fase sai das props, então o último quadro da fase N é
igual ao primeiro da fase N+1 e o corte seco não pula (teste de continuidade em
`tests/flow-handoff.test.ts`).

| Fase | O que acontece | Props que usa |
|---|---|---|
| `bounce` | O card do chamado salta entre as partes; quem manda diz a fala num balão; fila e relógio andam. Com `settle`, o card para no meio, sem dono. | `ticket.at`, `hops`, `accelerate`, `settle`, `reopened`, `queue`, `clock` |
| `fault` | As outras partes e o card somem, a câmera aproxima a ligação paciente ↔ `fault.party`, o meio vira tracejado vermelho e um círculo à mão o marca. | `fault` |
| `trace` | Aparecem o aparelho do meio (`trace.device`) e o do paciente (`trace.target`); um lápis segue o fio; o valor novo é digitado em mono. | `trace.drawAtWord`, `trace.typeAtWord` |
| `mismatch` | A câmera volta ao palco inteiro; `trace.blamed` aponta para o valor antigo, riscado; a seleção crava nele. | `trace.selectAtWord` |
| `fix` | O antigo vira o novo, o tracejado vira linha, a tela do paciente acende, a fila sai, carimbo `fix.stamp`; as linhas passam de `gray600` para `accent` em `fix.atWord`. | `fix` |
| `merge` | As partes deslizam para os lugares do time e acendem como `merge.members` (rótulo + nome); membros a mais crescem do centro; o anel `accent` fecha em `merge.ringAtWord`. | `merge` |
| `close` | O palco recolhe e entra o logotipo montado: símbolo (`close.logo`, asset PNG), `close.word` em `fg` com tracking largo sobre `close.sub` em `accent`, e `close.url` em `accentHi`. | `close` |

Partes: 2 ou 3 (`party1` esquerda, `party2` topo, `party3` direita; com 2,
esquerda e direita). Membros: 2 a 4. Ícones: `register` (PDV), `router` e
`printer` (novos, próprios do template) mais `globe`, `code`, `user`, `laptop`,
`server`, `database`, `cloud`, `gear`, `browser`, `cpu` da Lousa.

## Tempo

- Duração da cena: `range` 30–900 quadros, por palavras (`wordStart`/`wordEnd`)
  ou `durationFrames`.
- Eventos: as props `…AtWord` são **índices absolutos da transcrição** (como
  `caption.keywords`); o evento começa no primeiro quadro da palavra. Palavra
  fora da cena, ou documento sem narração, cai no momento padrão da fase
  (descrito em cada prop), então nada some. O validador não compara índice com
  transcrição: confira com `composer.py words`.
- Saltos sem palavra seguem o anterior, cada um `accelerate` vezes mais curto.
  Na **primeira cena do documento** o primeiro salto já está saindo no quadro 0
  (movimento no gancho); nas outras, sai poucos quadros depois do corte.
- Continuidade é do autor em `queue`, `clock` e `reopened`: o `to` de uma cena é
  o `from` da seguinte; `ticket.at` de uma cena `bounce` é o destino do último
  salto da anterior. Leve `reopened` até a cena `merge`.

## Layout e lint

Sobretítulo em y 262 (`fg`, caixa alta espaçada: sobre o brilho vermelho do
fundo Lotus o rosa lia mal), relógio no canto superior direito, palco entre
y ~400 e ~1240 (partes em y 480/700, paciente em 490 × 1000, fila em y ~1215,
leitura do valor novo/antigo em y 1158), aviso `tag` em y 1405 (secundário).
Legenda: `caption.y` ~1310 (abaixo da fila). O card do chamado encaixa na borda
de cima do card do nó (não cobre o ícone). No close-up, `fault.zoom` é teto: o
template reduz o zoom para o rótulo do paciente terminar acima da fila. Bordas e traços ≥ 3 px; rótulos ≥ 32 px
nos textos críticos. Rótulo empurrado para fora da área conservadora pela
câmera não é desenhado. «SQUAD» (`close.sub`) é medido como logotipo
(`decorative`): `accent` sobre o preto dá ~3:1, a regra da marca para o
wordmark; a palavra de cima carrega a leitura. Escurecer é sempre por cor opaca;
a câmera é geometria calculada (sem `transform` no palco).

## Armadilhas vistas na primeira peça

| Sintoma | Causa e saída |
|---|---|
| `lint.contrast.low` num texto que entra | Entrada por cor (misturar com o fundo) mede contraste baixo nos quadros da entrada. Entre por posição/escala; cor fixa. |
| `lint.stroke.too_thin` em `<div>` | Borda de card/chip com 2 px. Use 3 px. |
| `lint.safe_area.*` no card do chamado | Card largo encostado num nó lateral. O template prende o card nas margens; texto do card curto (≤ 16 caracteres) ajuda. |
| Corte com fila "pulando" | Fila centrada pelo total; agora cada pessoa tem lugar fixo (a fila cresce para a direita). |
| Sobretítulo rosa "sumindo" no topo | Rosa sobre o brilho vermelho do fundo mede 5,5:1 e ainda assim lê mal (mesmo matiz). Texto pequeno em `fg`. |
| Fila sob a legenda no close-up | A fila não segue o zoom (só a posição lateral) e fica abaixo de y 1222. |
| `text.reading_speed` em cenas curtas | O validador conta todo texto das props, mostrado ou não, mas só a primeira vez: rótulos que seguem iguais de uma cena para a outra não contam de novo. Ainda assim, passe só as props de história da fase (e das anteriores); `merge`/`close` só a partir da fase delas, senão a primeira cena paga por elas. |
| Balão que some no corte | O balão vive até a próxima saída ou 36 quadros depois da chegada; termine a cena com calma ou aceite o balão novo no corte. |
