# Narração pela API local

Conteúdo: [Ordem do trabalho](#ordem-do-trabalho) · [Motores e vozes](#motores-e-vozes) · [Quem é cada voz](#quem-é-cada-voz) · [Teste de voz sem produção](#teste-de-voz-sem-produção) · [Configuração da máquina](#configuração-da-máquina) · [Transcrição da narração](#transcrição-da-narração) · [Audição e aceite](#audição-e-aceite) · [Cenários reproduzíveis](#cenários-reproduzíveis).

As rotas ficam em `/api/production-projects/{id}/narration`, `/api/narration-models` e `/api/narration-tests`. Para que serve cada uma, o que recebe e responde: [como achar uma rota](../../rotas-da-api.md), com `^/api/.*narration`. Abaixo, um endereço que começa em `/revisions` continua o da produção.

## Ordem do trabalho

1. **Estado.** A leitura da narração traz roteiro em vigor, perfis, jobs, revisões e, em `blockers`, o que falta.
2. **Perfil.** Envie `modelId` e `voice` juntos. Sem os dois, vale a voz padrão do idioma. `speed` é obrigatório, de 0,7 a 1,3. `language` é `en-us`, `en-gb` ou `pt-br`. O perfil guarda modelo, hashes, voz, velocidade e idioma e, nas vozes de GPU, seed e estilo.
3. **Prévia.** Peça o job com `dryRun=true`: ele valida e estima o reuso sem gravar.
4. **Job.** Na primeira geração, envie `expectedRevisionId` como `null` explícito. Para refazer só alguns parágrafos, o perfil e o roteiro têm de ser os da revisão atual. A seleção usa IDs de parágrafo; a audição e as decisões usam IDs de trecho da revisão gerada.
5. **Depois do job:** [transcrição](#transcrição-da-narração) e [audição](#audição-e-aceite).

Toda escrita leva o cabeçalho `Idempotency-Key`, que o registro das rotas não mostra. Leia o resultado por ID antes de confirmar sucesso. Cancele com `POST /api/jobs/{jobId}/cancel` quando a pessoa pedir. Um job incompleto não promove revisão; se o resultado foi gravado antes de uma interrupção, a retomada recupera a mesma.

As pronúncias do glossário entram no texto de síntese, e as pausas, na montagem do WAV completo.

## Motores e vozes

| Motor | `modelId` | Vozes | Idiomas | Estilo |
| --- | --- | --- | --- | --- |
| Kokoro (CPU) | `kokoro-fp32` | `am_michael` e as demais do catálogo | `en-us`, `en-gb` | não |
| VoxCPM2 (GPU) | `voxcpm2-clone` | `voxcpm2:clone-user` (padrão pt-BR) | `pt-br` | não |
| VoxCPM2 (GPU) | `voxcpm2-design` | `voxcpm2:designed-ptbr` | `pt-br` | sim |
| Qwen3-TTS 1.7B (GPU) | `qwen3-tts-1.7b-customvoice` | `qwen:ryan`, `qwen:aiden` | `en-us`, `en-gb` | sim |
| Qwen3-TTS 1.7B (GPU) | `qwen3-tts-1.7b-voicedesign` | `qwen:designed-ptbr` | `pt-br` | sim |
| Qwen3-TTS 1.7B (GPU) | `qwen3-tts-1.7b-base` | `qwen:clone-user` | `pt-br` | não |

- `GET /narration-models` lista só o que está instalado e verificado. Na primeira leitura da máquina, a API confere os arquivos de todas as vozes (SHA-256 de vários GB) e só então responde; o resultado fica gravado e as próximas são imediatas. Com `?wait=false`, ela responde em até uns 2 s: o modelo ainda em conferência vem com `checking: true` e as vozes em `unavailableVoices`, e a conferência segue sozinha. `unavailableVoices` explica por que uma voz não pode ser usada (por exemplo, clone sem `Narration:Gpu:CloneReferenceWav`/`CloneReferenceText`); `defaultVoices` marca a voz padrão de cada idioma (`Narration:DefaultVoices`).
- As vozes de GPU usam velocidade 1,0. O ritmo vem da pontuação e, nas vozes com estilo, de `style` (até 300 caracteres, uma linha). Clones seguem só a referência.
- `seed` (inteiro ≥ 0, padrão 1) fixa a tomada: a revisão N usa `seed + N − 1`. A mesma seed reproduz o mesmo PCM. Kokoro não aceita `seed` nem `style`.
- Texto pt-BR passa pelo normalizador antes da síntese: números, datas, horas, moeda, porcentagem, unidades, ordinais e siglas viram extenso. Escreva números como dígitos; não soletre siglas à mão.
- Pausas entre frases: 150–300 ms conforme a pontuação; entre parágrafos, a pausa da montagem. Nas vozes de GPU o master ainda recebe passa-altas de 80 Hz, de-esser leve e room tone em −62 dBFS com a seed da tomada, antes do loudnorm.
- O idioma do perfil precisa ser o do roteiro aprovado: perfis `en-us`/`en-gb` narram roteiros `en`; perfis `pt-br` narram roteiros `pt-BR` (`clipforge.script-import` v2, briefing `clipforge.production-brief` v2). Caso contrário a API responde `narration_language_mismatch`.
- O catálogo também traz `supportsSeed` (vozes de GPU) e `supportsStyle` (vozes de GPU com instrução de estilo), que o Studio usa para mostrar os campos.

Uma recusa diz a causa e o que enviar. Modelo ou voz que não está disponível nesta máquina não se resolve com outra voz: pare e conte ao usuário.

## Quem é cada voz

O que o código, a configuração e o catálogo dizem. Onde está «não sei», ninguém escreveu: gere um [teste](#teste-de-voz-sem-produção) e deixe o usuário ouvir, em vez de descrever a voz.

| Voz | Idioma | Sexo | Idade | De onde vem |
| --- | --- | --- | --- | --- |
| `voxcpm2:clone-user`, `qwen:clone-user` | português do Brasil | o da pessoa | a da pessoa | gravação do próprio usuário; só narra quando ele pede |
| `voxcpm2:designed-ptbr`, `qwen:designed-ptbr` | português do Brasil | homem | uns 30 anos | descrição escrita na configuração: narrador brasileiro, sotaque de São Paulo, tom médio para grave |
| `qwen:ryan`, `qwen:aiden` | inglês | não sei | não sei | vozes prontas do Qwen3-TTS |
| Kokoro `af_…` | inglês americano | mulher | não sei | o prefixo do nome diz idioma e sexo |
| Kokoro `am_…`, como `am_michael` | inglês americano | homem | não sei | idem |
| Kokoro `bf_…` | inglês britânico | mulher | não sei | idem |
| Kokoro `bm_…` | inglês britânico | homem | não sei | idem |

Não há voz de mulher em português, voz de criança nem outro idioma.

**O que `style` muda.** Vale nas vozes desenhadas, em `qwen:ryan` e em `qwen:aiden`. Diz o jeito de falar: calmo, animado, sussurrado. Na voz desenhada ele entra depois da descrição, que pede para a pessoa continuar a mesma. Não é o caminho para trocar sexo, idade ou sotaque, e não há garantia do que sai. Clones e Kokoro o recusam. Outra `seed` dá outra tomada.

**A voz desenhada muda pela configuração.** O texto em inglês de `Narration:Gpu:DesignedVoiceDescription` (`appsettings.json`, ou a variável `Narration__Gpu__DesignedVoiceDescription`, até 2.000 caracteres) descreve a pessoa, e outro texto faz outra voz em português, sem mudar código. Conte antes:

- é uma descrição por vez, a mesma para as duas vozes desenhadas;
- os perfis feitos com a descrição anterior param de gerar: a API confere o hash da voz. As narrações prontas continuam;
- mudar a configuração da máquina e reiniciar a API é decisão do usuário;
- uma voz descrita não foi ouvida por ninguém: teste antes de prometer.

Um nome novo na lista, com as outras vozes no lugar, é mudança de código.

### Testar outra descrição e voltar

1. **Teste longe da API do usuário.** Suba outra, com banco vazio, que nasce com a descrição nova. A dele não muda nem reinicia:

   ```powershell
   $env:Narration__Gpu__DesignedVoiceDescription = '<a pessoa descrita em inglês>'
   .venv\Scripts\python.exe scripts/dev_server.py api --port 5199 --minutes 60
   ```

   Noutro terminal, gere as falas com `composer.py voice-test … --voice voxcpm2-design/voxcpm2:designed-ptbr --api http://127.0.0.1:5199` ([exemplo](../../clipforge-animation-composer/references/narration.md#escolher-a-voz)). Os WAVs ficam em `--out`. Para outra descrição, feche a API, troque o texto e suba de novo. Fechar o terminal desfaz tudo.
2. **O usuário ouviu e escolheu.** Guarde antes o texto que vale na API dele: o da variável, se ela existir, senão o do `appsettings.json`. Com o sim dele, ponha o novo na variável e reinicie a API.
3. **Voltar.** Tire a variável, e volta a valer o `appsettings.json`; ou reponha o texto guardado, igual letra por letra. Reinicie. Os perfis antigos voltam a gerar, e os feitos com a outra descrição param.

**Pediram uma voz que não existe?** Diga que não existe e ofereça, para o usuário escolher:

1. a mais próxima da tabela, num teste curto com a fala do vídeo. Para voz de mulher em português isso quase não atende: fora o clone do usuário, só há a voz desenhada, que é de homem de uns 30 anos. Diga isso e ofereça logo a segunda;
2. [outra descrição para a voz desenhada](#testar-outra-descrição-e-voltar), quando o idioma é português;
3. a gravação de uma pessoa que concorde; o vídeo que recebe gravação é o de [história](../../clipforge-story-animation/references/voz-e-som.md#1-conseguir-as-falas) ou o gravado, não a produção narrativa;
4. contar sem voz, se o tipo de vídeo deixar.

Voz de pessoa real só com a gravação e o sim dela, nunca de criança, e nunca a partir de áudio de um serviço que proíba isso. Para comparar candidatas às cegas antes de pedir uma voz nova no código, há o [teste dos benchmarks](../../clipforge-animation-benchmarks/references/voice-workflow.md).

### Tomadas de um parágrafo

O áudio de cada parágrafo de cada revisão fica guardado. O job aceita, junto ou no lugar de `regenerateParagraphIds`:

- `seeds`: `[{ "paragraphId", "seed" }]`, a semente só daquele parágrafo; vale também na primeira geração;
- `takes`: `[{ "paragraphId", "segmentId" }]`, para usar de novo uma tomada, sem gerar fala.

`GET /revisions/{revisionId}/takes` lista as tomadas de cada parágrafo; ouça cada uma com a revisão dela. Os outros parágrafos ficam com o mesmo arquivo. A revisão nova pede avaliação do trecho trocado e do master, e ganha outra transcrição. Um parágrafo entra em uma escolha só, e a tomada precisa ser do mesmo texto e da mesma voz.

## Teste de voz sem produção

Para ouvir uma voz pelo caminho oficial (mesmo motor, normalização, pós-processamento e fila) sem briefing, pesquisa nem roteiro. As rotas ficam em `/api/narration-tests`, fora de qualquer produção; na tela, «Ouvir uma voz (teste)» na lista de produções (`/production`).

- **O pedido** ([exemplo](../fixtures/narration-test.example.json)) leva `Idempotency-Key`. `modelId`, `voice`, `language` e `texts` são obrigatórios: o teste não usa a voz padrão. De 1 a 30 falas, 600 caracteres cada, 6.000 no total. `speed`, `seed`, `style`, `pauseAfterMilliseconds` (padrão 500) e `actor` são opcionais, com as regras do perfil. Aqui a `seed` vale como escrita: não há revisões. Para ter as palavras do Whisper, peça `transcribe: true` ao criar.
- Para comparar vozes, faça um teste por voz com as mesmas falas e a mesma `seed`. Entregue os áudios; quem escolhe é o usuário.
- O teste traz `kind: "test"` e não vira narração: não há aprovação, e a timeline, o render e a publicação recusam o ID dele. Escolhida a voz, crie o perfil na produção e gere a narração por lá; não copie o WAV do teste para uma peça.
- A lista mostra os 50 testes mais novos. Falha ou cancelamento não deixa áudio. Se a resposta se perdeu, reenvie com a mesma chave.
- **Apagar** não tem volta: só a pedido do usuário, com o teste terminado e nenhum áudio dele aberto.

## Configuração da máquina

Os caminhos da máquina (`Narration:PythonExecutable` do venv de narração, `Narration:Gpu:CloneReferenceWav` e `Narration:Gpu:CloneReferenceText` da voz clonada, e `Narration:ModelPath`/`VoicesPath` quando o Kokoro não está em `models/kokoro`) ficam em variáveis de ambiente do usuário (`Narration__PythonExecutable`, `Narration__Gpu__CloneReferenceWav`, ...), nunca no repositório; o procedimento está no `README.md`. A referência da voz do usuário fica fora do repositório. Se o catálogo listar `voxcpm2:clone-user` em `unavailableVoices`, informe o motivo ao operador e pare: não crie perfil com outra voz sem pedido.

## Transcrição da narração

Cada revisão publicada ganha um job `narration_transcribe`, criado na mesma transação da revisão e executado depois do job de narração, na reserva de fala (nunca ao lado de outra narração ou transcrição). O Whisper do pipeline transcreve o WAV master: inglês usa o modelo e o idioma de `Worker` (`small.en`, `en`); pt-BR usa `Narration:Transcription:PortugueseModel` com `pt` ou, sem ele, o `medium` já instalado, senão o `small`, com o roteiro como pista. Os modelos vêm do cache local do Hugging Face; nada é baixado, e, se falta um, `errorMessage` traz o comando que a pessoa roda para instalá-lo. Uma saída inválida não é consertada: é descartada, e a tentativa seguinte ouve o mesmo WAV (`docs/index.html#transcricao`).

- A transcrição é imutável e única por revisão de narração. Repetir o job ou o pedido devolve a mesma.
- Um documento de animação cita `narrationRevisionId`, `transcriptRevisionId` e o SHA-256 do `transcript.json` em `audio.narration`; sem transcrição, a validação acusa `audio.narration.transcript_missing`.
- `refused[]`, quando existe, diz que modelo teve a saída recusada antes desta e por quê.
- `speechCheck` é o que serve para saber se a voz disse o roteiro: as palavras de uma passada sem pista (`status: "checked"`, `model`, `words`). Com `status: "unchecked"`, leia `reason` e não diga que a fala foi conferida: `words[]` da transcrição pode trazer o roteiro no lugar do que foi dito.
- `GET /revisions/{revisionId}/spelling` propõe `captionFixes` para a legenda de uma animação: a grafia do roteiro onde a palavra casa e a passada sem pista não o contradiz. O que ela contradiz vai em `left`, para ouvir. `checked: false` diz que faltou essa passada. Não muda a transcrição.
- O texto do roteiro não decide tempo nenhum. O Whisper escreve números e numerais romanos como dígitos ("1947", "II"); normalize antes de comparar.

## Audição e aceite

1. Abra **Narração** na produção. Mostre voz, versão de modelo, trechos atuais e, para regeneração, a gravação anterior do mesmo parágrafo.
2. Confira pronúncia de nomes e siglas, clareza, ritmo e diferença de volume audível. Compare a montagem nos limites entre trechos. A normalização do master usa alvo de −16 LUFS e mede true peak.
3. Encaminhe a decisão para o operador. A API recebe `decision` como `approved` ou `rejected`, `confirmed: true` e `reason` opcional. A aprovação final exige todos os trechos aprovados. A nova geração preserva decisões anteriores de trechos reutilizados com os mesmos bytes, roteiro e perfil. Regeneração forçada exige nova avaliação do trecho e do master.
4. Confira o `effectiveApprovedRevisionId` depois da decisão humana. A alteração das revisões correntes de origem ou de narração pode tornar uma aprovação histórica sem liberar uso corrente.

## Cenários reproduzíveis

- Em sandbox, crie uma produção com briefing, pesquisa e roteiro sintéticos aprovados. Simule o payload da [primeira geração](../fixtures/enqueue-narration.example.json) com IDs do sandbox. Rode a prévia e confirme que o job ainda não foi criado.
- Envie a geração com chave, aguarde a conclusão e repita a chamada. A auditoria deve mostrar um job e um resultado. Reinicie a API e leia master e trechos com os mesmos IDs.
- Regere um parágrafo, compare o hash dos demais e confirme que o áudio anterior ainda pode ser ouvido. Cancele outro job e confirme que a revisão atual é a mesma.
- Rejeite em sandbox um ID de parágrafo que pertence a outro roteiro. Verifique o erro sem job adicional. As decisões em sandbox servem para exercitar o fluxo.
