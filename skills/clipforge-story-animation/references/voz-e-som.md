# Voz e som

**Situação:** duas histórias já passaram por aqui com vozes geradas no site do ElevenLabs. O que está abaixo veio delas.

Conteúdo: [História sem fala](#história-sem-fala) · [Conseguir as falas](#1-conseguir-as-falas) · [Medir e ajustar](#2-medir-e-ajustar) · [Trilha e efeitos](#3-trilha-e-efeitos) · [Conferir](#4-conferir)

## História sem fala

O que muda em cada passo, num lugar só. O resto do fluxo e os quatro portões continuam.

| Passo | O que muda |
|---|---|
| Roteiro | Diga nele que ninguém fala, e o que conta a história no lugar: gesto, som, texto na tela. O arquivo `<nome>.falas.json` continua existindo, com a lista vazia: `[]`. Tire as falas de exemplo que o `novo.py` pôs. |
| Planos | Todo plano leva `dur=`, em segundos, porque não há voz para dar o tempo. Sem ele, `video.py planos` para e pede. Tire `falas=` dos planos de exemplo. No `esqueleto.py`, plano sem duração sai com 2 s e a marca FALTA. |
| Portão 3 | «Você aprova o vídeo mudo para eu pôr o som, ou quer ajustes?» Ninguém pergunta por vozes. |
| Medir | Pule. `voz.py medir` responde «não há falas». Nada estica: a duração é a dos planos, e não há segundo `final` por causa da voz. |
| Som | `-` no lugar da pasta de áudios. Os efeitos se prendem ao plano, com `{"plano": 14}`, e não à fala. |

```powershell
& $py -m audio mixar <video.mp4> <tempos.json> - <saida.mp4> --trilha <faixa.wav> --efeitos <lista.json>
```

- **Só com efeitos, ou só com música,** também vale. Sem nenhum dos dois, não há o que misturar: a entrega é o próprio MP4 mudo, e o portão 4 é sobre ele.
- **Falas escritas, sem voz,** são outra opção: as falas existem no arquivo e aparecem na tela, com o tempo de ler ([legenda muda](direcao.md)). Aí a lista não é vazia, e `dur=` só é preciso no plano sem texto.
- **Vídeo que volta ao começo sem emenda** pede que o som também dê a volta. O exemplo é `pixelstudio/historias/shiva-hd-por-dentro/trilha.py` ([Som](../../../audio/README.md)).

## 1. Conseguir as falas

Um arquivo por fala, com o id no nome: `<nome>-f01.wav`. **Quem faz cada voz** se pergunta no passo 1, com o contexto, e fica escrito no roteiro; aqui, só confirme. Se ninguém perguntou, pergunte antes de tudo.

- **Gravadas:** mande a lista das falas com a intenção de cada uma. Peça duas versões das que são piada. Quem grava precisa concordar com o uso.
- **Geradas:** pela Skill [`clipforge-narration-producer`](../../clipforge-narration-producer/SKILL.md), com o motor e o perfil do idioma. Ela é feita para um narrador; numa conversa, gere
  um perfil por personagem e separe por fala. Voz clonada só da pessoa que autorizou, e nunca para um personagem que pareça outra pessoa real.
- **Num site de vozes, na conta do usuário:** só quando ele pedir. O que as duas primeiras histórias ensinaram:
  - Confira antes a licença: áudio do plano grátis do ElevenLabs é só para teste e não ganha licença depois. Para publicar, gere de novo no plano pago. Assinar é do usuário.
  - Voz de outro país sai com sotaque em português. Procure as nativas; as marcadas como premium não abrem no plano grátis.
  - Marca de direção curta e seca (`[deadpan]`, `[serious]`) saiu melhor que marca de respiração ou emoção forte, que virou gemido.
  - Gere todas as falas de um personagem num bloco só, para a voz não mudar. Transcreva o bloco com o Whisper e separe com `voz.py cortar`: ele confere as palavras contra o roteiro, corta nos silêncios e
    leva o começo de cada fala para a borda do som, que o Whisper erra depois da pausa.
  - Mande os áudios ao usuário e deixe a escolha com ele: você não ouve o timbre.
- **Toque de robô** (opção, para personagem que é máquina): `--dose` em `voz.py cortar`, ou `python -m audio robo` numa gravação solta. Mande mais de uma dose, por exemplo 0.25 (leve) e 0.45 (médio), ao lado da voz limpa.

- **Narrador:** uma voz só do começo ao fim. Cada frase continua com o seu id e o seu arquivo; se a narração veio inteira num áudio, separe por frase antes de medir.
- **Criança:** gravação só com autorização de quem responde por ela, e sem o nome em arquivo nenhum. Nenhuma voz infantil foi escolhida nem testada aqui: as outras saídas são um adulto interpretando, um narrador que conta
  o que ela diz, ou a personagem sem fala. Nunca clone voz de criança.

A referência de voz do usuário nunca é copiada nem versionada.

## 2. Medir e ajustar

`voz.py medir` lê a duração útil de cada áudio e grava uma versão nova das falas (`<nome>.falas-v2.json`, `-v3`…). O vídeo passa a ler a mais nova: dali em
diante, corrija o texto nela, não no `.falas.json` original. Para a palavra acender na hora certa, dê o tempo das palavras vindo da transcrição
Whisper do próprio áudio (`<id>.palavras.json`); o texto do roteiro não serve de relógio. O Whisper entra na [fila da
máquina](../../clipforge-vertical-ad/references/fila-da-maquina.md).

O comando diz quanto o vídeo cresceu. Se passar da duração do contexto, corte os planos do «se ficar longo», nesta ordem: plano sem fala, reação repetida, detalhe. Não acelere a voz.

Depois da medida, olhe de novo as pausas: a da piada costuma precisar de mais tempo com voz do que mudo.

## 3. Trilha e efeitos

Com ou sem música, qual e onde ela some, e se há efeitos: é do estilo aprovado desta história. Nada daqui é obrigatório.

| De onde vem | Quando serve |
|---|---|
| Tema da marca, já no acervo (`python -m audio listar --tipo musica`) | outro vídeo da mesma marca: `python -m audio tema <id> <segundos> <saida.wav>` |
| Música escrita para o vídeo (`audio/acervo/musicas/`) | história com viradas que a música deve acompanhar |
| Faixa pronta, licenciada ou gerada: [`trilha.md`](../../clipforge-vertical-ad/references/trilha.md) | música de fundo, sem encontro marcado com a cena |
| Efeitos do acervo (`python -m audio listar --tipo som`) | qualquer canal: são livres, em código próprio, sem amostra |

Os comandos e o formato da lista estão em [Som](../../../audio/README.md#comandos). O que as primeiras histórias ensinaram:

- **Leia a ficha antes de escolher uma música** (`python -m audio ficha <id>`): gênero, clima, trechos, para que cena serve e como reusar. Você não ouve; ela é o que se sabe. Música sem ficha completa não entra no acervo.
- **Escolher ouvindo.** Uma opção é fazer três versões inteiras da música, de gêneros diferentes, com o vídeo e as mesmas vozes (ou mudo, se ainda não há voz), e deixar o usuário escolher. Trecho solto não mostra se ela aguenta a história.
- **Efeito no quadro da ação.** O que tem de cair no gesto é o ataque do som, não o começo do arquivo; a ficha diz quanto um vem depois do outro. Prenda ao plano ou à fala, nunca ao segundo do vídeo.
- **Silêncio também é efeito.** Calar tudo, música inclusive, pode ser a piada: `{"silencio": {"plano": 14}}`, com `menos` para o único som que fica.
- **O relógio segue a música.** Um tique-taque fora do pulso soa como erro. Na lista, `"passo": {"trecho": "ronda"}` lê o pulso que a música gravou.
- **A música cede** (`cede_db`) só enquanto um efeito importante soa.
- **Vozes novas mudam as durações:** rode `final`, componha e misture de novo com o `-tempos.json` novo. Antes disso, `python -m audio provar` mostra que trecho sairia do andamento.

`python -m audio mixar` põe cada fala no tempo, abaixa a música embaixo da voz e não mexe na imagem. Com `--cama`, música e efeitos feitos um para o outro mantêm a relação entre eles; sem ela, `--volume-trilha` muda o nível
de uma faixa qualquer. Ele não iguala as falas sozinho: a que está bem mais alta ou baixa vira aviso, com a linha pronta (`{"fala": "x-f03", "volume_db": 4}` na lista de `--efeitos`). Sussurro e grito ficam como estão.

**De onde a voz vem** (opção; sem ela, a voz sai como foi gravada). Serve quando a cena pede que se ouça a distância: alguém chama do outro lado da rua, um segredo ao ouvido, um aviso na estação. É uma linha na lista de `--efeitos`,
por personagem ou por fala, com o formato em [Som](../../../audio/README.md#comandos):

```json
[{"personagem": "grilo", "voz": {"lugar": "rua", "distancia": "longe", "lado": -0.4}},
 {"fala": "x-f07", "voz": {"lugar": "ouvido"}}]
```

- Só mexe no som: não precisa medir de novo nem refazer o vídeo.
- No alto-falante do celular o lado some. Distância que importa para a história vai em `distancia`, não em `lado`.
- Fala longe é mais baixa, e a música não abaixa por causa dela. Quando música ou efeito a encobrem, `mixar` avisa: suba a fala (`volume_db` na mesma linha), use `média` ou baixe o que está por cima (`--volume-trilha`, ou o
  `volume_db` do efeito). Com `--cama` isso acontece mais, porque a música fica mais perto da voz. Se todas as falas estão longe, `volume_db` nelas sobe a música junto: baixe a trilha. Confira as palavras com o Whisper.
- A gravação precisa ser seca. Eco que já veio nela não sai, e «ouvido» não o esconde.

Quem gera o som não ouve. Meça (`python -m audio medir`: volume, pico, cliques), **diga que não ouviu** e peça a audição antes de chamar de pronto. O que o usuário aprovar entra no acervo, com as palavras dele.

## 4. Conferir

Ouça do começo ao fim quando puder. Quem não pode ouvir mede (volume, fala cortada, tempo de cada id), **diz que não ouviu** e pede a audição do usuário.
