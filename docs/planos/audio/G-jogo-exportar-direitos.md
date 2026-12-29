# G — Som para jogo, exportação, pacote para a engine, audição, planejamento, direitos e acessibilidade (seção 32)

Data: 28/12/2026. Só leitura: nada foi baixado, instalado nem executado, fora consultas ao código do repositório.

## 1. Resposta em 10 linhas

1. Construir primeiro a **exportação em lote** (laço sem buraco, stems que somam a mistura, nomes, volume, etiquetas, ficha de origem). Serve a jogo e a vídeo, só com numpy e FFmpeg.
2. Depois um **manifesto neutro** (`clipforge.game-audio` v1, JSON): eventos, variações, camadas, trechos, transições, parâmetros, categorias, legendas.
3. **Não existe padrão aberto adotado** para áudio interativo: o iXMF parou em rascunho de 2008 (versão final não confirmada). O manifesto é nosso.
4. Um **exportador por engine**, começando pela que o jogo usar; sugiro Godot (tem as quatro peças prontas, MIT).
5. **Ensaio em arquivo** antes de tempo real: um simulador em Python lê o manifesto e um roteiro e grava um WAV, sempre igual.
6. Mesa ao vivo (Web Audio) é útil e viável, mas é decisão sua; o custo real é manter duas implementações das mesmas regras.
7. Teste cego: página própria, a partir de `blind.py`; não vale trazer o webMUSHRA.
8. Direitos: campos de origem, folha de músicas, créditos e declaração de IA são dados simples. C2PA e marca inaudível ficam para depois.
9. Não construir: tudo o que só existe com o jogo rodando (vozes virtuais, salas e portais, parede, saída no controle, leitor de tela, ajuste ao vivo).
10. Achado no código: os stems hoje não somam a mistura quando o limitador age, porque o limitador só age na soma (`compor.acaba`). Conserto pequeno.

## 2. Blocos de construção

Tipos usados na tabela: **D** = só dado no manifesto; **A** = gera arquivo; **F** = ferramenta ou tela nossa; **E** = pertence à engine.

### B1. Manifesto neutro

Um JSON versionado, validado como os outros contratos. Esboço:

```json
{"contract":"clipforge.game-audio","contractVersion":1,
 "categories":{"music":{},"sfx":{},"voice":{},"ambience":{},"ui":{}},
 "events":{"porta/abrir":{"category":"sfx","play":"shuffle","files":[{"f":"porta_01.wav","weight":1}],
   "pitch_st":[-1,1],"volume_db":[-2,0],"max":8,"steal":"oldest","priority":50,"cooldown_s":0.05,"caption":{"pt-BR":"porta range"}}},
 "music":{"tema":{"bpm":120,"bar":4,"layers":[],"sections":[],"transitions":[]}},
 "parameters":{"perigo":{"range":[0,100],"up_s":1,"down_s":10,"curve":[[0,-60],[50,-30],[100,0]]}}}
```

Formas: (a) **JSON próprio** (recomendado: lê em qualquer engine, sem licença, dá para testar); (b) usar o projeto do FMOD como fonte (formato fechado, prende ao fornecedor); (c) iXMF (rascunho sem adoção). Manter **esquema separado da ficha do acervo**: `library/contract.py` recusa campo desconhecido.
Base: `pista.py` já tem `volume_db`, repetição, lista alternada e recusa de linha torta; `-quebras.json` já tem pulso por trecho.
Riscos: inventar campos que nenhuma engine lê. Prova: cada campo tem um teste no simulador ou num exportador.

### B2. Geração de arquivos (laço, camadas, trechos)

- **Laço com cauda**: (a) renderizar uma volta mais a cauda e **somar a cauda no começo** (simples; exato para eco linear); (b) renderizar duas voltas e guardar a segunda (carrega o estado de qualquer efeito; custa o dobro). Recomendo (a), com (b) quando houver efeito não linear; dobrar a cauda antes da saturação e do limitador (medido em L); o limitador precisa trabalhar em círculo nos dois.
- **Regra de corte**: o fim do laço é o fim do arquivo. No Godot, OGG e MP3 só têm ponto de começo (`loop_offset`).
- **Pontos de laço**: WAV com bloco `smpl` (escrito por nós, poucas dezenas de linhas); OGG com etiquetas `LOOPSTART`/`LOOPLENGTH` **e** o valor no manifesto.

| Leitor | WAV `smpl` | Etiqueta no OGG |
|---|---|---|
| Godot 4 | sim (avanço, vaivém, invertido) | não aplica: guarda a etiqueta, o laço vem da importação |
| Unity | fontes de terceiros dizem que sim, só o primeiro laço (não confirmado na documentação; houve defeito no WebGL) | não confirmado |
| Unreal 5.8/5.9 | sim, como pontos de cue e regiões de laço | não confirmado |
| SDL_mixer 3 | sim (nota na wiki) | sim |
| RPG Maker | não confirmado | sim (relatos de usuários) |
| Web Audio | não lê; recebe `loopStart`/`loopEnd` em segundos | idem |

- **Atraso do codificador**: MP3 acrescenta amostras no começo e no fim (FAQ do LAME); AAC tem «aquecimento» (priming) de 1024 no FFmpeg contra 2112 da convenção Apple. **Nunca usar MP3 nem AAC em laço.** Opus informa o corte exato (pre-skip e posição final, RFC 7845), mas Godot e Unity não listam Opus como importável. Para jogo: **WAV e OGG Vorbis**.
- **Stems que somam**: tirar do limitador a curva de ganho e aplicá-la a cada faixa (recomendado: soma = mistura); alternativa: baixar todas as faixas pelo mesmo ganho fixo até a soma caber (perde volume). Prova: somar os stems e subtrair da mistura; sobra só o ruído de 16 bits.

### B3. Exportadores para a engine

