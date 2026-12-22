# Pendências

Lista curta do que espera uma decisão, um material ou uma conferência do usuário, e dos itens abertos
que não cabem num plano. O trabalho técnico que já tem solução está nos planos `docs/melhorias-*.md`,
na seção «Sobras da implementação» de cada um. Quando uma pendência for resolvida, apague o item no
mesmo commit; o histórico fica no Git. A numeração não é refeita, porque código e testes citam alguns
itens pelo número.

Material enviado e ainda sem resposta aparece como «à espera da resposta»: não conta como aprovado.
As imagens e os vídeos citados ficam em `artifacts/`, fora do Git.

## Cenário 3D

Plano e sobras: `docs/melhorias-cenario-3d.md`. Uso: Skill `clipforge-scene3d`.

### Sem depender do usuário

1. **Cenários a partir de roteiros.** Existem três salas-base. Os outros kits entram quando uma pauta
   pedir (S17 do plano).
2. **Medições do agendador com trabalho real.** Os renders narrativo, de revisão e de remix foram
   medidos com mídia sintética, e o Whisper `medium`, com 168 s de fala sintética. Conferir com um
   trabalho real da API, que pode subir a RAM: `scheduler.py --measure`.
12. **Texto dos modelos.** Ainda sem `text`, por não terem sido vistos de perto: `tool_cart` (possível
    logotipo), `standing_chalkboard_01` (giz) e os quadros `hanging_picture_frame_02` e `_03`.
13. **Conferências do catálogo.** O `tile` do `metal027` (1 m) e do `paintedplaster017` (2 m) foi
    escolhido sem tamanho real na fonte; o `vintage_microwave` tem 1,07 m de largura pela própria
    Poly Haven; a maior parte dos modelos só foi medida, não vista num render.
16. **Balcões do catálogo.** Falta conferir:
    - a escala dos que vieram sem unidade: `modern_reception_desk_marble_wood_metal_tri` (0,00495; o
      braço do L dá 7,9 m), `reception_desk_01` (0,025; 5,35 m de largura), `island_counter` (0,327) e
      `counter_desk_with_cabinets_low_poly` (0,9). Ela seguiu o tampo de 0,9 a 1,1 m; uma segunda régua
      (`library inspect`) pode dar outra;
    - a URL do `.bin` do `painted_wooden_cabinet`, que segue o padrão da Poly Haven (`gltf/8k/`) e não
      foi baixada por ela: o arquivo foi conferido pelo MD5 da API.

### Decisões e material do usuário

1. **F4.** Rever a prancha cartão × camada e decidir se o cartão com câmera em movimento entra; no
   teste da F2 o cartão não foi melhor que a camada.
2. **Entrega N7 do piloto.** Não foi pedida. Sobre a peça N6 de 19/12, o usuário disse: «Gostei. O
   personagem ali eventualmente vai virar uma pessoa, né? Então tá ok. E o áudio vai ser melhorado
   depois nas atualizações que vão ser feitas com a melhoria de áudio. Então fechou. Acho que por isso
   nessa parte ok.» Rodar só se ele pedir, com a aprovação escrita na frase dele para essa peça.
3. **Texto do piloto.** Continua provisório.
4. **Aceites 2 e 8 da F1.5: não atendidos, só pela RAM.** Decisão de 19/12: «Manter 2 e corrigir»
   (`cpuSlots` continua 2). Com 11 a 12 GB de 15,1 GB já em uso por outros programas, a prévia não cabe
   ao lado do build. Decidir: fechar programas durante os renders e repetir, ou aceitar que a prévia só
   roda entre as etapas do build. Para repetir: `scheduler.py --status --json` antes,
   `CLIPFORGE_JOB_LABEL` em cada carga e a janela da rodada (`CLIPFORGE_SCHEDULER_E2E_SINCE_NS` e
   `_UNTIL_NS`).
