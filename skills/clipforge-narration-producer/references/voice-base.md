# Base de referência da voz clonada

Para melhorar a voz pt-BR clonada: gravar uma base, medir e escolher a referência. Critérios e
métricas em `docs/index.html#animacao-voz`. Todos os comandos rodam da raiz do repositório com o
venv do projeto (`.venv\Scripts\python.exe -m worker.narration.voicebase ...`) e são locais: nunca
copie, mova, apague, faça commit ou push de nada de `voices/`.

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

## Preparo

1. `prepare` (base padrão `voices/pt-BR`) confere cada original e gera cópias novas em
   `preparado/<variante>/`; repetir reaproveita. Sai com erro quando há arquivo com formato,
   clipping ou texto em falta. Relate os erros e avisos ao usuário: regravar é com ele.
2. Variantes de fim, para o teste da medição: `--tail-mode silencio` (padrão, 300 ms),
   `--tail-mode seco`, `--tail-ms`, `--head-ms`, `--keep-final-breath`.
3. `--whisper` rascunha o texto que faltar e confere as referências com o Whisper (`small`, `pt`)
   pela fila da máquina. O Whisper erra: discordância é para o usuário ouvir, não para corrigir o texto.
4. O texto fica «para-revisar» até o usuário conferir, palavra por palavra, contra o áudio. Só então
   `review --user-words "<o que ele disse, literalmente>" referencias/neutro-v1.wav ...`. Nunca rode
   `review` sem essa fala do usuário. Mudar o `.txt` ou regravar o áudio volta para «para-revisar».