| Engine | O que dá para gerar por script | Limite | Licença e preço (28/12/2026) |
|---|---|---|---|
| Godot 4.8 | `AudioStreamRandomizer` (peso, sorteio sem repetir, em ordem, tom, volume), `Synchronized` (até 32 camadas), `Playlist` (até 64), `Interactive` (transições na batida, compasso ou fim; recheio; retorno) | OGG só com começo de laço | MIT |
| Unity 6000.3+ | arquivos, ajustes de importação e um tocador em C# que lê o manifesto | Audio Random Container: a documentação só mostra criação pela tela; API pública não confirmada | comercial (preço não pesquisado) |
| Unreal 5.9 | importar por Python; MetaSound Builder API (marcada Beta; salvar o recurso só no editor); Quartz no jogo | maior esforço | comercial (não pesquisado) |
| FMOD Studio 2.03 | script JavaScript: `importAudioFile`, `create`, `build` | execução sem tela não confirmada | autor grátis; distribuir no jogo: Indie grátis com receita < US$ 200 mil e orçamento < US$ 600 mil (a tabela diz «grátis ou US$ 2.000»); Basic US$ 6.000; Premium US$ 18.000; logotipo obrigatório; fora de jogo, sob consulta |
| Wwise | WAAPI (`object.set` cria estruturas de música e importa) | importação por tabela não cobre música | Indie grátis até US$ 250 mil de produção; Pro US$ 8.000 + 4.000 por plataforma extra; Premium US$ 25.000 + 17.000. **Publicidade e filme não contam como jogo** |
| miniaudio 0.11.26 / SoLoud / Howler 2.2.4 | nada pronto: o tocador é código nosso lendo o manifesto | — | domínio público ou MIT-0 / zlib / MIT (atividade recente do SoLoud e do Howler não confirmada) |

GameSynth é um gerador de efeitos, não um destino do manifesto.
Recomendada: **um exportador por vez**, o primeiro Godot (script GDScript que monta os recursos; evita escrever `.tres` à mão). FMOD e Wwise só se o jogo já os usar.
Risco: cada versão de engine muda nomes. Prova: projeto mínimo por engine que abre o pacote e lista o que criou.

### B4. Ensaio (ouvir antes de haver jogo)

- (a) **Render do roteiro em arquivo** (recomendado): roteiro JSON («0 s perigo=20; 4 s evento passo»), simulador em numpy com semente. Determinístico, mesmo som do produto, serve de referência para os exportadores. Perde: não dá para mexer e ouvir na hora.
- (b) **Mesa no navegador com Web Audio**: início marcado com precisão de amostra, `loopStart`/`loopEnd`, ganho por camada. Sem licença. Custo M a G: segunda implementação das regras em JavaScript, decodificação reamostra para a taxa do aparelho, e a prévia deixa de ser «um arquivo renderizado». Risco controlado se o JavaScript só tocar e as regras saírem de um teste comum (mesmo roteiro, mesma lista de disparos).
- (c) Abrir no FMOD Studio ou no Godot: zero tela nossa, mas exige instalar e aprender o programa.

### B5. Exportação em lote e etiquetas

- Conversão: **FFmpeg** (já instalado) para FLAC, OGG, Opus, MP3; grava etiquetas (Vorbis comment, ID3, INFO) e `bext` (`-write_bext 1`). O muxer WAV do FFmpeg **não grava** `smpl`, `cue` nem `iXML`.
- Blocos WAV: (a) **escritor próprio** de `smpl`, `cue`, `iXML` (recomendado; sem dependência); (b) `soundfile` 0.14.0 (BSD-3, libsndfile LGPL): a libsndfile escreve `smpl` e `cue`, mas não confirmei que o `soundfile` os exponha; (c) `mutagen` (**GPL-2.0 ou posterior**; já está na `.venv`): importado no nosso código, a distribuição do conjunto passaria a pedir GPL; evitar. `wavinfo` (MIT) lê `bext`, `iXML`, `cue` e `smpl`: bom para teste.
- UCS: versão **8.2.1** (janeiro de 2024); o site chama de iniciativa de domínio público, sem texto de licença (**não confirmado**). Guardar só o código de categoria (CatID). Formato do nome de arquivo: não confirmado.
- Volume no lote: o `lufs` do estúdio usa janelas de 0,4 s; para sons curtos usar pico e volume momentâneo máximo, não integrado.

### B6. Audição e teste cego

Formas: (a) **página própria** a partir de `worker/narration/voicebase/blind.py` (nomes sorteados, chave à parte, pares no mesmo nível, exporta CSV): acrescentar troca instantânea na mesma posição, ABX (X é A ou B; conta binomial), notas e campo de motivo; (b) **webMUSHRA**: licença própria da Fraunhofer (redistribuir exige o texto e o código-fonte, modificado muda de nome, sem licença de patente); (c) planilha à mão. Recomendo (a). Volume igualado por LUFS antes de gerar a página.
Gosto e motivo: tabela só de acréscimo (item, versão, sim/não, **palavras literais**, data, onde), no mesmo molde da aprovação do acervo.

### B7. Planejamento e direitos