5. **Texto e marca de terceiros.**
   - Ler o cartaz de calibração num celular e dizer até que tamanho dá para ler. O limite de 6 px é
     número de planejamento.
   - A letra da marca do extintor e do fogão está no catálogo maior que a real. Corrigir afrouxa a
     regra: decidir (S4 do plano).
   - Dizer se algum modelo com marca merece textura nova sem ela.
6. **Licenças e downloads.** Decidido em 19/12: «sobre o ponto 6, a gente poderia colocar a descrição no
   post, pode ser. Dá para puxar os assets também.» CC BY entra com o crédito na descrição do post.
   Em aberto:
   - CC BY-SA entra? O que é o «console» da Shiva Labs, e o que entra pela AtomX?
   - a lista de downloads das salas-base (39 assets, 425,0 MB; 133,2 MB na prioridade 1), item a item.
     Os 19 do Sketchfab o usuário baixa à mão, com o login dele;
   - um material de madeira CC0 em 1k: o catálogo não tem nenhum;
   - um laminado claro CC0 para o tampo da bancada da Shiva;
   - `cabinet_base_four_drawers` em 1k, pelo Sketchfab.
7. **Trocar a gravação e a sombra separada.** Hoje, trocar a gravação refaz a sala, porque a sombra vem
   do alfa da pessoa; trocar a legenda não refaz. O teste da fase H foi feito, e a recomendação é não
   adotar agora. Pergunta: o usuário costuma regravar depois de aprovar a sala final? Só nesse caso
   vale o próximo teste.
8. **Gravação real do piloto.** A pessoa ainda é a silhueta sintética. Falta filmar pela ficha
   (`python -m scene3d.sheet`).
9. **Salas-base dos braços da Lotus.**
   - Bancada técnica da Shiva Labs: à espera da resposta. Aprovar; escolher se ficam as duas variantes
     (ao fundo e ao lado) ou uma; dizer se quer um branco mais frio, que muda todas as salas com esse
     visual.
   - Alguém que trabalha na bancada dizer o que falta ou está errado nela.
   - Demais propostas: AtomX «A Base», Pixel «Central Pixel», Cygana «Estúdio aberto». Aprovar ou
     trocar, dizer a ordem e as variantes de cada braço, e se a sala do rack vira o rack da AtomX e o
     anexo da Pixel.
   - Só nas salas novas: afastar o quadro elétrico e o saco de lixo que atravessam a estante?
