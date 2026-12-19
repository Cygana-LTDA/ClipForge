# Documento de cena pelos comandos `scene3d.author`

Conteúdo:

- [Comandos](#comandos)
- [`new`: o primeiro documento](#new-o-primeiro-documento)
- [`event`: luz na palavra certa](#event-luz-na-palavra-certa)
- [`set`: comentário vira revisão](#set-comentário-vira-revisão)
- [Limites](#limites)

O documento (`clipforge.scene3d-document` v1) é dado, nunca código. O contrato
completo está em `docs/index.html#cenario-3d-documento`, e as fixtures em `scene3d/fixtures/documents/` mostram uma regra por
arquivo. Aqui fica o jeito de escrever sem editar JSON à mão.

## Comandos

| Comando | Para quê |
|---|---|
| `new` | Primeiro documento: salas presas aos takes do `edit.json`, `timing`, visual, câmera e o lugar da pessoa em cada take com gravação. |
| `event` | Evento de luz preso a uma palavra do take (`--word`), ou a segundos do início numa sala sem fala (`--at`). |
| `set` | Uma mudança dentro de uma sala (`--room`), ou num campo global (`--global`: câmera, visual, marca). |
| `diff` | Diferença entre duas revisões, com as salas, as props e as luzes pelo id. |
| `revisions` | Lista as revisões guardadas de um documento. |
| `attach` | Põe a cena no `edit.json` do anúncio como fonte `scene3d` ([integracao.md](integracao.md)). |

Todos validam o resultado com o validador do módulo (`scene3d/validate`) antes de
gravar. Com erro, nada é gravado, e a saída traz o código, o caminho JSON e a
mensagem do validador (código de saída 2). Os avisos aparecem depois da
diferença e nunca são escondidos.

Cada gravação guarda o conteúdo anterior, sem mudar, em
`<pasta>/revisoes/<nome>.rNNN.json`, numerado em ordem e nunca sobrescrito. O
arquivo atual é sempre a revisão mais nova. Vale também para o `edit.json`
quando o `attach` muda.

## `new`: o primeiro documento

```powershell
& $py -m scene3d.author new --edit edit.json --out cena/scene.json --brand pixel `
    --look sala-servidor-fria --room rack:sala-servidor:R1 --cast R1=leon `
    --title "Pixel: o escritório onde tudo quebra"
```

- `--room id:kit:TAKE` prende a sala a um take; `--room id:kit:1.5s` é uma sala
  sem fala, que dura 1,5 s (o corredor entre duas salas do deslize). As salas
  ficam na ordem dos `--room`, e a cena cobre os takes do primeiro ao último
  preso a uma sala (`timing.takes`), sem buraco.
- `--cast TAKE=slot` põe a pessoa no take, no modo camada, na marca da sala
  inicial. A imagem dela é a primeira camada com `matte` daquele take no
  `edit.json` (`takes[].layers`).
- `--rig static` (padrão) ou `dolly-lateral` (o deslize com pilastra que esconde
  o corte entre salas).
- Sem `--replace`, o `new` não substitui um documento que já existe; ajuste com
  `set` e `event`.

**Salas iniciais** (`scene3d/author/starters.py`, revisadas no Git): a
`sala-servidor` é a sala do rack do piloto (o rack aberto e os equipamentos
desenhados por código, os «props procedurais») e a `escritorio-pequeno` é o
escritório do teste do deslize da F3, ambas já calibradas na RX. Elas só poupam
digitação: cada valor é um campo comum do documento e passa pelo validador.
Kit, visual, preset de luz e ação de evento novos são mudança de código
(`scene3d/validate/registry.py` e o construtor), nunca do documento.

## `event`: luz na palavra certa

```powershell
& $py -m scene3d.author event --document cena/scene.json --room rack `
    --do off --target teto-fluorescente --word para
```

A palavra é procurada no `text` do take sem caixa, acento nem pontuação («manhã.»
casa com `manha`). Palavra que não existe ou que aparece mais de uma vez é erro
com a lista de índices; escolha com `--nth 2`. O documento guarda o índice da
palavra, e o tempo vem do `words.json` do build do anúncio (a transcrição). Ações:
`flicker`, `off`, `on` (com `--target`, o preset ou o id da luz) e `blackout`
(sem alvo). O piscar respeita a regra de flash do motor de animação (no máximo
3 por segundo); o render avisa no manifesto se passar.

## `set`: comentário vira revisão

```powershell
& $py -m scene3d.author set --document cena/scene.json --room rack --path props/carrinho/at --value "[-0.9, 0.0, -2.25]"
& $py -m scene3d.author set --document cena/scene.json --room rack --path lights/0/at --value "[0.0, 2.6, -1.9]"
& $py -m scene3d.author set --document cena/scene.json --global --path camera/focal --value 28
```

- O caminho é um JSON Pointer dentro da sala; a barra inicial é opcional (no Git
  Bash, escreva sem ela, porque o MSYS troca `/props` por um caminho do disco).
  Em `props`, `lights` e `cast`, o id ou o slot servem no lugar do índice.
- `--value` é JSON (`3.8`, `"texto"`, `[0, 1, 2]`); `--remove` tira o campo.
- O id da sala não muda por `set` (aprovações e histórico usam o id).
- `--global` muda todos os takes: use só quando o comentário for da peça inteira
  (lente, visual). A aprovação de cada sala cai.
- Coordenadas em metros, Y para cima, na referência da própria sala: x para a
  direita, z para a câmera, z = 0 na parede aberta.

Se o comentário mexe na fala, no corte ou na duração, a mudança vai para o
`edit.json` (Skill do anúncio), e a sala acompanha o take.

## Limites

- **Licença.** Só assets do catálogo com licença aceita: CC0 (Poly Haven e
  ambientCG) e, desde 19/12/2026, CC BY 4.0 ou 3.0 com o crédito (`attribution`)
  no catálogo, que vai na descrição do post. CC BY-SA (ainda em aberto), «uso
  editorial», NC e ND estão fora. O título de um modelo pode mentir («[CC0]» com
  licença CC BY): vale o campo oficial, que o catálogo grava. Asset novo pede
  download explícito com o OK do usuário. Os do Sketchfab (os balcões, por exemplo)
  o usuário baixa à mão com o login dele: `python -m scene3d.library fetch` diz a
  página, o formato e onde pôr cada arquivo, e confere o SHA-256 depois.
- **Balcões.** 12 no catálogo desde 19/12/2026, com o tampo, a profundidade e o lado
  fechado na `notes` de cada um; vários têm a frente fechada para −z no glTF e
  pedem `rotation` 180 (ou 90) para a frente ficar para a câmera. Leia a `notes`
  antes de pôr a pessoa atrás de um.
- **Crédito do CC BY.** `python -m scene3d.library credits cena/scene.json --out
  creditos.txt` mostra o texto pronto para a descrição do post (título, autor,
  link, licença). O render grava `<saída>.creditos.txt` e o build do anúncio grava
  `<entrega>.creditos.txt` ao lado do MP4; cena só de CC0 não gera arquivo. Diga
  ao usuário que o crédito está pendente: publicar é dele.
- **Memória de vídeo por sala.** 64 equivalentes 2k de textura e 4 M de
  triângulos (aviso em 48 e 3 M), medidos na F0 para os 8 GB da RX com folga
  para o resto da máquina. O EEVEE pode derrubar o driver sem aviso quando a
  memória acaba; o limite existe por isso.
- **Tamanho.** Até 12 salas, 64 props, 8 luzes, 32 eventos e 4 pessoas por sala;
  tamanhos dentro da faixa de cada kit.
- **Quadro.** 1080×1920 a 30 fps, nada acima.
- **Pessoa.** Sempre filmada: nada de pessoa ou personagem 3D. O modo camada é o
  padrão; o cartão é só com a câmera parada (teste da F2) até a F4.