- Planilha de sons e numeração: tabela no SQLite (ou JSON por projeto), exporta CSV; o estado «aprovado» só com palavras do usuário.
- Origem: registro por arquivo (autor, gerador e versão, semente, licença, plano e data, link, prova, mudanças, `sha256`). Base: ficha do acervo, `catalogo.json` e a nota de licença que `track_catalog.py` lê.
- **Folha de músicas** (cue sheet). ECAD/associações (artigo de terceiro, 2021, e trecho do regulamento de 12/2025 visto na busca; o PDF recusou a leitura): obra — título original, diretor, ano, categoria, duração total, duração musical, produtora, país; música — título, autores, tipo de uso (BI, BV, TA, TE, PE), número de usos, duração; editora, percentuais e ISRC quando houver. BMI/ASCAP pedem, além disso, sociedade e parte de cada autor e editora (lista oficial de obrigatórios não confirmada). Saída: CSV.
- **C2PA**: `c2pa-rs`/`c2patool` (MIT ou Apache-2.0) assinam **WAV, MP3, FLAC e M4A**; OGG não consta. O SDK não aceita certificado autoassinado (há certificados de exemplo para teste); para aparecer como conhecido é preciso certificado de cadeia reconhecida. Atenção: o YouTube diz que rotula automaticamente conteúdo com metadados C2PA e que esse rótulo não pode ser retirado.
- **Marca inaudível**: AudioSeal 0.2 (12/2025), código **e pesos MIT**, PyTorch; feito para fala (16/24 kHz; 48 kHz «na maioria da fala»). Música e efeitos: só teste. Baixar o peso é decisão sua.
- **Declaração de IA**: YouTube — obrigatória para conteúdo realista e para «música que é o foco principal do vídeo». TikTok — obrigatória para imagem, áudio e vídeo realistas. Meta — rótulo «AI info» (conferido em 28/12/2026: vale também para áudio que soa realista; sem rótulo o post sai das recomendações). Steam — o questionário pede o que o jogador consome, sons incluídos, «pré-gerado» ou «em tempo real»; ferramentas de eficiência ficam fora. União Europeia: artigo 50 do AI Act em aplicação desde 02/08/2026 (detalhe do prazo de marcação não confirmado). Música feita **por regras, sem modelo**: marcar no registro `origem: código`, para não declarar como modelo por engano; se uma plataforma a considera IA é interpretação sua, não encontrei texto que decida.
- **Semelhança**: (a) comparar as **notas** (n-gramas de intervalo e ritmo) contra o próprio catálogo — temos a partitura; (b) impressão acústica com chromaprint (já no FFmpeg) acha a mesma gravação, não melodia parecida; (c) obra conhecida exige serviço externo.

### B8. Legendas de som

Contrato: eventos `{ini, fim, tipo: efeito|música|fala, texto por idioma, falante, direção: esquerda|direita|null}`; no vídeo vira SRT/VTT, no jogo vai no manifesto. Normas: WCAG 2.2 SC 1.2.2 (nível A: falante e som com significado); FCC 47 CFR 79.1(j) (falante, música, efeitos, reações; é regra de TV nos EUA); Netflix inglês (colchetes, minúsculas, só o que a imagem não mostra); Xbox XAG 104 (seta de direção, categorias ligadas em separado, linhas até ~40 caracteres). BBC: não confirmado (o site não abriu). Base: `pista.py` sabe o nome e o instante de cada som; o `lado` dá a direção. Texto nasce como sugestão; a pessoa revisa.

### Fluxogramas

Um grupo por caso de uso. «Roda aqui?» = Windows sem CUDA.

#### Fluxo 1 — som que não cansa

- Caso de uso: o mesmo som precisa tocar muitas vezes no jogo ou no vídeo.
- Itens: G001, G002, G003, G004, G005, G006, G007, G008, G009, G010, G011, G035
- P1. O som é de um vídeo (ordem já conhecida)? → sim: OPÇÃO A / não: P2
- P2. Muda de força sem parar (chuva, motor)? → sim: P3 / não: OPÇÃO B
- P3. Alguns degraus de força bastam? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: render com sorteio e semente | numpy | próprio | P | sim | não varia no jogo
- OPÇÃO B (recomendada): arquivos + regras no manifesto | B1+B3 | próprio | M | sim | depende de exportador
- OPÇÃO C (recomendada): degraus como camadas em laço | B2 | próprio | M | sim | passos entre degraus
- OPÇÃO D: síntese ao vivo na engine | MetaSounds | da engine | X | não aqui | fora do nosso controle

#### Fluxo 2 — música que muda

- Caso de uso: a música precisa acompanhar o que acontece.
- Itens: G012, G013, G014, G015, G016, G017, G018, G019, G020, G021, G022, G023, G024, G025, G026, G027, G028, G029, G030, G031, G032, G033, G034, G036
- P1. Precisa mudar enquanto alguém joga? → sim: P2 / não: OPÇÃO A
- P2. A melodia continua e só o peso muda? → sim: OPÇÃO B / não: P3
- P3. Trocar no compasso com blocos prontos serve? → sim: P4 / não: OPÇÃO E
- P4. A engine é Godot, FMOD ou Wwise? → sim: OPÇÃO C / não: OPÇÃO D
- OPÇÃO A: música no tempo do vídeo (já existe) | compor | próprio | P | sim | nada
- OPÇÃO B (recomendada): camadas de mesmo tamanho | B2+B3 | próprio | M | sim | só muda volume
- OPÇÃO C (recomendada): trechos + tabela de passagens | B2+B3 | próprio | M | sim | cortes só no compasso
- OPÇÃO D: tocador nosso na engine lendo o manifesto | C# ou C++ | próprio | G | sim | manutenção nossa
- OPÇÃO E: composição ao vivo | engine ou serviço pago | da engine | X | não aqui | determinismo

#### Fluxo 3 — número do jogo e espaço

- Caso de uso: distância, perigo ou lugar mudam o som.
- Itens: G037, G038, G039, G040, G041, G042, G043, G044, G045, G046, G047, G048
- P1. O som depende da planta ou do aparelho do jogo? → sim: OPÇÃO C / não: P2
- P2. É um número que o jogo manda? → sim: OPÇÃO A / não: P3
- P3. É um lugar fixo da cena (vídeo)? → sim: OPÇÃO B / não: OPÇÃO A
- OPÇÃO A (recomendada): parâmetro, curva e inércia no manifesto | B1 | próprio | M | sim | precisa de exportador
- OPÇÃO B: lugar aplicado no render (já existe em `espaco.py`) | numpy | próprio | P | sim | não muda no jogo
- OPÇÃO C: deixar com a engine | engine ou FMOD/Wwise | da engine | X | — | nada a construir

#### Fluxo 4 — exportar faixas, trechos e lotes

- Caso de uso: tirar muitos arquivos de um projeto de uma vez.
- Itens: G049, G050, G051, G052, G053, G054, G055, G056, G067, G068
- P1. É para um vídeo daqui? → sim: OPÇÃO A / não: P2
- P2. Partes da mesma música precisam somar igual? → sim: OPÇÃO B / não: P3
- P3. Os cortes vêm de uma gravação marcada à mão? → sim: OPÇÃO D / não: OPÇÃO C
- OPÇÃO A: mandar direto para a Edição, com licença e andamento | API | próprio | M | sim | nada
- OPÇÃO B (recomendada): stems com o ganho do limitador | numpy | próprio | P | sim | nada
- OPÇÃO C (recomendada): lista de trechos e faixas + nomes + volume | numpy, FFmpeg | FFmpeg GPL (programa à parte) | M | sim | sem tela no começo
- OPÇÃO D: cortar por marcas (rótulos ou silêncio) | FFmpeg, numpy | próprio | P | sim | marca é humana

