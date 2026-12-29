# M. Confirmações dos pontos em aberto

Data de todos os acessos: 28/12/2026. Só leitura: nada foi baixado para uso, instalado ou executado. O PDF do manual do DaVinci, aberto pela busca, ficou no cache da sessão e teve o texto extraído no rascunho. Os arquivos A a H não foram editados. «A:144» quer dizer arquivo A, linha 144.

## 1. O que muda uma recomendação ou traz risco

1. **Meta exige rótulo também para áudio realista feito com IA.** Sem rótulo, o post sai das recomendações. O TikTok também exige. Vale para narração com voz clonada (G:97).
2. **SyncNet:** a página dos pesos fala em «uso para pesquisa». Tratar como não liberado para anúncio; usar a comparação visual de três pontos (D:451, D:482).
3. **Philharmonia:** uso comercial livre, mas não se pode vender nem distribuir o som «como está» (amostra ou instrumento de sampler). Serve numa trilha; não serve num pacote de sons para jogo (F:224).
4. **VoiceFixer:** os pesos são CC BY 4.0. Cai o impedimento de licença; continua sendo modelo que refaz a voz (C:84).
5. **inaSpeechSegmenter e FlowSE** seguem sem licença dos pesos: não usar em produção.
6. **AI Act, artigo 50(2):** o prazo de transição (02/12/2026) já passou (G:97).
7. **ECAD:** os campos da folha de músicas agora vêm do regulamento; faltam alguns em G:94.

## 2. Tabela

