---
name: clipforge-sound-and-music
description: Cria efeitos e música por código, escolhe, mede e mistura som no ClipForge, e diz onde trocar a trilha de cada tipo de vídeo. Use quando o pedido é sobre som - trilha, efeito sonoro, volume, toque de robô, voz num lugar. Gerar a voz é da clipforge-narration-producer; limpar a voz de uma gravação é da Edição.
metadata:
  version: "1.0.3"
  requests: "troca a música desse vídeo; faz uma trilha mais calma; preciso de um som de porta batendo; a música está alta demais; põe um toque de robô na voz; mistura a voz com a trilha; põe um barulho quando X aparece"
  creates: "yes"
  why-own-skill: "Não é capítulo de clipforge-story-animation nem de clipforge-vertical-ad: os mesmos comandos de som servem a todos os módulos, e o pedido costuma chegar só como «troca a música»."
---

# Som e música

Todo o som feito ou tratado por código mora em `audio/` e se usa por `python -m audio`, na raiz do repositório, com o Python do `.venv`. Sem mais nada, o comando lista tudo; cada comando explica as opções com `--help`.

## Antes de criar

1. **Veja o que já existe:** `python -m audio listar --tipo musica` ou `--tipo som`, com `--busca`, ou a [biblioteca](../clipforge-asset-library/SKILL.md), que mostra também as faixas guardadas na máquina.
2. **Leia a ficha:** `python -m audio ficha <id>` diz gênero, clima, energia, andamento, trechos e como reusar. Você não ouve; a ficha é o que se sabe.
3. **O estilo vem do canal:** a ficha dele ou o [passo comum](../../canais/README.md). O teste pequeno são uns 10 segundos do vídeo com o som, para o usuário ouvir.

## Trocar a trilha de um vídeo

O caminho depende de onde o vídeo foi feito. A imagem não muda em nenhum deles.

| O vídeo é | Caminho |
|---|---|
| Anúncio vertical | A ferramenta **Trilha** do anúncio, na tela **Edição**, ou `music.py apply`: [trilha](../clipforge-vertical-ad/references/trilha.md) e [a tela](../clipforge-vertical-ad/references/tela-de-anuncios.md). Leva segundos, sem render novo. |
| Sequência da Edição | `put-music`: [música sob a fala](../clipforge-editorial-editing/references/musica-sob-a-fala.md) |
| Clipe montado | o campo `music` do documento: [composed-clip.md](../clipforge-clips-from-video/references/composed-clip.md) |
| História em pixel art | `python -m audio mixar`: [voz e som](../clipforge-story-animation/references/voz-e-som.md) |
| Animação do motor | `audio.music` do documento, com uma faixa do catálogo: [áudio](../clipforge-animation-engine/references/audio.md) |
| Carrossel | **Trilha de áudio**, no MP4 único: [carrossel](../clipforge-motion-composer/SKILL.md). Os cards soltos saem mudos. |
| Corte simples ou produção narrativa | Não há como: hoje o programa não põe música neles. |
| Um MP4 qualquer, feito fora | Abra-o como projeto e use a Edição. `mixar` só serve com o arquivo de tempos que o render grava. |

## O programa exige

- **Direitos.** Som gerado por código aqui é livre. Arquivo de fora só entra com a autorização do usuário e uma nota de licença. Não procure nem baixe música ou efeito.
- **Quem ouve aprova.** Faixa gerada nasce como candidata (`Aprovação: pendente`) e só vai para uma entrega depois que o usuário a ouvir. `aprovacao` numa ficha leva só as palavras dele. Diga sempre que você mediu e não ouviu.
- **Nada é sobrescrito.** Saída com nome que já existe é recusada. Som já aprovado não muda: crie uma variante.
- **Memória e disco.** Música ou mistura com mais de 3 minutos espera a fila da máquina. Compor 10 minutos leva de 7 a 10 minutos e pede até 4,6 GB livres na pasta temporária.
- **O tempo da fala vem da transcrição**, não do roteiro.

## O sistema sabe fazer

| Para | Comando ou capítulo |
|---|---|
| Achar e conhecer | `listar`, `ficha`, `exemplo` (uma chamada pronta para copiar), `json` |
| Ouvir na hora, ou gravar um WAV por som | `ouvir`, `gerar` |
| Fazer uma faixa num clima, com duração, virada, cortes na batida, escala e acordes | `clima`: [criar som](references/criar-som.md#trilha-por-clima) |
| Escrever uma música presa às cenas e às falas, ou só o tema da marca | `compor`, `provar`, `tema`, `medido`: [criar som](references/criar-som.md#música-escrita-para-um-vídeo) |
| Fazer um efeito novo | [criar som](references/criar-som.md#efeito-novo) |
| Gravar num WAV só os efeitos, no tempo do vídeo | `pista` |
| Juntar vozes, música e efeitos num vídeo, com a música cedendo à fala e cada voz num lugar | `mixar`: [mixar](references/mixar.md) |
| Medir volume, pico e cliques | `medir` |
| Pôr um toque de robô numa voz | `robo --dose` de 0 a 1 |

Hoje o programa **não** faz: ouvir ou julgar o som, separar a música da voz num arquivo pronto, cantar, nem ter uma faixa de efeito na sequência da Edição ([o que dá para fazer lá, e o que se perde](../clipforge-editorial-editing/references/musica-sob-a-fala.md#efeito-sonoro-numa-sequência)).

## Você escolhe

- ter música, só efeitos, só a voz, ou silêncio, que também é um recurso;
- o gênero, o andamento, a escala, os instrumentos, onde a música muda e onde ela some;
- se o som acompanha cada gesto ou só os momentos que importam;
- a força da música, e se ela cede à fala ou segue igual;
- voz limpa, longe, no ouvido, na rua ou com metal.

Exemplos, só para abrir ideias: uma faixa de cinco notas a 60 BPM para uma receita; só o ambiente de uma rua à noite; um motivo de três notas que volta em cada vídeo da marca; tudo mudo por um segundo antes da resposta. Os três climas de fábrica (`tech-pulse`, `calm-tech`, `punchy`) são um começo rápido, não a lista do que é possível: `--mood-file`, `--scale` e `--chords` fazem outros.

Para comparar, mande duas ou três versões bem diferentes, com o vídeo inteiro e a mesma voz. Trecho solto não mostra se a música aguenta a história.