#### Fluxo 5 — laço sem buraco

- Caso de uso: um arquivo precisa repetir sem estalo e sem silêncio.
- Itens: G057, G058, G059
- P1. O som é contínuo e curto (zumbido)? → sim: P2 / não: P3
- P2. O leitor é Godot com WAV? → sim: OPÇÃO C / não: OPÇÃO A
- P3. O arquivo precisa ser pequeno (música longa)? → sim: OPÇÃO B / não: OPÇÃO A
- OPÇÃO A (recomendada): WAV com cauda dobrada e bloco `smpl` | escritor próprio | próprio | P | sim | arquivo grande
- OPÇÃO B (recomendada): OGG Vorbis, etiquetas + manifesto | FFmpeg | livre | P | sim | alguma perda
- OPÇÃO C: vaivém ou invertido declarado no `smpl` | escritor próprio | próprio | P | sim | só alguns leitores

#### Fluxo 6a — formato e peso

- Caso de uso: o arquivo vai para o jogo ou o celular e precisa ser leve.
- Itens: G060, G061, G062, G063
- P1. É som curto e repetido? → sim: OPÇÃO A / não: P2
- P2. O destino é console com formato fechado? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: WAV, mono quando os canais são iguais, na memória | numpy | próprio | P | sim | tamanho
- OPÇÃO B (recomendada): OGG com qualidade por categoria, lido aos poucos | FFmpeg | livre | P | sim | perda leve
- OPÇÃO C: a engine ou o kit do console converte | do fornecedor | fechada | X | não | —

#### Fluxo 6b — identificar o arquivo

- Caso de uso: meses depois, saber o que é cada arquivo e de onde veio.
- Itens: G064, G065, G066
- P1. A informação precisa viajar dentro do arquivo? → sim: P2 / não: OPÇÃO C
- P2. Outro programa precisa ler marcas ou categoria? → sim: OPÇÃO A / não: OPÇÃO B
- OPÇÃO A (recomendada): `cue`, `iXML`, CatID UCS e etiquetas | FFmpeg + próprio | próprio | M | sim | OGG não leva `iXML`
- OPÇÃO B: só título, autor e licença | FFmpeg | GPL, programa à parte | P | sim | sem marcas
- OPÇÃO C: só a ficha ao lado | JSON | próprio | P | sim | some se copiar só o áudio

#### Fluxo 7 — pacote e limites no jogo

- Caso de uso: o jogo chama sons por nome e não pode lotar.
- Itens: G069, G070, G071, G072, G073, G074, G075, G076, G077, G078, G079, G080, G081, G082
- P1. Só existe com o jogo rodando (medir, virtualizar)? → sim: OPÇÃO C / não: P2
- P2. Dá para conferir antes de entregar (peso, nomes)? → sim: OPÇÃO A / não: P3
- P3. O jogo já usa FMOD ou Wwise? → sim: OPÇÃO D / não: OPÇÃO B
- OPÇÃO A (recomendada): pastas por fase + relatório de peso e vozes | B1+B5 | próprio | M | sim | estimativa, não medida
- OPÇÃO B (recomendada): regra no manifesto, engine executa | B1+B3 | próprio | P | sim | depende da engine
- OPÇÃO C: profiler e vozes da engine | engine | da engine | X | — | —
- OPÇÃO D: script que cria eventos e bancos | JS do FMOD, WAAPI | FMOD/Wwise | G | sim | licença ao publicar o jogo

#### Fluxo 8 — ouvir antes de ter o jogo

- Caso de uso: conferir como tudo soa junto.
- Itens: G083, G084, G085, G086
- P1. Quer só escutar um arquivo da lista? → sim: OPÇÃO A / não: P2
- P2. Precisa mexer e ouvir na hora? → sim: P3 / não: OPÇÃO B
- P3. Aceita som em tempo real na tela? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A (recomendada): tocar na tela Acervo | `<audio>` + rota de arquivo | próprio | P | sim | nada
- OPÇÃO B (recomendada): roteiro → WAV (repetição longa, trocar trilha) | numpy | próprio | M | sim | espera o render
- OPÇÃO C: mesa Web Audio | navegador | sem licença | G | sim | duas implementações

#### Fluxo 9 — defeito e repetição

- Caso de uso: revisar centenas de sons sem ouvir todos.
- Itens: G087, G088
- P1. O defeito está dentro do arquivo? → sim: OPÇÃO A / não: P2
- P2. É sobre quantas vezes volta numa partida? → sim: OPÇÃO B / não: OPÇÃO C
- OPÇÃO A (recomendada): pico, estalo, mudo, silêncio | numpy, `astats` | próprio | P | sim | falso alarme
- OPÇÃO B (recomendada): contar disparos do roteiro simulado | B4 | próprio | P | sim | roteiro inventado
- OPÇÃO C: semelhança entre versões (espectro) | numpy | próprio | M | sim | limiar pede teste

#### Fluxo 10 — escolher entre versões

- Caso de uso: duas ou mais versões e é preciso decidir sem torcida.
- Itens: G089, G090, G091, G092, G093, G094
- P1. Quer mudar com o jogo aberto? → sim: OPÇÃO D / não: P2
- P2. A dúvida é se há diferença audível? → sim: OPÇÃO A / não: P3
- P3. São mais de duas versões? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A: ABX com volume igualado | página própria | próprio | P | sim | pede várias rodadas
- OPÇÃO B (recomendada): A/B cego com motivo guardado | `blind.py` | próprio | P | sim | nada
- OPÇÃO C (recomendada): notas ou eliminação por rodadas | página própria | próprio | M | sim | não é MUSHRA formal
- OPÇÃO D: ajuste ao vivo da engine | FMOD Studio | FMOD | X | — | —

