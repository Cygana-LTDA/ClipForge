# Tratamento de voz

Limpa a voz que já está na gravação. É opcional: sem `voice`, o som sai como hoje. Use quando o pedido pedir ou quando o usuário aceitar a proposta, e decida a força pelo ouvido dele. O original nunca é alterado. Vale na sequência e no clipe num pedido só; o editor de corte simples não tem. [Campos e som](../../../docs/index.html#tratamento-voz-sequencia)

## Onde fica

Em **Edição → Sequência → Montagem**, dentro de duas operações do lote:

- **Tratar a voz e mixar faixa de áudio**: painel **Tratamento de voz da faixa**, para todos os trechos sem ajuste próprio.
- **Tratar a voz e automatizar áudio do trecho**: painel **Tratamento de voz**, só para aquele trecho.

Cada operação troca o grupo inteiro, com volume, balanço e voz juntos. A tela reenvia o que já havia; pela API, leia o que está salvo e mande de novo o que deve ficar. A opção **Remover todos os ajustes** tira também o volume e o balanço. Depois, **Simular lote** e **Aplicar lote**.

## As seis partes

Cada uma tem força inteira de 1 a 100. Parte ausente fica desligada. Fora do limite, o pedido é recusado.

| Parte na tela | Campo | O que faz | Forte demais |
|---|---|---|---|
| Tirar ronco e batida do vento | `lowCut` | corta o grave abaixo da voz: vento, motor, mão no celular | voz fina |
| Baixar o barulho de fundo | `noise` ou `clean` | dois jeitos, abaixo | voz metálica, ou fim de palavra que some |
| Encorpar a voz | `body` | devolve calor a uma voz fina ou distante | voz abafada |
| Deixar as palavras mais claras | `clarity` | menos som de caixa, mais presença | voz áspera |
| Suavizar o «s» | `deEss` | segura o «s» e o «x» que apitam | parece língua presa |
| Igualar fala baixa e fala alta | `compress` | aproxima as palavras baixas das altas | o fundo sobe nas pausas |

## Dois jeitos de baixar o barulho

Escolha em **Como baixar**. Os dois juntos são recusados.

| Na tela | Campo | Quando pensar nele |
|---|---|---|
| Redução simples | `noise` | ruído contínuo e fraco: chiado, ventilador, trânsito distante. Quase não mexe na voz. O barulho feito de outras vozes sai pouco, e a rajada de vento por cima da fala continua |
| Limpador de voz | `clean` | barulho forte, vento ou gente em volta. Separa a voz do resto: 50 deixa um pouco do ambiente, 100 tira quase tudo |

O limpador pode comer palavras quando há muita gente falando em volta: ouça o trecho inteiro, com atenção ao fim das palavras, e baixe a força se sumir alguma. A legenda continua saindo do som original. Ele leva cerca de 5 a 8 s por minuto de som na primeira vez e depois fica guardado, então mudar um corte não o refaz.

É um programa à parte. Se `capabilities.finishing.voice.cleaner.installed` for `false`, use a redução simples ou peça ao usuário para instalar: a revisão com `clean` seria recusada. Nunca baixe o programa. [Como funciona](../../../docs/index.html#tratamento-voz-limpador)

## Pontos de partida

**Rua**, **Vento** e **Multidão** (`street`, `wind`, `crowd`) só preenchem os campos, que continuam editáveis. Os valores são **provisórios**: foram acertados só com voz e ruído sintéticos e ainda falta conferi-los com gravações reais do usuário. São uma opção para começar, nunca o padrão. Os números vêm em `capabilities.finishing.voice.presets`.

## Trecho vence faixa

O `voice` do trecho substitui o da faixa inteiro; as partes não se somam. No campo **Neste trecho**:

| Opção | Pela API, no trecho |
|---|---|
| Seguir a faixa | sem `voice` |
| Ajuste próprio deste trecho | `voice` com as partes que valem |
| Sem tratamento, mesmo que a faixa tenha | `voice: {}` |

## Pela API

`settings.voice` em `finish-audio` (com `segmentId`) e em `mix-track` (com `trackId`), no [envelope de operações](../../../docs/index.html#api-acabamento-sequencia). Partes, limites e pontos de partida vêm em `capabilities.finishing.voice`. Num trecho aparado com automação de volume, mande `preserveClock: true` em `finish-audio` para não reiniciar o relógio das chaves.

```json
{ "op": "mix-track", "trackId": "audio", "settings": { "gain": 0, "pan": 0, "muted": false, "voice": { "lowCut": 40, "noise": 50 } } }
```

Com o limpador, troque `"noise": 50` por `"clean": 50`.

## Clipe num pedido só

No `clipforge.clip-montage`, `voice` fica na raiz (o clipe inteiro) e em cada item de `segments` (só o trecho), ao lado de `volume`. No trecho, `{}` desliga o do clipe. Volume e voz saem numa operação só. Em trecho mudo ou vídeo sem som, a resposta traz a nota `voice-without-sound` e o tratamento não é usado. [Campos](../../../docs/index.html#api-montagem-clipe)

```json
"voice": { "lowCut": 40, "noise": 50 },
"segments": [ { "startSeconds": 12, "endSeconds": 20, "voice": {} } ]
```

## Compare antes e depois

1. Aplique o lote. Em **Prévia e QC**, escolha **Tratamento de voz (A/B)** e uma janela de até 900 quadros com fala e com o barulho exposto. Dá para isolar uma faixa de áudio e um item. Janela sem tratamento é recusada.
2. Use **Ouvir** e troque entre **Antes** e **Depois**: os dois tocam juntos, no mesmo ponto e no mesmo volume. Com pouco som para medir, a tela avisa que os volumes não foram igualados. A igualação existe só nessa escuta.
3. Pela API, agende `mode: "voice-comparison"` e leia `/artifact`, `/voice-comparison/before` e `/voice-comparison/after`. [Contrato e rotas](../../../docs/index.html#api-comparacao-voz-sequencia)

Perguntas para quem ouve: a voz ficou abafada ou metálica? O «s» incomoda? Sobrou barulho demais? Medida e QC não substituem essa escuta; sem ela, diga que a avaliação ficou em aberto.