10. **Pessoa atrás de um balcão.** À espera da resposta. Aprovar o resultado; dizer se a gravação passa a
    usar a mesa coberta com o pano do fundo, 1 a 2 cm mais alta que o tampo da cena; e se algum dos 12
    balcões do catálogo entra na lista dos que podem ficar na frente. A prova de 19/12, em
    `%USERPROFILE%\.cache\clipforge\scene3d-oclusao-teste\` (95 MB), pode ser apagada?
11. **Vários enquadramentos da mesma sala.** Proposta de 18/12: usar já o `zoom` do take, depois de um
    teste N7 em 1,1, 1,2 e 1,3; depois, câmeras com nome por sala, com a mesma posição e só a lente
    mudando quando a pessoa aparece. Decidir se segue.
12. **Páginas do manual do Blender bloqueadas para os agentes** (403 em 18/12). Abrir no navegador do
    usuário: `docs.blender.org/manual/en/latest/render/layers/introduction.html`,
    `.../5.1/render/layers/passes.html`, `.../4.3/render/cameras.html` e
    `.../latest/animation/markers.html`.
15. **Caixa `cash_counter_checkout` com a pessoa atrás.** «Dps vemos esse». Os outros balcões estão
    decididos.
16. **Sombra nos pés.** À espera da resposta: ligar nas gravações novas? Até lá fica desligada.
17. **Móveis por código, tela com vídeo e órbita da câmera.** À espera da resposta sobre forma, cor,
    brilho e velocidade (arco de 12° em 3 s).
18. **Brilho da pessoa com pouca luz.** À espera da resposta: com as lâmpadas apagadas e a tela acesa,
    96 (atual), 80 (mais escura) ou 112 (mais clara).
19. **Legenda cortada no piloto.** A última frase é mais larga que a tela. Quebrar no `text` do trecho ou
    ligar `captions.fitSafe`?

Para saber: refazer em qualidade final uma sala já aprovada pede aprovação nova, porque o construtor
mudou. Vídeo pronto não muda.

## Voz clonada

Plano, causas medidas e correções A1 a A7: `docs/melhorias-voz-clonada.md`. O que gravar:
`docs/roteiro-gravacao-voz.md`. As ferramentas:
`skills/clipforge-narration-producer/references/voice-base.md`.

**Decisão do usuário (19/12):** gravar uma base de referência boa antes de otimizar mais o código da
narração. Em 21/12 ele gravou o estilo neutro, parte do anúncio e as duas referências, e pediu para
seguir com o que existe; o resto entra depois.

### Decisões do usuário

1. **Conferir os três áudios da sessão 1.** O texto das duas referências está igual ao falado? O fim da
   frase 08 de anúncio dá para entender? Sem isso a voz nova não é gerada.
2. **Como gerar a voz nova para ouvir.** «Gerar direto», com o gerador dos testes, fora da API e nunca
   usado para isso, ou «caminho oficial», com briefing, pesquisa e roteiro aprovados por ele.
3. **Resto das gravações, sem pressa:** a amostra neutra 07 de novo, Anúncio 09 a 25, as 10 leituras mais
   fortes, as Sessões 2 e 3 e as respirações.
4. **Guardar as gravações.** Copiar a sessão 1 e o roteiro de `artifacts/` para `voices/pt-BR/` da
   checkout principal, ou autorizar um agente. `artifacts/` some se a worktree for removida.
5. **Autorizar A1, A2 e A3; decidir sobre A4 a A7**, depois de ouvir a base nova.
6. **Estilo por peça ou por parágrafo.** Por parágrafo pede contrato novo.
7. **Quem ouve às cegas.** O critério pede três pessoas nativas. Há mais duas, ou vale só o usuário?
8. **Modelos de medição.** Verificador de locutor (ECAPA ou WavLM) e nota de naturalidade (UTMOS): não
   autorizados. Sem eles, a semelhança fica de ouvido.
9. **Respiração artificial** nos cortes de parágrafo, ou só atenuar a que o modelo cria?
10. **LoRA.** Só com GPU de fora, o que tira a voz da máquina. Fica para depois, se ele quiser.

A pronúncia dos estrangeirismos não é bloqueio: decisão de 21/12, corrigir por peça quando aparecer.

## Produção

Plano e sobras: `docs/melhorias-producao.md`.

### Produção narrativa

1. **MVP numa produção real.** As decisões humanas foram feitas sobre fixtures sintéticas. Pronto quando
   uma produção real exportar o ZIP com a aprovação do usuário registrada.
2. **Paridade em vídeos longos.** Passou em 1 e 5 min. Faltam 30, 60 e 120 min, com o computador livre
   por cerca de 1 h 30.
3. **Consultas autenticadas.** Quer usar Pexels e Pixabay? Se sim, criar as duas chaves gratuitas e pôr
   só no ambiente do Windows (`VisualAssetProviders__PexelsApiKey` e
   `VisualAssetProviders__PixabayApiKey`). O download continua sujeito à autorização por asset. O vidIQ
   entra por arquivo e nunca foi usado com uma conta real.
4. **Tempo de um editor humano.** O registro está pronto. No próximo corte, editar pelo app com o painel
   «Tempo de edição» aberto. Na primeira abertura o app aplica duas migrações, com cópia do banco antes.
5. **Publicação e analytics (futuro, depende do item 1).** OAuth fora do repositório; upload privado ou
   não listado por padrão; toda mudança com aprovação exata e leitura de volta; métrica ausente nunca é
   estimada. Entra com as Skills `clipforge-youtube-publisher` e `clipforge-performance-analyst`.
6. **Otimização e geração visual local (futuro).** Só com ganho comprovado de qualidade ou
   produtividade, não porque a tecnologia cabe na VRAM.

Decisões em aberto: duração e nicho do primeiro canal piloto; catálogo e licença da música de fundo;
retenção dos assets baixados e dos caches de modelo; limite mensal de créditos do vidIQ; aviso de conteúdo
sintético e de voz gerada; formato de intercâmbio com outro editor, se um dia for preciso; retenção de
`agentRunId`, versão da Skill e trilha de auditoria.

### Anúncios verticais

1. **Arquivo do teste de trilha.** `Clips\Lote 30-11\Shiva Labs - Notebook na cama\003 - O notebook
   esquenta só na cama (teste trilha).mp4`, criado por um bug já corrigido, com uma faixa que não foi a
   escolhida. Manter ou apagar.
2. **Escuta humana da fila `review/listen.json` antes de publicar.** Pixel 002 R4 («foi até» × «Até»,
   possível «foi» fora de quadro); AtomX D («bio» ouvido como «Vue»); bordas de corte com voz baixa
   perto (AtomX H início, Cygana R4 fim e R5 início, Pixel R2 fim e R4 início, Shiva 001 R4 fim); Shiva
   001, legendas «continua/continuar» e «pra/para a»; Shiva teste 002, «usa assim?».
3. **Capa do Pixel em 1,6 s** cai numa animação de entrada. Escolher outro instante e regenerar.
4. **Pixel.** A oferta «revisão gratuita até 19/12» e a autorização de imagem bloqueiam a publicação até o
   usuário confirmar as duas.
7. **Material de 30/11 fora desta máquina.** Onde estão os brutos (`IMG_0034` da Cygana entre eles), o
   IRISAC 003 aprovado (MP4 ou pasta de trabalho) e a pasta da peça da Shiva? Sem eles não dá para rodar a
   revisão automática da Shiva, comparar os quadros 481 a 486 do IRISAC 003 nem testar o 4K60 real.
11. **MediaPipe para dizer se a pessoa olha para a câmera.** O pacote envia ao Google métricas de uso, e o
    aviso não diz como desligar. Instalar mesmo assim? Indicação: não. Se sim, faltam 5 palavras olhando
    e 5 não olhando, marcadas por ele.
16. **Interface do anúncio desenhada por software.** À espera da resposta: vira o padrão dos vídeos novos?
    Cerca de 2 min 20 s contra 14 min 40 s nessa etapa, num vídeo de 40 s (estimativa a partir de 592
    quadros, com a GPU medida em máquina ocupada). Vídeo aprovado fica como foi feito.
17. **Desenho do fluxo de ar (`Scenes.airflow`).** À espera da resposta.
18. **Endereço no fim dos vídeos:** `lotussquad.com/<braço>` ou o domínio de cada braço?
19. **Sobretítulo da Pixel:** «Terceirização de T.I.», como no site, ou «Suporte de T.I.», como no manual?

## Motor de animação

Plano e sobras: `docs/melhorias-motor-animacao.md`. Valores por marca:
`docs/identidade-animacao-lotus.md`.

### Peças e padrões

1. **Peça DataSound com dados reais.** Escolher as séries, com fonte, e aprovar a peça.
2. **Peças com a voz clonada.** As do Palco preto tech com a voz pt-BR v3 esperam a aprovação
   (`artifacts\animation-f4-v3\`).
3. **Uma peça por template da biblioteca.** Lousa dev, Pill na palavra-chave, Curiosidade pt-BR e Mapas só
   têm exemplo com material de demonstração; falta a peça de cada um, aprovada.
4. **Tom do Sonify.** O mapeamento do tom no valor (`pitch`) foi inferido pelo nome do formato. Ouvir as
   referências e confirmar ou ajustar `minHz`, `maxHz`, `scale` e a forma de onda.
5. **Margens do lint.** São uma proposta tirada de números de terceiros. Rever com prévias no celular.

### Marcas em movimento

6. **Cena com cara de 3D:** perspectiva (indicação) ou isométrica? Vale para as seis marcas. À espera da
   resposta. Os protótipos estão no ramo local `prototipo-profundidade-animacao`, que não pode ser apagado.
7. **Objetos chapados da Pixel e da Shiva.** Aposentar depois da escolha do item 6? Ele já disse: «Acho que
   é mais legal coisas que fiquem em um plano meio que 3d».
8. **Jeito de cada marca se mover (gestos).** À espera da resposta sobre os seis vídeos.
9. **Transições entre cenas.** À espera da resposta sobre as cinco. Quer uma própria por marca?
10. **Lottie e fórmula.** À espera da resposta sobre os exemplos. Um arquivo Lottie real precisa ter a
    licença conferida antes.
11. **Regras de marca que o documento de identidade assume**, até ele dizer outra coisa: logotipo com corte
    seco, sem animação; Rosa Destaque como cor do problema também na Lotus; título com peso 600 no motor
    (o anúncio usa 800); texto cinético até 200 px, acima do teto de 120 do manual; título em degradê
    fora; andamento da trilha de cada braço (a da Cygana pode soar como «música de elevador», que ele vetou no
    carrossel).
12. **Trajetória da Lotus (2020, 2022, 2024, 2026).** Confirmar as datas antes de virar peça.
13. **Arquivos que faltam:** os seis PDFs dos manuais 2027; o logotipo da Lotus Squad em vetor, sem o qual
    o fecho da Lotus não sai; a versão certa do logotipo da Cygana, AtomX, Shiva e IRISAC em cada fundo; um
    PNG aprovado, com fundo transparente, de peças da Shiva; medidas reais para os gráficos.
14. **Conferência técnica** dos desenhos do cooler, da placa e do rack, por alguém da bancada.
15. **IRISAC na mesa da Lotus.** Sem resposta; fica fora.

### Personagens

16. **Os personagens principais.** À espera da resposta: forma chapada, com volume ou profundidade
    (indicação); luz de borda (indicação) ou contorno; se dá para reconhecer cada um; nomes, mania, frase
    e voz de cada um.
17. **Aceite das pessoas retratadas**, para o desenho e para as falas, antes de publicar.
18. **Onde guardar os desenhos.** O repositório é público. Até ele decidir, ficam fora do Git.
19. **Olho da Cygana:** versão A, B ou C (indicação).
20. **Turma de clientes:** aprovar os oito, os nomes e o multímetro como ajudante, não cliente.

## Skills e contexto dos agentes

Plano e sobras: `docs/melhorias-skills-contexto.md`.

3. **Conferência das cores dos manuais 2027.** Falta a suíte completa do `clipforge-vertical-ad` e um build de
   conferência por marca (pílula, checks, toast e selo sobre o rosa com texto preto; o `scenes-demo` sem
   âmbar). Os valores antigos que restam no kit da Pixel do motor são de propósito: documentos antigos podem
   citá-los.

### Decisões do usuário

1. **Cópias em `~/.codex/skills`** desatualizadas: sincronizar ou apagar.
2. **Registrar as Skills no Claude Code** (cerca de 1,6 mil tokens fixos por sessão) ou ficar só com o
   roteador do `AGENTS.md`.
3. **Testes a remover (fase J).** Aprovar a lista quando ela existir; sai da medição da fase G. Nada foi
   apagado.
4. **`check_skills.py` antes do commit.** Hoje roda só nos testes. Quer um hook?

## Repositório

1. **Juntar o ramo das melhorias ao `main` e enviar ao GitHub**, que é público. Só com o pedido dele.
2. **Guardar o que está em `artifacts/`** antes de remover a worktree: gravações da voz, desenhos, vídeos de
   prova e relatórios.
3. **Ícone padrão do Laravel no site da Lotus.** O `favicon` do site ainda é o do framework, e a cópia dele
   está em `artifacts/`. Trocar no site e apagar a cópia?

## Fora de escopo, já conhecido

- `skills/clipforge-vertical-ad/tests/test_site_tools.py::test_scroll_writes_the_video_and_the_scroll_json`
  falha porque o ffprobe 9.0 escreve uma vírgula no fim do número de quadros.