#### Fluxo 11 — o que falta fazer

- Caso de uso: saber quais sons o projeto pede, e o estado de cada um.
- Itens: G095, G097
- P1. É música presa a um filme? → sim: OPÇÃO B / não: P2
- P2. Outra pessoa vai editar a lista fora daqui? → sim: OPÇÃO C / não: OPÇÃO A
- OPÇÃO A (recomendada): lista no banco com tela | SQLite, React | próprio | M | sim | tela a fazer
- OPÇÃO B: número por parte e versão (1m1 v4) | gerado | próprio | P | sim | nada
- OPÇÃO C: CSV como fonte, validado na entrada | Python | próprio | P | sim | edição sem guarda

#### Fluxo 12 — provar de onde veio

- Caso de uso: publicar e precisar mostrar origem, licença e créditos.
- Itens: G096, G098, G099, G100
- P1. A obra vai para TV, cinema ou pede ECAD? → sim: OPÇÃO B / não: P2
- P2. Há som de fora (serviço ou autor)? → sim: OPÇÃO C / não: OPÇÃO A
- OPÇÃO A (recomendada): registro de origem automático ao gerar | B7 | próprio | M | sim | nada
- OPÇÃO B (recomendada): folha de músicas em CSV | B7 | próprio | P | sim | envio é seu
- OPÇÃO C (recomendada): origem + plano, data, prova; barra sem prova; créditos | B7 | próprio | M | sim | preencher à mão

#### Fluxo 13 — IA, selo e semelhança

- Caso de uso: mostrar o que é de IA e evitar cópia.
- Itens: G101, G102, G103, G104
- P1. A plataforma só pede declaração? → sim: OPÇÃO A / não: P2
- P2. A preocupação é copiar obra? → sim: OPÇÃO D / não: P3
- P3. Precisa sobreviver à conversão do arquivo? → sim: OPÇÃO C / não: OPÇÃO B
- OPÇÃO A (recomendada): lista «o que veio de modelo» por publicação | B7 | próprio | P | sim | você marca na plataforma
- OPÇÃO B: selo C2PA | c2patool | MIT/Apache, certificado à parte | M | sim | some ao recodificar; rótulo automático
- OPÇÃO C: marca inaudível | AudioSeal | MIT (código e pesos) | M | sim (CPU: testar) | baixar pesos; feito para fala
- OPÇÃO D (recomendada): comparar notas com o próprio catálogo | Python | próprio | M | sim | não vê obra de fora

#### Fluxo 14 — quem não ouve

- Caso de uso: entender o que o som conta sem ouvir.
- Itens: G105, G106, G107, G108, G109
- P1. Depende do leitor de tela do aparelho? → sim: OPÇÃO C / não: P2
- P2. É um vídeo pronto? → sim: OPÇÃO A / não: OPÇÃO B
- OPÇÃO A (recomendada): legenda de som gerada da lista, revisada, SRT ou gravada | Python | próprio | M | sim | texto pede revisão
- OPÇÃO B (recomendada): legenda, direção e categoria no manifesto | B1 | próprio | P | sim | menu é do jogo
- OPÇÃO C: deixar com o jogo | engine | da engine | X | — | —

## 3. Tabela de cobertura

