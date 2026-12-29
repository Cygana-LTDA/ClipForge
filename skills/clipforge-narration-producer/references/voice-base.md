# Base de referência da voz clonada

Para melhorar a voz pt-BR clonada: gravar uma base, medir e escolher a referência. Critérios e
métricas em `docs/index.html#animacao-voz`. Todos os comandos rodam da raiz do repositório com o
venv do projeto (`.venv\Scripts\python.exe -m audio.narracao.voicebase ...`) e são locais: nunca
copie, mova, apague, faça commit ou push de nada de `voices/`.

Conteúdo: [Gravação](#gravação) · [Gravador comum](#gravações-feitas-com-um-gravador-comum) ·
[Preparo](#preparo) · [Medição](#medição-de-uma-candidata) · [Audição e escolha](#audição-e-escolha)

## Gravação

1. O texto do roteiro vem de uma fonte de frases (JSON `clipforge.voice-recording-script` v1) que
   **fica fora do Git**. `coverage --source <frases.json>` confere sons do pt-BR, numeração, teste
   reservado e estrangeirismos.
2. `roteiro --source <frases.json> --output <pasta>` gera `roteiro.md` (o que o usuário lê, com o
   nome de cada arquivo), `pronuncia.csv`, os `.txt` e `avaliacao-documento.json`. Nunca escreve por
   cima de um roteiro existente. O destino de trabalho do usuário é `voices/pt-BR/roteiro/`; quem
   coloca arquivos em `voices/` é o usuário, salvo pedido explícito.
3. Quem grava é o usuário. Estrutura de pastas em `voices/README.md`. Não grave, gere nem substitua
   áudio em nome dele.

## Gravações feitas com um gravador comum

Quando o usuário grava tudo com o Gravador do Windows (`Gravando (n).m4a`), sem nomes do roteiro:

```powershell
& .venv\Scripts\python.exe -m audio.narracao.voicebase import "<pasta das gravações>" `
  --output artifacts\<tarefa>\voz-sessao1 --script <roteiro.json> --files "Gravando.m4a" "Gravando (2).m4a"
```

- A pasta de origem é só leitura. Passe `--files` com a lista fechada quando ele ainda estiver gravando.
- As rodadas se somam: na seguinte, passe só os arquivos novos, com a mesma `--output`. O que já casou
  fica; uma regravação utilizável toma o lugar e a anterior vai para `anteriores/`.
- Quando o usuário disser qual arquivo é qual («a 38 é a nova referência neutra»), use
  `--assign "Gravando (38).m4a=referencias/neutro-v1.wav"`. Não use `--assign` por palpite seu.
- Leitura «um pouco mais forte» tem o mesmo texto da normal: o relatório separa pela ordem, confere pela
  energia e diz quando há dúvida. Repasse a dúvida, não a resolva.
- Quem casa arquivo e frase é o Whisper (`small`, `pt`, uma carga, pela fila), com a ordem como desempate.
- A saída tem o desenho de `voices/pt-BR` (`prepare --base <saída>` roda nela), com
  `relatorio-importacao.md`: serve, serve com ressalva ou regravar, por arquivo. Cópia alterada por fora
  não é sobrescrita.
- Só peça regravação pelo que o relatório marca como «regravar» (som cortado na borda, primeira
  palavra perdida ou última palavra que ninguém ouviu) ou pelas frases que faltam. Antes, olhe a borda na forma de onda; se
  é a última palavra, peça ao usuário que ouça o fim, porque o Whisper também se engana. Diferença de
  transcrição, volume, formato com perdas e filtro de ruído não pedem regravação.
- A importação não revisa texto nem aprova voz: o `.txt` continua «para-revisar».

## Preparo

1. `prepare` (base padrão `voices/pt-BR`) confere cada original e gera cópias novas em
   `preparado/<variante>/`; repetir reaproveita. Sai com erro quando há arquivo com formato,
   clipping ou texto em falta. Relate os erros e avisos ao usuário: regravar é com ele.
2. Variantes de fim, para o teste da medição: `--tail-mode silencio` (padrão, 300 ms),
   `--tail-mode seco`, `--tail-ms`, `--head-ms`, `--keep-final-breath`.
3. `--whisper` rascunha o texto que faltar e confere as referências com o Whisper (`small`, `pt`)
   pela fila da máquina, todos os arquivos numa carga só do modelo. O Whisper erra: discordância é para o usuário ouvir, não para corrigir o texto.
   A exceção é a **última palavra**: se ninguém a ouviu, a cópia não é gerada, porque o fim dela é
   cortado por essa palavra. Peça ao usuário que ouça o fim: se a palavra não estiver inteira, ele
   regrava; se estiver, a revisão do texto (item 4) libera a cópia no próximo `prepare`.
4. O texto fica «para-revisar» até o usuário conferir, palavra por palavra, contra o áudio. Só então
   `review --user-words "<o que ele disse, literalmente>" referencias/neutro-v1.wav ...`. Nunca rode
   `review` sem essa fala do usuário. Mudar o `.txt` ou regravar o áudio volta para «para-revisar».

## Medição de uma candidata

A candidata é uma cópia de `preparado/<variante>/referencias/` (ou `voices/pt-BR/clone-reference.24k.wav`,
a voz de hoje: meça-a como `atual`, é a linha de base). Gera pela API e pela fila, nunca direto no motor.

1. Não precisa de produção: sem `--project`, o comando gera por três
   [testes de voz](narration-api.md#teste-de-voz-sem-produção), um por semente. Com `--project <id>` usa uma
   produção pt-BR que já tenha `roteiro/avaliacao-documento.json` importado e aprovado pelo usuário. Os
   relatórios dos dois caminhos se comparam.
2. A revisão do texto vem antes: `evaluate` recusa gravação da base sem `review`, em qualquer `--base`.
   Não contorne com `--experimental`, cópia do arquivo ou outro gerador: peça a revisão ao usuário.
   `evaluate --reference <wav> --label <nome>` sem `--apply` mostra o plano e as
   variáveis `Narration__Gpu__...` com que a API precisa ser iniciada para essa candidata.
3. Com a API iniciada assim, repita com `--apply` (usa a GPU: 20 frases por 3 sementes). O comando
   recusa começar se o hash da voz no catálogo não for o da candidata. Interrompeu: `--resume <pasta>`
   reusa as chaves. Job que falhou: execução nova. Agente: `--agent-run-id <id> --skill-version <versão do
   SKILL.md>`, os dois juntos, para a auditoria da API. Se o Whisper escreve certo de outro jeito, passe
   `--equivalences <json>` com `{"9h30": "nove e meia"}` (grafia ouvida: grafia esperada), a mesma lista
   para todas as candidatas.
4. Sai em `voices/pt-BR/avaliacao/<data>-<nome>/` (`relatorio.json`, `relatorio.md`, `audio/`).
   `compare <relatorio.json>...` junta candidatas na mesma tabela.

Variar um fator por vez para as hipóteses em aberto: fim com silêncio × corte seco
(`--tail-mode`); inspiração no fim × sem (`--keep-final-breath`); texto exato × com uma palavra
errada (cópia do par, `.txt` alterado, `--experimental`); referência de 15 s × 25 s; `--cfg 1.7` × `2.0`
(a API também precisa de `Narration__Gpu__VoxCpm__CfgValue`). A similaridade de locutor fica
«modelo não autorizado»: nenhum verificador é baixado sem o usuário pedir.

## Audição e escolha

Audição curta, quando o usuário só quer dizer qual soa melhor:

```powershell
& .venv\Scripts\python.exe -m audio.narracao.voicebase blind pairs --baseline <atual>\relatorio.json `
  --style neutro=<neutro>\relatorio.json --style anuncio=<anuncio>\relatorio.json --open
```

Até 8 pares na página `ouvir/index.html` (entregue só ela; a `chave/` fica). Diga quantas falas foram
descartadas de cada lado. «Palavra errada» é o que o Whisper ouviu, que também erra.

Audição com notas, para escolher a referência por estilo:

1. `blind make <relatorio.json>...` (a `atual` entre eles) monta `avaliacao/cegas/<painel>/ouvir/`
   (nomes aleatórios, `index.html` e `notas.csv`) e a `chave/` à parte. Entregue **só** a pasta
   `ouvir/`; quem ouve não recebe os relatórios.
2. O usuário (e, se ele quiser, outros nativos de pt-BR) dá notas de 1 a 5 e salva o CSV. Não
   preencha nota por ninguém.
3. `blind join --key <chave.json> <notas.csv>...` recomenda por estilo a melhor nota que não piora
   WER, inspiração nem começos copiados em relação à `atual` (empate fica com a `atual`).
4. Apresente a tabela e pergunte. O resultado nunca é uma aprovação: trocar a referência da voz é
   decisão do usuário, registrada só com as palavras dele, e muda o perfil de voz (narrações antigas
   continuam com a voz antiga).