| onde estava (arquivo e código) | pergunta | resposta | fonte com link e data | muda a recomendação? qual |
|---|---|---|---|---|
| G:97, G103 | Meta pede declaração de áudio de IA? | **Corrigido.** Pede rótulo para imagem ou vídeo fotorrealista **ou áudio que soa realista**, criado ou editado materialmente com IA. Sem rótulo, não entra em recomendações | [Instagram, central de ajuda](https://help.instagram.com/761121959519495?cms_platform=android-app) (versão do app Android), 28/12/2026 | Sim: G103 marca Meta para voz sintética |
| G:97 | TikTok e áudio de IA | **Confirmado.** Exige rótulo em conteúdo de IA com imagem, áudio ou vídeo realistas | [TikTok, ajuda](https://www.tiktok.com/support/faq_detail?id=7636670084747893268), 28/12/2026 | Não |
| G:97, G:455 | Prazo de marcação do artigo 50 | **Confirmado.** Regulamento (UE) 2026/1744, novo art. 111(4): fornecedor de sistema generativo posto no mercado antes de 02/08/2026 tinha até **02/12/2026** para cumprir o art. 50(2) | [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), 28/12/2026 | Trocar «prazo não confirmado». Se o programa for oferecido a terceiros na UE, perguntar a um advogado se somos fornecedor |
| D:451, D:482, D:586 | Licença dos pesos do SyncNet | **Corrigido.** «Uso para pesquisa sob Creative Commons Attribution»: redação ambígua. O código é MIT | [VGG, Oxford](https://www.robots.ox.ac.uk/~vgg/software/lipsync/), 28/12/2026 | Sim: não usar em trabalho comercial sem autorização escrita |
| F:224, F:636 | Termos da Philharmonia | **Confirmado.** Uso livre, inclusive comercial; proibido vender ou oferecer as amostras «como estão», como amostras ou instrumento | [Philharmonia](https://philharmonia.co.uk/resources/sound-samples/), 28/12/2026 | Sim: trilha sim; redistribuir em pacote de jogo ou sampler, não |
| C:84 | Licença dos pesos do VoiceFixer | **Corrigido.** CC BY 4.0 (registro que contém `vf.ckpt`): comercial com crédito | [Zenodo 5600188](https://zenodo.org/records/5600188), 28/12/2026 | Só a coluna de licença |
| C:87 | Licença do FlowSE | **Segue sem fonte.** Há dois «FlowSE». O de Wang (Interspeech 2025) não declara licença; o outro usa o repositório FlowMSE, que C já viu sem licença | [Honee-W/FlowSE](https://github.com/Honee-W/FlowSE), 28/12/2026 | Não: fica fora |
| D:177, D:586 | Licença dos pesos do inaSpeechSegmenter | **Segue sem fonte.** Pesos baixados das versões do próprio repositório; nem a nota da versão nem o carregador falam de licença. O MIT do código cita o «Software» | [versão «models»](https://github.com/ina-foss/inaSpeechSegmenter/releases/tag/models), [remote_utils.py](https://raw.githubusercontent.com/ina-foss/inaSpeechSegmenter/master/inaSpeechSegmenter/remote_utils.py), 28/12/2026 | Não usar sem resposta do INA |
| D:173, D:586 | Licença dos pesos do YAMNet | **Confirmado** Apache-2.0: resposta de um autor, Dan Ellis, em 06/04/2020 | [audioset-users](https://groups.google.com/g/audioset-users/c/Ly4guQnlv_o), 28/12/2026 | Não (frame_mn10 segue preferido) |
| D:82, D:586 | Licença dos pesos do All-In-One | **Corrigido.** A ficha dos pesos declara MIT; o programa baixa dessa ficha | [taejunkim/allinone](https://huggingface.co/taejunkim/allinone), [loaders.py](https://raw.githubusercontent.com/mir-aidj/all-in-one/main/src/allin1/models/loaders.py), 28/12/2026 | Não: o impedimento é NATTEN e madmom |
| E:469, E:807 | Licença dos pesos do MuScriptor | **Confirmado** CC BY-NC 4.0 (código MIT), com condições extras de uso | [ficha medium](https://huggingface.co/MuScriptor/muscriptor-medium/blob/main/README.md), 28/12/2026 | Não |
| C:96, H:402 | Licença e origem do Mel-Band RoFormer de Kim | **Confirmado** MIT na ficha do autor. Dados de treino: **seguem sem fonte** (ficha vazia) | [KimberleyJSN](https://huggingface.co/KimberleyJSN/melbandroformer), [unblend](https://huggingface.co/Ryan5453/unblend), 28/12/2026 | Não: risco de origem continua |
| E:806 | Licença do MIR-1K (treino de PESTO e RMVPE) | **Segue sem fonte.** A cópia no Zenodo é restrita; o site do laboratório não respondeu | [Zenodo 3532216](https://zenodo.org/records/3532216) (visto pela busca), 28/12/2026 | Não: pYIN e Basic Pitch não dependem dele |
| G:82, G:344 | Termo de uso da lista UCS | **Segue sem texto de licença.** O site oficial a chama de iniciativa de domínio público; o leia-me da 8.2.1 não traz licença | [site](https://universalcategorysystem.com/), [pasta oficial](https://resources.universalcategorysystem.com/), 28/12/2026 | Não: guardar só o CatID |
| G:82 | Formato do nome de arquivo UCS | **Confirmado:** `CatID_FXName_CreatorID_SourceID`; só o CatID é obrigatório; `_` só separa blocos | «UCS Filenaming Convention.pdf», na [pasta oficial](https://resources.universalcategorysystem.com/), 28/12/2026 | G052 pode oferecer esse modelo |
| G:48 | Unity lê o bloco `smpl`? | **Confirmado** para WebGL: o manual manda editar o `smpl` do WAV para mover o início do laço. Fora do WebGL e «só o primeiro laço»: só terceiros | [manual WebGL 6000.0](https://docs.unity.com/en-us/engine/6000.0/manual/platform-specific/webgl/develop/audio), 28/12/2026; [tidalwav](https://github.com/SkaillZ/tidalwav) | Não. No WebGL, pôr 1024 amostras de silêncio antes do laço |
| G:62 | API do Audio Random Container | **Confirmado: não há API pública.** A equipe de áudio diz que adiou; só métodos internos | [fórum, resposta da equipe, 15/01/2025](https://discussions.unity.com/t/modifying-and-getting-audiorandomcontainer-data-at-runtime/1562205), 28/12/2026 | Não: tocador próprio em C# |
| E:805-808 | Quais programas importam DAWproject | **Confirmado** importar e exportar: Bitwig 5.0.9, Studio One 6.5 Professional, Cubase 14/15 (um fórum diz que a Elements não tem). Cubasis, VST Live e n-Track constam como compatíveis, sem separar | [Steinberg, exportar](https://www.steinberg.help/r/cubase-pro/15.0/en/cubase_nuendo/topics/exchanging_files_with_other_applications/exchanging_files_with_other_applications_exporting_dawproject_files_t.html), [PreSonus](https://support.presonus.com/hc/en-us/articles/19743606863629-Introducing-DAW-Project), [repositório](https://github.com/bitwig/dawproject), 28/12/2026 | Não. Não achei Reaper, Resolve, Audition, Ableton nem Logic |
| B:32 | Licença do CSCore | **Confirmado** MS-PL (a parte FFmpeg é LGPL) | [filoe/cscore](https://github.com/filoe/cscore), 28/12/2026 | Não (abandonado) |
| B:80 | Formato do Audacity | **Corrigido.** `.aup3` e `.aup4` são bancos SQLite; o `.aup4` tem as tabelas `project`, `autosave`, `sampleblocks`, `project_history`. O código é público; não achei especificação escrita | [ProjectFileIO.cpp 4.0.0](https://raw.githubusercontent.com/audacity/audacity/Audacity-4.0.0/au3/libraries/au3-project-file-io/ProjectFileIO.cpp), 28/12/2026 | Não: continua sem importar |
| B:80 | Formato do Audition | **Corrigido.** `.sesx` é XML que aponta para os áudios; abre em editor de texto. Não achei o esquema publicado | [Adobe, 17/06/2026](https://helpx.adobe.com/audition/desktop/importing-recording-and-playing/creating-opening-files.html), 28/12/2026 | Não |
| F:232, F:636 | O sfizz estável traz `sfizz_render`? | **Confirmado pela receita, não pelo zip:** `SFIZZ_RENDER` vem ligado, o programa vai para `library/bin` e o zip do Windows leva `library/*`. 1.2.3 win64, 7,9 MB, 14/01/2024. Semente continua só na versão diária | [versão 1.2.3](https://github.com/sfztools/sfizz/releases/tag/1.2.3), [build.yml](https://raw.githubusercontent.com/sfztools/sfizz/1.2.3/.github/workflows/build.yml), [SfizzConfig.cmake](https://raw.githubusercontent.com/sfztools/sfizz/1.2.3/cmake/SfizzConfig.cmake), 28/12/2026 | Não. Listar o zip quando houver autorização para baixar |
| F:287, F:636 | Licença dos exemplos do «Designing Sound» | **Segue sem fonte.** Página do livro, índice e prática 34 não declaram licença | [MIT Press](https://mitpress.mit.edu/9780262014410/designing-sound/), [exemplos](https://mitp-content-server.mit.edu/books/content/sectbyfn/books_pres_0/8375/designing_sound.zip/index.html), 28/12/2026 | Não: sem licença, não copiar; escrever os nossos |
| G:94, G:449 | Campos da folha de músicas (ECAD) | **Corrigido.** Art. 10: título original e local; diretor, produtor, distribuidor, categoria, veículo original; ano, país, duração; cada fonograma com título, tipo de uso e duração; duração musical total; atores, capítulo ou episódio se houver. Aceita folha assinada pela produtora, ou modelo padrão assinado pelo autor ou editor da trilha; ISRC opcional nesse modelo | [Regulamento, revisão 10/12/2025, p. 18–19](https://www4.ecad.org.br/wp-content/uploads/2025/12/Regulamento-de-Distribuicao-dez25.pdf), 28/12/2026 | Sim: somar distribuidor e veículo; assinatura. Autores e % não estão nessa lista (manter como extra) |
| G:94 | Campos obrigatórios BMI/ASCAP | **Segue sem fonte.** Há o padrão global da CISAC; não li a lista | [GEMA sobre o padrão](https://gema.de/de/w/cisac-publishers-recording-industry-come-together-upgrade-harmonised-music) (busca), 28/12/2026 | Não |
| G:102 | BBC sobre legenda de som | **Segue sem fonte oficial.** O endereço antigo manda para bbc.co.uk, que o navegador só abre a pedido do usuário. Terceiro: som só quando importa; música de fundo com «MUSIC:» | [resumo de terceiro](https://clevercast.com/bbc-subtitling-guidelines) (busca), 28/12/2026 | Não |
| C:15, C:123 | Volume na Meta | **Segue sem número oficial.** A Meta ajusta na reprodução | [Meta, engenharia, 2023](https://engineering.fb.com/2023/04/11/video-engineering/high-quality-audio-xhe-aac-codec-meta/), 28/12/2026 | Não: rotular como estimativa |
| C:15, C:124 | Volume no TikTok | **Segue sem número oficial**, inclusive na página de especificação de anúncios (lida em parte) | [especificação de anúncios](https://ads.tiktok.com/help/article/video-ads-specifications), 28/12/2026 | Não |
| B:434, B:530 | python-stretch: formante e semente | **Confirmado no código:** há semente (`Stretch(seed)`); **não há formante** | [signalsmith-bindings.cpp](https://raw.githubusercontent.com/gregogiudici/python-stretch/main/src/signalsmith-bindings.cpp), 28/12/2026 | B015: pelo Python não dá; compilar, usar a versão web ou pyworld |
| D:260, D:564 | DaVinci ao cortar na batida | **Confirmado** no manual: só na versão Studio; «Detect Music Beats» mostra marcas e permite grudar; não corta. 4/4 ou 3/4 | [guia de novidades 20](https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_20_New_Features_Guide.pdf), 28/12/2026 | Não |
| D:326, D:564 | DaVinci e as quatro versões da música | **Confirmado:** o AI Music Editor oferece quatro versões (Studio) | mesmo guia | Não |
| D:259, D:563 | CapCut ao cortar na batida | **Confirmado:** no computador, «Beat Sync» divide e apara os clipes sozinho, com sensibilidade e duração; a ajuda não diz o que faz com a fala | [ajuda do CapCut](https://www.capcut.com/help/auto-cut-in-capcut), 28/12/2026 | Não |
| A:27 | Há seletor de música na tela da animação? | **Confirmado que não achei:** a tela só mostra o nome da trilha do documento | `frontend/src/animation/ExchangePanel.tsx:254` | Não |
| A:67 | J e L já existem? | **Confirmado que não:** pendência 160 aberta | `docs/pendencias.md:453` | Não |
| A:144 | A narrativa sofre o defeito do `sidechaincompress`? | **Segue sem prova.** O código não tem a proteção do anúncio (silêncio sem fim antes do filtro, corte depois); o fim da música pode sair mudo. A voz passa por outro caminho até a mistura. Teste: 20 renders, medir os últimos 0,3 s | `NarrativeRenderer.cs:172-181`; `verticalad/scripts/montagem/ad_sound.py:240-250` | Vale abrir pendência |
| F:401 | O Cenário 3D exporta posição por quadro? | **Não achei** exportação; há o cálculo da câmera por quadro | `scene3d/builder/camera.py` | Não: contar como trabalho |

## 3. Cortados (não mudam recomendação)

- A:43, `atempo` não achado: já tratado pelo bloco de tempo de B.
- B:353, leitura de iXML: exige leitor próprio de qualquer modo.
- B:547, diferença de Web Audio entre máquinas (terceiros): não usamos Web Audio no render.
- C:82, tempo do SGMSE+: só teste na máquina, e não é o recomendado.
- C:86, ClearerVoice refaz a voz?: repete o DeepFilterNet3.
- C:122, número do YouTube: já declarado como de terceiros.
- C:308, outros acervos de resposta de sala: a recomendação é gravar a nossa.
- C:597, ordem de restauração da CEDAR: apoio secundário.
- D:175-176, tamanho de AST e CLAP: não são os recomendados.
- D:293, página atual do After Effects: só comparação.
- D:586, librosa e aubio no GTZAN: só teste com o nosso material decide.
- D:586, definição de PLR: é conta simples declarada.
- E:809, atraso do Web MIDI: só teste na máquina.
- E:839-840, Collins e Toussaint: base teórica.
- E (AAAI-26), artigo de contraponto: não sustenta escolha.
- F:64-69, Cmajor no navegador e semente do SuperCollider: não são a forma recomendada.
- F:636, texto do estudo de Reiss: referência.
- G:9, versão final do iXMF: o manifesto é nosso.
- G:49-51, etiquetas de laço no Unreal e RPG Maker: entram quando houver exportador.
- G:62-63, preço de Unity e Unreal: decisão do jogo.
- G:64, FMOD sem tela: FMOD só se o jogo já usar.
- G:66, atividade do SoLoud e do Howler: o tocador é código nosso.
- G:81, `soundfile` expõe `smpl`/`cue`?: o recomendado é o escritor próprio.
- H (memória de Woosh, ThinkSound, FoleyCrafter, ControlFoley): todos fora por licença.
- H (ROCm do Stable Audio 3 e LoRA, música inteira no Flash, sotaque pt-BR, tempo do Magenta): só teste na máquina.
- H:324, SongBloom e HeartCLAP: fora.

## 4. Testes curtos que sobraram

1. `sfizz_render`: listar o zip 1.2.3 (depende de autorização para baixar).
2. `smpl` no Unity de computador: um WAV com laço no meio, tocar e ouvir.
3. `sidechaincompress` na narrativa: o teste da linha A:144.