| código | item | forma recomendada | alternativa | bloco | esforço | observação |
|---|---|---|---|---|---|---|
| G001 | Não repetir o último | `play: shuffle` no manifesto; sorteio com semente no simulador | Godot `RANDOM_NO_REPEATS` | B1 D | P | |
| G002 | Tocar em ordem | `play: sequence`, escopo global ou por evento | Godot `SEQUENTIAL` | B1 D | P | guardar a posição é do jogo |
| G003 | Peso no sorteio | `weight` por arquivo | peso do Randomizer | B1 D | P | |
| G004 | Variar tom e volume | faixas `pitch_st`, `volume_db` | gerar N variações em arquivo | B1 D | P | arquivo quando a engine não varia |
| G005 | Intervalo sorteado | `delay_s:[min,max]` | tocador próprio | B1 D | P | |
| G006 | Passo fixo | `pulse_s` | render da rajada | B1 D | P | `pista.py` já repete |
| G007 | Chance de tocar | `probability` | silêncio na lista | B1 D | P | |
| G008 | Nº de repetições | `loops:[min,max]` | arquivo já repetido | B1 D | P | |
| G009 | Espalhar sons | `scatter` (lista, intervalo, volume, lado) + ensaio | render de ambiente longo | B1 D/A | M | posição 3D é da engine |
| G010 | Ambiente que se monta | conjuntos de `scatter` por nome de lugar | Soundscape do Unreal | B1 D | M | regra de entrar é do jogo |
| G011 | Som calculado na hora | gerar degraus em laço e cruzar por parâmetro | MetaSounds | B2 A | M | síntese ao vivo: X, é da engine |
| G012 | Camadas | stems agrupados, mesmo tamanho, soma conferida | `AudioStreamSynchronized` | B2 A | M | |
| G013 | Número de intensidade | parâmetro → curva de volume por camada | RTPC/parâmetro FMOD | B1 D | P | |
| G014 | Trocar trechos | um arquivo por trecho + lista | `AudioStreamInteractive` | B2 A | M | |
| G015 | Música por estado | mapa estado → trecho | labeled parameter | B1 D | P | |
| G016 | Troca no compasso | `when: beat\|bar\|end` | Quartz | B1 D | P | exige `bpm` exato |
| G017 | Portas de saída e chegada | marcas em batidas no manifesto e `cue` no WAV | marcadores FMOD | B1 D | M | Godot não lê `cue` |
| G018 | Trecho de passagem | compor trecho curto; `filler` | transition segment Wwise | B2 A | M | composição é o difícil |
| G019 | Tabela de passagens | lista `de, para, quando, onde, fade` com curinga | `add_transition` | B1 D | P | |
| G020 | Jeito de misturar | `fade: in\|out\|cross\|cut`, batidas | FadeMode | B1 D | P | |
| G021 | Mesmo ponto | `to: same` | SAME_POSITION | B1 D | P | exige trechos alinhados |
| G022 | Retomar | `to: previous`, `hold` | RETURN_TO_HOLD | B1 D | P | memória é da engine |
| G023 | Passar sozinho | `next` | auto-advance | B1 D | P | |
| G024 | Segurar até liberar | trecho em laço até o estado mudar | sustain point FMOD | B2 A | P | |
| G025 | Região que puxa | transição de «qualquer» com condição | magnet region | B1 D | P | |
| G026 | Introdução + laço | dois arquivos ou `loop_start` | `loop_offset` | B2 A | P | |
| G027 | Laço condicional | laço + condição + trecho final | loop region FMOD | B1 D | P | |
| G028 | Laço com cauda | cauda somada no começo, antes da saturação e do limitador; limitador em círculo | render de duas voltas | B2 A | M | hoje sobra buraco |
| G029 | Toque curto | frase composta no tom do trecho; evento com `bar` | stinger Wwise | B2 A | M | uma versão por tom |
| G030 | Efeito no ritmo | `quantize: beat` | Quartz | B1 D | P | engine executa |
| G031 | Escolhas em cadeia | lista ordenada com condição, chance e prioridade | logic tracks FMOD | B1 D | M | Godot pede código |
| G032 | Aviso da batida | lista de batidas e compassos em JSON | cue points | B2 A | P | o aviso ao vivo é da engine |
| G033 | Andamento e compasso | `bpm, bar, beat_count` no manifesto | etiqueta no arquivo | B1 D | P | dado já existe |
| G034 | Compor ao tocar | entregar vários trechos e ordem sorteada | MetaSounds, Reactional | B2 E | X | ao vivo quebra «mesmo som» |
| G035 | Silêncio marcado | `silence_s:[min,max]` na lista | arquivo de silêncio | B1 D | P | |
| G036 | Vários relógios | — | Quartz | E | X | precisão ao vivo é da engine |
| G037 | Tipos de parâmetro | `type: continuous\|steps\|labels` | FMOD | B1 D | P | |
| G038 | Inércia | `up_s`, `down_s` | seek speed | B1 D | P | |
| G039 | Valor que anda | `velocity` | código do jogo | B1 D | P | |
| G040 | Medidas do espaço | nomes reservados (`distance`, `angle`) | built-in FMOD | B1 D | P | quem mede é o jogo |
| G041 | Curva | pontos `[x, y]` com interpolação | automação FMOD | B1 D | P | |
| G042 | Tom segue valor | curva para `pitch_st` | autopitch | B1 D | P | |
| G043 | Força por distância | `attenuation:{curve,min,max}` | curvas da engine | B1 D | P | |
| G044 | Som com frente | `cone:{angle,outer_db}` | `emission_angle` | B1 D | P | engine calcula |
| G045 | Parede | versão abafada em arquivo ou `occluded_lowpass_hz` | engine | E | X | saber da parede é do jogo |
| G046 | Área que muda o som | preset de lugar no manifesto; ensaio | `AudioArea` | B1 D | M | eco não é idêntico entre motores |
| G047 | Salas e portais | — | Wwise | E | X | precisa da planta ao vivo |
| G048 | Som em outro aparelho | — | FMOD | E | X | depende do console |
| G049 | Faixa por instrumento | stems com ganho do limitador; grupos | ganho fixo | B2 A | P | conserto provado em protótipo |
| G050 | Exportar por trechos | lista `nome, ini, fim` → lote | Reaper | B5 A | P | |
| G051 | Grade faixa × trecho | matriz no JSON de exportação | tela depois | B5 A | P | |
| G052 | Nome automático | modelo `{projeto}_{nome}_{nn}_v{v}` | nome UCS | B5 A | P | nunca sobrescreve |
| G053 | Volume no lote | pico/momentâneo para curtos, LUFS para longos | `loudnorm` | B5 A | P | não usar `loudnorm` dinâmico em curtos |
| G054 | Aparar e suavizar | limiar + fades em numpy | `silenceremove` | B5 A | P | não aparar laço |
| G055 | Cortar por marcas | ler rótulos (TSV) ou `cue` | detecção de silêncio | B5 A | P | |
| G056 | Conferir antes | mesma cadeia em memória, relatório sem gravar | `ebur128` | B5 F | P | |
| G057 | Laço no WAV | escrever `smpl` | libsndfile | B2 A | P | testar fim inclusivo |
| G058 | Laço no OGG | etiquetas LOOPSTART/LOOPLENGTH + manifesto | `.import` do Godot | B2 A | P | Godot ignora a etiqueta |
| G059 | Vaivém e invertido | tipo 1 ou 2 no `smpl` | arquivo já espelhado | B2 A | P | espelhado roda em tudo |
| G060 | Formato por uso | regra por categoria: WAV curtos, OGG longos | FLAC como mestre | B5 A | P | |
| G061 | Qualidade por aparelho | perfis `pc`, `mobile` com exceção por som | engine | B5 A | M | console: X |
| G062 | Diminuir sem notar | mono se diferença entre canais for desprezível; taxa máxima | importação do Godot | B5 A | P | só sugerir, pessoa aceita |
| G063 | Memória ou fluxo | `load: memory\|stream` por duração | ajuste na engine | B1 D | P | |
| G064 | Etiquetas no arquivo | FFmpeg `-metadata`, `bext` | escritor próprio | B5 A | M | evitar `mutagen` (GPL) |
| G065 | Marcas no arquivo | `cue` + rótulos próprios | lista ao lado | B5 A | P | nem todo leitor vê |
| G066 | UCS | campo CatID escolhido da lista 8.2.1 | só etiquetas | B5 D | M | licença da lista não confirmada |
| G067 | Música e efeitos sem fala | somar música + efeitos sem voz | — | B5 A | P | anúncio já separa |
| G068 | Levar à Edição | rota da API que importa com licença e BPM | importar à mão | B5 F | M | |
| G069 | Som por nome | `events` com nomes em caminho | eventos FMOD | B1 D | P | |
| G070 | Lugar vago | evento com `file: runtime` e tratamento | programmer instrument | B1 D | M | tratamento vivo é da engine |
| G071 | Pacotes | pasta e sub-manifesto por fase | bancos FMOD | B5 A | P | |
| G072 | Regras à parte | manifesto separado dos áudios | bancos separados | B1 A | P | já sai assim |
| G073 | Falas por idioma | chave → arquivo por idioma; conferir faltas | tabela da engine | B1 D | P | |
| G074 | Limite de cópias | `max` | Concurrency | B1 D | P | |
| G075 | Quem sai | `steal` | FMOD | B1 D | P | engine executa |
| G076 | Importância | `priority` | FMOD | B1 D | P | |
| G077 | Descanso | `cooldown_s` | código do jogo | B1 D | P | |
| G078 | Teto de memória | `budget_mb` e relatório do peso decodificado | profiler | B5 F | P | |
| G079 | Medidor de gasto | contar vozes e memória no simulador | profiler da engine | B4 F | M | CPU real: X |
| G080 | Som que comanda | `actions:[stop,set,play]` | command instrument | B1 D | M | Godot pede código |
| G081 | Volumes por categoria | categorias → buses no exportador | FMOD VCA | B1 D | P | menu é do jogo |
| G082 | Voz virtual | — | FMOD | E | X | trabalho da engine |
| G083 | Mesa de ensaio | roteiro → WAV; depois mesa Web Audio | FMOD Studio | B4 F | M | tempo real: G, decisão sua |
| G084 | Repetição longa | render de N voltas e marcas nas emendas | `<audio loop>` | B4 F | P | `loop` do HTML pode falhar na emenda |
| G085 | Regravar a partida | log de eventos com tempo, refeito no simulador | FMOD profiler | B4 F | M | o jogo precisa gravar o log |
| G086 | Ouvir na biblioteca | botão tocar e forma de onda no Acervo | gerar WAV na hora | B4 F | P | |
| G087 | Achar defeito | pico, salto de amostra, silêncio, arquivo mudo | `adeclick`/`astats` | B4 F | P | `sons.py medir` já mede |
| G088 | Medir repetição | disparos por minuto e distância espectral | — | B4 F | M | limiares: teste |
| G089 | A/B cego | página de `blind.py` com troca instantânea | webMUSHRA | B6 F | P | |
| G090 | Volume igual | nivelar por LUFS sem passar do pico | RMS de fala | B6 F | P | já feito para voz |
| G091 | Notas | escalas por critério, CSV | webMUSHRA | B6 F | P | |
| G092 | Eliminação | rodadas por pares | notas | B6 F | P | |
| G093 | Gosto e motivo | registro só de acréscimo, lido pela próxima geração como lista de evitar | nota ao lado | B6 D | M | traduzir motivo em regra é manual |
| G094 | Ajuste ao vivo | — | FMOD | E | X | sem engine escolhida |
| G095 | Planilha de sons | tabela + CSV | planilha externa | B7 D/F | M | |
| G096 | Folha de músicas | CSV a partir da timeline e das fichas | modelo da emissora | B7 A | P | autores e % vêm de você |
| G097 | Número da entrada | `{parte}m{ordem}` + versão | livre | B7 D | P | |
| G098 | Ficha de origem | registro por `sha256`, preenchido ao gerar | nota .txt | B7 D | M | WAV do estúdio hoje sai sem |
| G099 | Licença por plano e data | campos `plano, data, usos`; barrar o que não cobre | revisão manual | B7 D | M | não é parecer jurídico |
| G100 | Créditos | agrupar autores com licença que exige citação | manual | B7 A | P | |
| G101 | Selo C2PA | c2patool no WAV/FLAC/MP3 final | só ficha | B7 A | M | OGG não; certificado |
| G102 | Marca inaudível | AudioSeal, se você quiser | não marcar | B7 A | M | pedir download; testar em música |
| G103 | Declaração de IA | lista por publicação, por plataforma | marcar à mão | B7 A | P | Meta e TikTok exigem rótulo também em áudio realista feito com IA, como voz clonada |
| G104 | Semelhança | n-gramas de notas no catálogo | chromaprint; serviço externo | B7 F | M | não prova originalidade |
| G105 | Legenda de som | texto por evento → SRT/VTT | escrever à mão | B8 A | M | revisão humana |
| G106 | Seta de direção | `direction` calculado do lado/posição | marcar à mão | B8 D | P | no jogo, a engine calcula |
| G107 | Aviso da música | legenda por mudança de trecho (`o_que`) | manual | B8 D | P | `quebras.json` ajuda |
| G108 | Categorias de legenda | `tipo` em cada legenda; faixas separadas | menu do jogo | B8 D | P | |
| G109 | Baixar para leitor de tela | — | engine/sistema | E | X | depende do jogo e do aparelho |

