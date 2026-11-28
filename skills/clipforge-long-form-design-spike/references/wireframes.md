# Editor narrativo · wireframes e roteiro de teste

Os wireframes cobrem revisão pelo roteiro, edição pelo tempo e o contexto de cada cena. No protótipo, os dois modos compartilham posição do cursor, cena e asset selecionados. A prévia exibe o frame do proxy no cursor. O inspetor mantém as alterações em um rascunho temporário.

## Story view

```text
┌───────────────────────────────┬──────────────────────────────────┐
│ Prévia no cursor              │ Inspetor da cena                 │
│ frame · tempo no proxy        │ capítulo · intervalo · asset     │
│ picos de áudio                │ [asset ▼] [Aplicar] [Restaurar]   │
├───────────────────────────────┼──────────────────────────────────┤
│ Sequência · Story / Timeline  │ Biblioteca                       │
│ [Anterior] [Cena nº] [Ir]     │ [Filtrar assets]                 │
│ tempo  · cena · capítulo     │ miniatura · nome · origem        │
│ tempo  · cena · capítulo     │ miniatura · nome · origem        │
│ estado da seleção             │ miniatura · nome · origem        │
└───────────────────────────────┴──────────────────────────────────┘
```

Uma cena por linha permite rever a ordem narrativa e selecionar trechos com o teclado. Em produção, a linha deve resumir roteiro, narração e alertas factuais ou editoriais, com acesso aos claims e às fontes. O campo de cena permite saltar a um bloco distante, mesmo que a linha esteja fora da janela renderizada. As setas verticais selecionam e focalizam a cena anterior ou seguinte a partir da linha ativa.

## Timeline view

```text
┌──────────────────────────────────────────────────────────────────┐
│ Prévia no cursor · mesmo inspetor e mesma biblioteca             │
├──────────────────────────────────┬───────────────────────────────┤
│ Story / Timeline · [Zoom ▼]      │ Biblioteca                    │
│ Tempo     00:00   00:05  00:10   │ [Filtrar assets]              │
│ Vídeo     [cena 1][cena 2][… ]  │ asset · licença · download    │
│ Narração  [voz]   [voz]   […]    │ asset · licença · download    │
│ Música    [cama musical……    ]   │                               │
│ Legendas  [c][c][c][c][c][c]     │                               │
│ Estado da seleção e do cursor   │                               │
└──────────────────────────────────┴───────────────────────────────┘
```

A timeline mostra intervalos simultâneos de vídeo, narração, música e legendas. `Tab` oferece um único ponto de entrada para a janela temporal. Nela, `←` e `→` movem o cursor em um segundo e `Home` e `End` levam o cursor aos extremos. As setas são locais à janela, preservando o comportamento nativo dos outros controles. A biblioteca e o inspetor ficam disponíveis pelas duas visualizações. A edição por formulário permite concluir a troca de asset sem arrastar. Em produção, o inspetor também precisa mostrar controles contextuais de áudio, enquadramento, transição e legenda. A biblioteca deve expor proveniência, licença e estado de cada download.

## Tarefas de referência

| Duração | Volume da fixture | Trabalho de edição | Cobertura da prova |
|---|---:|---|---|
| 5 min | 60 cenas, 600 cues | Conferir gancho e ordem das primeiras cenas, procurar outra imagem de apoio, rever a troca e o enquadramento no corte seguinte. | Navegação inicial, seleção sincronizada, substituição de asset, frame do proxy no cursor. |
| 15 min | 180 cenas, 1.800 cues | Saltar entre blocos distantes, corrigir uma imagem de demonstração e examinar o contexto das faixas de narração, música e legendas. | Saltos, contagem dos elementos montados, zoom, scroll e inspeção do proxy. |
| 30 min | 360 cenas, 3.600 cues | Abrir uma cena a partir de um link de revisão, trocar seu asset, passar para a timeline, conferir extremos e retomar o link. | Deep link, roteiro por teclado, estado compartilhado, automação por papéis e nomes e janela virtualizada no fim do projeto. |

O corpus repete três intervalos de cinco segundos de um proxy local. Ele estressa a quantidade de elementos e a navegação temporal. Acesso a centenas de proxies únicos, composição multifaixa em movimento, mixagem, transições, ripple edit e latência da API exigem outros ensaios antes do editor definitivo.

## Divisão proposta

| Camada | Responsabilidade |
|---|---|
| React/Vite | Story view, timeline com janela virtual, acessibilidade, seleção, rascunho local, proxies de leitura e apresentação do estado e dos jobs. |
| ASP.NET | Validar comandos e revisões, persistir documentos imutáveis, expor estado e capacidades, coordenar cancelamento e fila e distribuir artefatos locais por identidade. |
| Worker e fila | Executar tarefas demoradas com limites de recursos. Materializar proxies, thumbs, waveform e renders; manter telemetria e estado retomável. |
| FFmpeg/ffprobe | Ler e inspecionar mídia, decodificar, produzir proxies e compor prévia e render a partir de um plano derivado da mesma revisão. |

Use a grade de frames e as referências imutáveis aos assets na revisão. Seek, zoom, cache e layout pertencem à interface. Para faixas irregulares em produção, substitua o índice direto dos fixtures por uma consulta de intervalos que retorne apenas o trecho visível, com margem de pré-carregamento. Prefira cache por identidade e carregamento sob demanda. Valide paridade entre composição dinâmica e saída final com fixtures que incluam efeitos, lacunas, transições e mixagem.
