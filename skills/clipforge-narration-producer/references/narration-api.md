# Narração pela API local

Conteúdo: [Motores e vozes](#motores-e-vozes) · [Quem é cada voz](#quem-é-cada-voz) · [Teste de voz sem produção](#teste-de-voz-sem-produção) · [Configuração da máquina](#configuração-da-máquina) · [Transcrição da narração](#transcrição-da-narração) · [Audição e aceite](#audição-e-aceite) · [Cenários reproduzíveis](#cenários-reproduzíveis).

Base padrão `http://127.0.0.1:5187/api`. Use `GET /narration-models` para IDs, versões, hashes e vozes disponíveis. As rotas abaixo estão sob `/production-projects/{productionProjectId}/narration`.

| Método | Recurso | Uso |
| --- | --- | --- |
| GET | base da narração | Roteiro efetivo, perfis, jobs, histórico, revisões, capacidades e bloqueios |
| POST | `/profiles` | Novo perfil a partir de um modelo instalado |
| POST | `/jobs?dryRun=true` | Validação e estimativa de reuso sem gravação |
| POST | `/jobs` | Agendar geração e receber o ID persistido do job |
| GET | `/revisions/{revisionId}` | Master, trechos, medições e decisões |
| GET | `/revisions/{revisionId}/audio` | WAV combinado com suporte a range |
| GET | `/revisions/{revisionId}/segments/{segmentId}/audio` | WAV individual |
| POST | `/revisions/{revisionId}/segments/{segmentId}/review` | Decisão humana por trecho |
| POST | `/revisions/{revisionId}/review` | Decisão humana do WAV combinado |
| GET | `/revisions/{revisionId}/transcript` | Palavras da transcrição Whisper do master, com índice e tempos |
| POST | `/revisions/{revisionId}/transcription` | Pede a transcrição de uma revisão sem transcrição (ou devolve a existente ou o job ativo) |

O perfil recebe `expectedScriptRevisionId`, `modelId` e `voice` (juntos, ou ambos omitidos para a voz padrão do idioma), `speed` de 0,7 a 1,3, `language` como `en-us`, `en-gb` ou `pt-br` (maiúsculas aceitas), `seed` e `style` opcionais e `actor` opcional. O perfil gravado preserva modelo, versão, hashes, voz, velocidade, idioma e, nas vozes de GPU, seed e estilo. A disponibilidade depende dos arquivos instalados na máquina.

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

| Código | Causa |
| --- | --- |
| `invalid_narration_profile` | Campos ausentes, idioma fora de `en-us`/`en-gb`/`pt-br`, `modelId` sem `voice` ou velocidade fora da faixa |
| `narration_model_unavailable` | Combinação modelo/voz não instalada |
| `narration_voice_unavailable` | Voz conhecida mas sem configuração (motivo na mensagem) |
| `narration_default_unavailable` | Sem voz padrão instalada para o idioma |
| `narration_language_unsupported` | A voz não fala o idioma pedido |
| `narration_language_mismatch` | O idioma do perfil difere do idioma do roteiro aprovado |
| `narration_speed_unsupported` | Velocidade diferente de 1,0 em voz de GPU |
| `narration_option_unsupported` | `seed` ou `style` em voz Kokoro |
| `narration_style_unsupported` | `style` em voz clonada |
| `invalid_narration_seed`, `invalid_narration_style` | Seed negativa; estilo vazio, longo ou com quebra de linha |

O job recebe `scriptRevisionId`, `profileId`, `expectedRevisionId` e `regenerateParagraphIds` opcional. Use `null` explícito para a base na primeira geração. A regeneração seletiva exige o mesmo perfil e roteiro da revisão atual. A seleção usa IDs de parágrafo, e a audição e as decisões usam IDs de trecho da revisão gerada. Pronúncias do glossário são aplicadas ao texto de síntese. Pausas são aplicadas durante a montagem do WAV completo.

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

`GET /revisions/{revisionId}/takes` lista as tomadas de cada parágrafo; ouça cada uma em `/revisions/{revisionId}/segments/{segmentId}/audio` com a revisão dela. Os outros parágrafos ficam com o mesmo arquivo. A revisão nova pede avaliação do trecho trocado e do master, e ganha outra transcrição. Um parágrafo entra em uma escolha só (`invalid_narration_paragraph`). Tomada de outro texto ou voz: `narration_take_mismatch`; a que já está em uso: `narration_take_current`; inexistente: `narration_take_not_found`.

## Teste de voz sem produção

Para ouvir uma voz pelo caminho oficial (mesmo motor, normalização, pós-processamento e fila) sem briefing, pesquisa nem roteiro. As rotas ficam em `/api/narration-tests`, fora de qualquer produção; na tela, «Ouvir uma voz (teste)» na lista de produções (`/production`).

| Método | Recurso | Uso |
| --- | --- | --- |
| POST | `/narration-tests` | Agenda o teste ([exemplo](../fixtures/narration-test.example.json)); pede `Idempotency-Key` |
| GET | `/narration-tests` | Os 50 mais novos |
| GET | `/narration-tests/{testId}` | `job`, `audio` (duração, loudness, pico, falas) e `transcript` |
| GET | `/narration-tests/{testId}/audio` e `/segments/{number}/audio` | WAV inteiro e de cada fala |
| DELETE | `/narration-tests/{testId}` | Apaga o teste e os áudios dele, sem volta; só a pedido do usuário |
| GET | `/narration-tests/{testId}/transcript` | Palavras do Whisper, se o pedido trouxe `transcribe: true` |

- `modelId`, `voice`, `language` e `texts` são obrigatórios: o teste não usa a voz padrão. De 1 a 30 falas, 600 caracteres cada, 6.000 no total. `speed`, `seed`, `style`, `pauseAfterMilliseconds` (padrão 500) e `actor` são opcionais, com as regras do perfil. Aqui a `seed` vale como escrita: não há revisões.
- Para comparar vozes, faça um teste por voz com as mesmas falas e a mesma `seed`. Entregue os áudios; quem escolhe é o usuário.
- O teste traz `kind: "test"` e não vira narração: não há aprovação, e o ID dele recebe `narration_test_not_allowed` da timeline, do render e da publicação. Escolhida a voz, crie o perfil na produção e gere a narração por lá; não copie o WAV do teste para uma peça.
- Cancele com `POST /jobs/{jobId}/cancel`. Falha ou cancelamento não deixa áudio. Para apagar, o teste precisa ter terminado (`narration_test_in_progress`) e nenhum áudio dele pode estar aberto (`narration_test_in_use`). Se a resposta se perdeu, reenvie com a mesma chave.
- `invalid_narration_test`: campo ausente ou fora da faixa. `invalid_narration_test_text`: falas vazias ou acima do limite. Os demais códigos são os do perfil.

## Configuração da máquina

Os caminhos da máquina (`Narration:PythonExecutable` do venv de narração, `Narration:Gpu:CloneReferenceWav` e `Narration:Gpu:CloneReferenceText` da voz clonada, e `Narration:ModelPath`/`VoicesPath` quando o Kokoro não está em `models/kokoro`) ficam em variáveis de ambiente do usuário (`Narration__PythonExecutable`, `Narration__Gpu__CloneReferenceWav`, ...), nunca no repositório; o procedimento está no `README.md`. A referência da voz do usuário fica fora do repositório. Se o catálogo listar `voxcpm2:clone-user` em `unavailableVoices`, informe o motivo ao operador e pare: não crie perfil com outra voz sem pedido.

## Transcrição da narração

Cada revisão publicada ganha um job `narration_transcribe`, criado na mesma transação da revisão e executado depois do job de narração, na reserva de fala (nunca ao lado de outra narração ou transcrição). O Whisper do pipeline transcreve o WAV master: inglês usa o modelo e o idioma de `Worker` (`small.en`, `en`); pt-BR usa `Narration:Transcription:PortugueseModel` com `pt` ou, sem ele, o `medium` já instalado, senão o `small`, com o roteiro como pista. Os modelos vêm do cache local do Hugging Face; nada é baixado, e, se falta um, `errorMessage` traz o comando que a pessoa roda para instalá-lo. Uma saída inválida não é consertada: é descartada, e a tentativa seguinte ouve o mesmo WAV (`docs/index.html#transcricao`).

- `revision.transcript` traz `status`, `transcriptRevisionId`, `jobId`, `language`, `model`, `wordCount` e `errorMessage`.
- A transcrição é imutável e única por revisão de narração. Repetir o job ou o pedido devolve a mesma.
- `GET /revisions/{revisionId}/transcript` devolve `words[]` com `index`, `text`, `startSeconds`, `endSeconds` e `probability`. Um documento de animação cita `narrationRevisionId`, `transcriptRevisionId` e o SHA-256 do `transcript.json` em `audio.narration`; sem transcrição, a validação acusa `audio.narration.transcript_missing`.
- `refused[]`, quando existe, diz que modelo teve a saída recusada antes desta e por quê.
- `speechCheck` é o que serve para saber se a voz disse o roteiro: as palavras de uma passada sem pista (`status: "checked"`, `model`, `words`). Com `status: "unchecked"`, leia `reason` e não diga que a fala foi conferida: `words[]` da transcrição pode trazer o roteiro no lugar do que foi dito.
- `GET /revisions/{revisionId}/spelling` propõe `captionFixes` para a legenda de uma animação: a grafia do roteiro onde a palavra casa e a passada sem pista não o contradiz. O que ela contradiz vai em `left`, para ouvir. `checked: false` diz que faltou essa passada. Não muda a transcrição.
- O texto do roteiro não decide tempo nenhum. O Whisper escreve números e numerais romanos como dígitos ("1947", "II"); normalize antes de comparar.

As escritas recebem `Idempotency-Key`. O histórico guarda `create_narration_profile`, `enqueue_narration`, `transcribe_narration`, `approve_narration_segment`, `reject_narration_segment`, `approve_narration` e `reject_narration`. Leia o resultado por ID antes de confirmar sucesso. Use `GET /jobs/{jobId}` para status e `POST /jobs/{jobId}/cancel` quando a pessoa pedir cancelamento. Jobs incompletos não promovem revisão. Se o resultado tiver sido gravado antes de uma interrupção, a retomada recupera a mesma revisão.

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