## 4. Sobre ter um módulo de áudio

**Sim para uma base comum, não para juntar tudo.** Há hoje três lugares fazendo som (Edição em FFmpeg, estúdio em numpy, trilha do anúncio), e os itens daqui pedem as mesmas peças dos três.

- Compartilhar (módulo `audio/`): ler e gravar WAV e blocos, volume e pico, laço, exportação em lote e formatos, etiquetas, registro de origem, legendas de som, manifesto e simulador, página de teste cego, tocar e ver forma de onda.
- Deixar onde está: composição e instrumentos (`pixelstudio/som`), mixagem da Edição e do anúncio, voz (`worker/narration`; o módulo comum só reaproveita a ideia do `blind.py`).
- Exportadores de engine: subpasta própria, um arquivo por engine, como `library/exporters`.
- Cache: chave por conteúdo + versão do gerador; render longo passa pela fila da máquina.
- Licença: FFmpeg GPL continua como programa à parte.

Se o jogo não estiver no horizonte, o módulo ainda se paga por B5, B6, B7 e B8; B1, B3 e a mesa podem esperar.

## 5. Perguntas em aberto

**Só um teste responde**

1. Laço: exportar 8 compassos (cauda dobrada e duas voltas), repetir 20 vezes, subtrair um do outro e ouvir a emenda.
2. Stems: somar e subtrair da mistura; resíduo deve ficar perto do ruído de 16 bits.
3. `smpl`: WAV com laço conhecido no Godot (e Unity, se for o caso); conferir se o fim é inclusivo.
4. OGG: o FFmpeg preserva o número exato de amostras e as etiquetas? O Godot repete sem estalo?
5. Godot: o script monta os quatro recursos a partir do manifesto e a troca cai no compasso?
6. Web Audio: mesma lista de disparos que o simulador em um roteiro de 2 minutos.
7. AudioSeal: tempo em CPU e detecção em música 48 kHz depois de OGG (depois de autorizado).
8. C2PA: assinar com o certificado de teste e ver o que o verificador mostra.

