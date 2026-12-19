# Pendências

Lista viva das pendências do ClipForge que ainda não foram resolvidas. Quando uma
pendência for resolvida, apague o item daqui no mesmo commit que a resolve; o
histórico fica no Git. Itens novos entram na seção da sua área.

## Cenário 3D

O módulo está implementado até a F5 (arquitetura e contratos em `docs/index.html`,
seção `cenario-3d`; uso na Skill `skills/clipforge-scene3d`). A F4 (cartão com câmera
em movimento) não foi feita e depende da decisão abaixo; não há F6.

### Sem depender do usuário

1. **Catálogo dos assets novos.** 64 assets do Poly Haven e 4 materiais do ambientCG,
   todos CC0, já baixados e conferidos (MD5 da API do Poly Haven; zips do ambientCG
   íntegros) em `%USERPROFILE%\.cache\clipforge\scene3d-assets\`. Os pacotes
   originais ficam em `%USERPROFILE%\.cache\clipforge\downloads-originais\2026-12-18\`.
   Falta registrá-los no `scene3d/library/library.json` (licença, SHA-256 de cada
   arquivo, escala, tamanho, `tile`, orçamento em 2k equivalentes e triângulos).
   Marcar «tem texto» nos que mostram marca ou escrita: caixa registradora,
   micro-ondas, alarme de incêndio, fogão, pote plástico, relógio de parede, extintor,
   caixa de papelão e objetos de mesa.
2. **Sala do rack com os assets novos.** Refazer a sala do piloto com forro, piso,
   dutos, carrinho de ferramentas, caixas, lixo e objetos de mesa, e mostrar o antes e
   depois ao usuário.
3. **Cenários a partir de roteiros.** Kits novos de sala (escritório, reunião,
   recepção, copa, depósito, sala de estar ou home office, loja, corredor) e a Skill
   `clipforge-scene3d` levando o roteiro a salas, objetos e eventos.
4. **Medições do agendador.** Os renders narrativo, de revisão e de remix da API não
   foram medidos (só o de corte e o de motion); o `whisper-script` segue contando como
   máquina inteira porque o modelo `medium` não está no cache (baixá-lo pede o OK do
   usuário).
5. **Tempos das prévias.** A previsão do EEVEE da F0 ficou baixa para salas reais
   (~55 s medidos contra 31 s previstos na primeira sessão); o N5 levou 7,5 s por
   quadro contra 6,1 s na F0, com outra sala. Rever a tabela da F0 com salas reais.
6. **Fixture do N5.** `sala-servidor.json` reenquadra a sala e não tem câmera: sai sem
   matte e sem sombra.

### Decisões e material do usuário

1. **Pesos do RVM** (`rvm_mobilenetv3_fp32.onnx`, ~15 MB, release v1.0.0 do
   RobustVideoMatting no GitHub; o SHA-256 está no `matte.py`): sem eles, o vídeo de
   teste não é recortado. O vídeo já está em
   `%USERPROFILE%\.cache\clipforge\scene3d-video-teste\` (Pexels 7413802, homem de pé
   de corpo inteiro, 1080×1920, 9 s), para testar borda, luz e sombra de contato.
2. **F4.** Rever a prancha cartão × camada e decidir se o cartão com câmera em
   movimento entra; no teste da F2 o cartão não foi melhor que a camada.
3. **Aceite da peça do piloto (N6).** Depois da sala com os assets novos e da voz
   melhorada. A entrega N7 só roda com essa aprovação, que nunca é simulada.
4. **Texto do piloto.** Continua provisório.
5. **Aceites 2, 3, 7 e 8 da F1.5.** Dependem de um render real acompanhado pelo
   usuário.
6. **Assets com marca ou texto.** Textura nova ou uso só longe da câmera: a regra do
   módulo proíbe marca de terceiros legível na peça.

## Voz clonada

Guia para o usuário gravar mais amostras da própria voz e lista das correções de áudio
que ainda esperam a decisão dele. A voz pt-BR da narração é o clone `voxcpm2:clone-user`
(VoxCPM2 na GPU), feito hoje a partir de **uma única referência** em `voices/pt-BR/`
(gitignorado). As regras de pesos fixados, perfil de voz e transcrição estão no
`AGENTS.md` e em `voices/README.md`.

### O que está errado hoje

Medido na narração do piloto do Cenário 3D (análise numérica, sem audição):

- **A respiração repetida tem causa medida.** Todos os trechos de uma revisão usam a mesma
  seed, e o motor volta a ela a cada frase. Com o mesmo contexto de clonagem, o começo de
  cada trecho segue o mesmo caminho. Quando o modelo inspira antes de falar, a inspiração
  sai idêntica: dois parágrafos do piloto começam com a mesma forma de onda (correlação
  0,98).
- **Trechos curtos demais.** O compositor cria um parágrafo por frase, sem pausa. Trechos de
  1,7 a 2,1 s deixam o modelo instável, e é daí que vêm as palavras «bugadas».
- **Nada tira a respiração depois.** O corte de silêncio atua abaixo de −50 dBFS e a
  respiração fica perto de −43 dBFS. A cadeia de voz do anúncio (redução de ruído, gate,
  compressor), feita para microfone real, ainda a realça 2 a 4 dB.
- **Texto:** as reticências provocam hesitação e respiração, e estrangeirismos como «rack»
  não têm tratamento.

### Correções sem gravar (pendentes: esperam o OK do usuário)

Mexem na narração (`worker/narration`, API e compositor do motor de animação), fora do
módulo Cenário 3D. Ficam paradas até o usuário autorizar.

| # | Mudança | Ganho | Custo |
|---|---|---|---|
| A1 | Seed diferente por parágrafo e por frase, ainda reproduzível (hash da seed da tomada com o número do parágrafo e o índice da frase). | Acaba com as respirações copiadas. | Poucas horas; `PipelineVersion` 2 e testes. |
| A2 | Juntar frases em trechos de 3 a 8 s de fala e pausar de 400 a 700 ms entre parágrafos. | Trechos estáveis, menos palavras bugadas, respiro real entre ideias. | 1 a 2 h no compositor e na Skill. |
| A3 | Evitar «…» no roteiro e usar o glossário do roteiro para estrangeirismos; depois, um léxico pt-BR de anglicismos. | Menos hesitação; pronúncia controlada. | Glossário: zero código. Léxico: algumas horas. |
| A4 | Atenuar de 10 a 15 dB, ou remover, a inspiração antes da primeira fala; um banco de respirações (não uma só) se a respiração artificial for ligada. | Controle direto do sintoma. | Meio dia, sem GPU. |
| A5 | Rodada A/B de parâmetros pela fila: cfg 2,0 × 1,7, 10 × 16 × 20 passos, fp16 × bf16, 3 seeds; audição cega e WER do Whisper. | Mais nitidez e menos falhas. | Cerca de 1 min de GPU por variante. Valores novos criam outro perfil de voz. |
| A6 | Cadeia de voz própria para narração sintética no anúncio (sem redução de ruído, gate desligado ou mais baixo). | Respiração não realçada. | 1 a 2 h, testada por A/B. |
| A7 | Cópia nova da referência com a respiração do meio atenuada. | Pode reduzir respirações geradas. | Mínimo, mas cria outra voz: só se o usuário decidir ouvindo. |

A1, A2 e A3 juntas resolvem o grosso. A4 e A5 refinam.

### Roteiro de gravação

Serve para trocar a referência e criar uma voz por estilo agora e, sem regravar, para um
ajuste fino (LoRA) no futuro.

#### Quanto gravar

- Cerca de **15 min de fala** em ~150 frases de 4 a 15 s (mínimo: 10 min e 100 frases).
- **6 referências** de 15 a 20 s, uma por estilo, lidas de um texto contínuo.
- **15 a 20 respirações** isoladas (pela boca e pelo nariz, curtas e médias).

#### Estilos (~25 frases cada)

1. **Neutro/narrativo:** ritmo de conversa, 140 a 160 palavras por minuto.
2. **Animado:** «sorriso na voz», um pouco mais rápido, sem gritar.
3. **Sério/explicativo:** mais lento e grave, pausa antes da informação-chave.
4. **Pergunta:** perguntas reais, com subida natural no fim.
5. **Ênfase:** uma palavra marcada por frase (sublinhada no roteiro).
6. **Anúncio/CTA:** direto e confiante, energia alta, sem «locutor de rádio».

Inclua 15 frases com os **estrangeirismos e nomes** que o projeto usa (rack, switch, cloud,
backup, Wi-Fi, firewall, nomes de clientes), ditos como no dia a dia, e frases com números
e datas já escritos por extenso.

#### Como atuar

- Leia cada frase **duas vezes**: uma natural e outra com a intenção do estilo um pouco
  mais forte.
- Fale para uma pessoa, não para o microfone.
- Respire à vontade **entre** as frases, mas comece e termine cada arquivo com ~0,3 s de
  silêncio, sem inspirar no fim.
- Não sussurre nem force o grave.
- Mantenha a mesma distância do microfone o tempo todo.

#### Equipamento e sala

- O mesmo microfone e a mesma sala para tudo: microfone USB ou dinâmico com anti-pop, a
  15–20 cm, levemente fora do eixo.
- Um cômodo com tecido (armário de roupas, cobertor), sem ar-condicionado nem ventilador.
- **WAV de 48 kHz, 24 bits, mono**, picos perto de −6 dBFS.
- Sem nenhum processamento: desligue redução de ruído, ganho automático e as «melhorias»
  do Windows ou do aplicativo. Nada de WhatsApp, MP3 ou Opus.

#### Onde guardar

Só dentro de `voices/` (gitignorado). Nunca commitar nem enviar para fora da máquina.

```
voices/pt-BR/amostras/<estilo>/<nn>.wav + <nn>.txt   (texto exato lido)
voices/pt-BR/referencias/<estilo>-v1.wav + .txt
voices/pt-BR/respiracoes/<nn>.wav
```

- Um manifesto local com o SHA-256 de cada arquivo.
- O texto de cada frase vem de um roteiro preparado antes, para a transcrição ser exata.
- A conversão para 24 kHz e o corte das pontas viram **cópias novas**: o original fica
  intacto.

#### Como escolher a referência

1. Gerar o mesmo texto de teste (5 frases) com cada referência candidata e 3 seeds.
2. O usuário ouve às cegas.
3. Fica, por estilo, a referência de melhor nota cujo WER no Whisper não piora.
4. Depois, ou a peça inteira usa um estilo (uma voz por estilo, sem contrato novo), ou
   cada parágrafo indica o seu (contrato novo, `clipforge.script-import` v3).

### Decisões do usuário

1. Autorizar A1, A2 e A3; decidir sobre A4 a A7.
2. Gravar conforme o roteiro acima e escolher entre estilo por peça ou por parágrafo.
3. **LoRA:** o treino pede ~20 GB de VRAM e não roda na RX 9060 XT de 8 GB nem no ROCm do
   Windows. Só com GPU de fora, o que tira a voz da máquina. Fica para depois, se o usuário
   quiser.

## Fora de escopo, já conhecido

- `skills/clipforge-vertical-ad/tests/test_site_tools.py::test_scroll_writes_the_video_and_the_scroll_json`
  falha porque o ffprobe 9.0 escreve uma vírgula no fim do número de quadros.
