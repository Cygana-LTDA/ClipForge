# Changelog

## 1.14.2 (2027-01-01)

- **O manual das rotas saiu (2027-01-01).** `references/narration-api.md` ganhou a ordem do trabalho e perdeu as tabelas de endereços e de códigos de erro: a API diz as duas coisas. Para que serve cada rota se procura em [`rotas-da-api.md`](../rotas-da-api.md).

## 1.14.1 (2026-12-29)

- Voz de mulher em português: a «mais próxima» é de um homem, e o texto diz que quase não atende. Novo: [testar outra descrição e voltar](references/narration-api.md#testar-outra-descrição-e-voltar), sem mexer na API do usuário.

## 1.14.0 (2026-12-29)

- [Quem é cada voz](references/narration-api.md#quem-é-cada-voz): idioma, sexo, idade e origem, com «não sei» onde ninguém escreveu; o que `style` muda; a voz desenhada, que muda pela configuração, e não só pelo código; e o que oferecer quando a voz pedida não existe.

## 1.13.0 (2026-12-29)

- Diz o que não faz: não há como acrescentar uma voz sem mudar o código. A versão que vai na autoria é lida do cabeçalho. O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **A narração mudou de pasta (2026-12-28).** `references/voice-base.md`: o comando é `python -m audio.narracao.voicebase`; nada muda nas vozes nem nas tomadas gravadas. No `evaluate`, um agente passa `--agent-run-id` e `--skill-version` juntos: o programa não lê mais a versão neste `SKILL.md`.

- **Tomadas e transcrição em português (2026-12-28).** `references/narration-api.md`: semente por parágrafo (`seeds`), volta a uma tomada (`takes`, `GET …/takes`), grafia do roteiro para a legenda (`GET …/spelling`), `medium` em português quando já instalado e nova tentativa de uma transcrição inválida (`refused`), conferência da fala por uma passada sem pista (`speechCheck`) e modelo que falta com o comando que o instala.

- **1.12.1 (2026-12-23, lista de vozes sem espera).** `references/narration-api.md`: a primeira leitura de `GET /narration-models` confere os arquivos das vozes; `?wait=false` responde logo, com `checking` no que falta. `actor.skillVersion=1.12.1`.

- **1.12.0 (2026-12-23, apagar teste e ritmo da voz).** `references/narration-api.md`: `DELETE /narration-tests/{testId}`. Criado o perfil, `GET /script` traz `voiceDuration`, a duração do roteiro pelo ritmo daquela voz. `actor.skillVersion=1.12.0`.

- **1.11.0 (2026-12-23, teste de voz).** `references/narration-api.md`: ouvir uma voz sem produção (`/narration-tests`, contrato `clipforge.narration-test`), que timeline, render e publicação recusam; `fixtures/narration-test.example.json`. Regra nova: a voz clonada é do usuário e só narra quando ele pede, para um vídeo dele. `references/voice-base.md`: `evaluate` sem `--project`, `--equivalences`, Whisper em lote e recusa quando falta a última palavra. `actor.skillVersion=1.11.0`.

- **1.10.0 (2026-12-23).** Voz, estilo e velocidade vêm da ficha do canal ou da escolha do usuário; a voz padrão do idioma é só o que a API usa sem escolha. `actor.skillVersion=1.10.0`.

- **1.9.1 (2026-12-21, cópia antiga de referência regravada).** A regravação leva junto as cópias preparadas para `anteriores/`, e o `evaluate` recusa cópia substituída ou fora do manifesto da base. `actor.skillVersion=1.9.1`.

- **1.9.0 (2026-12-21, audição curta e trava da revisão).** `references/voice-base.md`: `voicebase blind pairs` (até 8 pares A/B numa página) e `evaluate` recusa gravação sem texto revisado em qualquer `--base`. `actor.skillVersion=1.9.0`.

- **1.8.0 (2026-12-21, rodadas de gravação somadas).** `references/voice-base.md`: cada rodada do `voicebase import` recebe só os arquivos novos, a regravação guarda a anterior, `--assign` para o que o usuário indicar e dúvida entre leitura normal e forte. `actor.skillVersion=1.8.0`.

- **1.7.0 (2026-12-21, importação de gravações comuns).** `references/voice-base.md`: `voicebase import` casa arquivos numerados com o roteiro pelo Whisper, aplica ganho linear e relata o que serve; só pede regravação pelo que o áudio prova. `actor.skillVersion=1.7.0`.

- **1.6.0 (2026-12-21, audição às cegas).** `references/voice-base.md`: `voicebase blind make` e `join`, com a regra de escolha; recomendação, nunca aprovação. `actor.skillVersion=1.6.0`.

- **1.5.0 (2026-12-21, medição da referência).** `references/voice-base.md`: `voicebase evaluate` (gera pela API, mede WER, ritmo, inspiração e começos copiados) e `compare`. `actor.skillVersion=1.5.0`.

- **1.4.0 (2026-12-21, preparo da base de voz).** `references/voice-base.md`: `voicebase prepare` (conferência dos originais e cópias em 24 kHz) e `review`, só com as palavras do usuário. `actor.skillVersion=1.4.0`.

- **1.3.0 (2026-12-21, base de referência da voz).** `references/voice-base.md`: roteiro de gravação gerado e conferido (`voicebase coverage` e `roteiro`). `actor.skillVersion=1.3.0`.

- **1.2.1 (2026-12-18, reestruturação das Skills).** «Regras que não mudam» no `SKILL.md`: pesos fixados e conferidos, sem download em job, a referência de voz só em `voices/pt-BR/` e a transcrição como autoridade temporal. Essas regras saíram do `AGENTS.md`. `actor.skillVersion=1.2.1`.

- **1.2.0 (2026-12-11, F4 "Tempo").** Transcrição automática e pt-BR de ponta a ponta.
  - `references/narration-api.md`: job `narration_transcribe`, `revision.transcript`, `GET /transcript`, `POST /transcription`, modelo Whisper por idioma, `supportsSeed`/`supportsStyle` no catálogo, o fim da limitação do roteiro só em inglês (roteiro e briefing v2 aceitam `pt-BR`) e a configuração da máquina por variáveis de ambiente.
  - `SKILL.md`: aguarda a transcrição, guarda o `transcriptRevisionId` e relata ID, modelo, palavras e WER; `actor.skillVersion=1.2.0`.

- **1.1.0 (2026-12-11, F4 voz de `docs/motor-animacao.md`).** Motores de GPU e pt-BR.
  - `references/narration-api.md`: idioma `pt-br`, tabela de motores e vozes (Kokoro, VoxCPM2 clone e desenhada, Qwen3-TTS CustomVoice, VoiceDesign e clone), voz padrão por idioma com `modelId`/`voice` omitidos, `seed` e `style` do perfil, normalização pt-BR, pausas, pós-processamento das vozes de GPU, a limitação do roteiro só em inglês e os novos códigos de erro.
  - `SKILL.md`: mostra seed e estilo no perfil, usa a voz padrão do idioma e relata motor, voz e seed; `actor.skillVersion=1.1.0`.

- **1.0.0.** Primeira versão: perfis Kokoro em inglês, jobs, regeneração seletiva e audição humana.