**Só o usuário responde**

1. Há um jogo? Qual engine? Ele já usa FMOD ou Wwise?
2. Quer som em tempo real na tela (mesa de ensaio)?
3. Autoriza baixar o AudioSeal? Vale pagar certificado para C2PA?
4. Vai registrar obra no ECAD/associação, ou a folha é só para entregar a clientes?
5. Alguma música ou efeito virá de serviço externo (define o peso do controle de plano e licença)?
6. Legendas em que idiomas e em que estilo de casa?

## 6. Fontes (acesso em 28/12/2026)

| Link | Sustenta |
|---|---|
| https://docs.godotengine.org/en/stable/classes/class_audiostreaminteractive.html (e `…randomizer`, `…synchronized`, `…playlist`, `…wav`) | recursos, métodos, limites (versão 4.8), etiquetas INFO |
| https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_audio_samples.html | WAV/OGG/MP3, laço, `loop_offset`, mono, taxa |
| https://raw.githubusercontent.com/godotengine/godot/4.3-stable/editor/import/resource_importer_wav.cpp | leitura do `smpl` (código da 4.3) |
| https://raw.githubusercontent.com/godotengine/godot/master/modules/vorbis/audio_stream_ogg_vorbis.cpp | LOOPSTART não aplica laço |
| https://docs.unity.com/en-us/engine/6000.3/manual/audio/random-container/fundamentals.md ; `…/audio/files/compatibility.md` ; `…/reference/class-audio-clip.md` | contêiner, formatos, importação |
| https://discussions.unity.com/t/modifying-and-getting-audiorandomcontainer-data-at-runtime/1562205 (visto pela busca) | falta de API pública |
| https://github.com/SkaillZ/tidalwav ; https://github.com/kraihd/UniWaveLoop (terceiros, via busca) | Unity e `smpl` |
| https://dev.epicgames.com/documentation/en-us/unreal-engine/metasound-builder-api-in-unreal-engine ; `…/importing-audio-files` ; `…/python-api/class/SoundWave` | Builder (Beta), formatos, laço e cue |
| https://fmod.com/licensing (navegador) | preços e limites |
| https://www.fmod.com/docs/2.03/studio/scripting-api-reference-project.html (navegador) | `importAudioFile`, `create`, `build` |
| https://www.audiokinetic.com/en/wwise/pricing/for-games/ (navegador) | preços, o que não é jogo |
| https://www.audiokinetic.com/blog/waapi-for-wwise-2023.1 (via busca) | WAAPI cria estrutura musical |
| https://github.com/mackron/miniaudio (e `CHANGES.md`) ; https://github.com/jarikomppa/soloud ; https://github.com/goldfire/howler.js/releases | licenças, versões |
| https://developer.mozilla.org/en-US/docs/Web/API/AudioBufferSourceNode/loopStart ; `…/decodeAudioData` ; https://webaudio.github.io/web-audio-api/ | Web Audio |
| https://www.gamedeveloper.com/audio/introducing-the-interactive-xmf-audio-file-format ; https://www.iasig.org/index_php/projects/projects-menu/12-interactive-xmf-wg (via busca) | iXMF em rascunho |
| https://www.iis.fraunhofer.de/mpeg-h (via busca) | MPEG-H é de transmissão |
| https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/libavformat/wavenc.c | o que o WAV do FFmpeg grava |
| https://raw.githubusercontent.com/libsndfile/libsndfile/master/src/wav.c ; https://pypi.org/project/soundfile/ | `smpl`, `cue`; versão e licença |
| https://github.com/quodlibet/mutagen ; https://github.com/iluvcapra/wavinfo | licenças |
| https://www.rfc-editor.org/rfc/rfc7845.html ; https://lame.sourceforge.io/tech-FAQ.txt ; https://bugzilla.mozilla.org/show_bug.cgi?id=1321249 (via busca) | atraso de codificador |
| https://wiki.libsdl.org/SDL3_mixer/MIX_LoadAudio ; https://rpgmaker.net/forums/topics/11574 | etiquetas de laço |
| https://universalcategorysystem.com/ | UCS 8.2.1 |
| https://www4.ecad.org.br/wp-content/uploads/2025/12/Regulamento-de-Distribuicao-dez25.pdf (só o trecho da busca) ; https://portalpopline.com.br/cue-sheet-saiba-como-preencher-pagamento-direitos-autorais-audiovisual/ (terceiro, 2021) | cue sheet no Brasil |
| https://www.bmi.com/creators/detail/what_is_a_cue_sheet (via busca) | campos BMI |
| https://github.com/contentauth/c2pa-rs/blob/main/docs/supported-formats.md ; https://opensource.contentauthenticity.org/docs/signing/local-signing (via busca) | C2PA em áudio, certificado |
| https://github.com/facebookresearch/audioseal | licença, versão, taxas |
| https://raw.githubusercontent.com/audiolabs/webMUSHRA/master/LICENSE.txt | licença do webMUSHRA |
| https://support.google.com/youtube/answer/14328491 ; https://www.tiktok.com/support/faq_detail?id=7636670084747893268 ; https://transparency.meta.com/governance/tracking-impact/labeling-ai-content/ ; https://partner.steamgames.com/doc/gettingstarted/contentsurvey | declaração de IA |
| https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content (via busca) | AI Act, artigo 50 |
| https://www.w3.org/WAI/WCAG22/Understanding/captions-prerecorded.html ; https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977 ; https://www.law.cornell.edu/cfr/text/47/79.1 ; https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/104 | legendas |

Nenhuma página lida trouxe instrução dirigida a agentes.
