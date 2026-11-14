# Interface e legendas verticais

Atualizado em 14 de novembro de 2026.

## Estrutura da interface

O frontend usa quatro visões explícitas, sem remover os fluxos anteriores:

- **Visão geral** consolida projetos, transcrições, cortes e exports, além de
  mostrar o fluxo de produção local;
- **Projetos** é a biblioteca própria de vídeos recentes;
- **Edição** abre um vídeo individual e mantém player, transcrição, candidatos
  P3, criação de cortes, editor não destrutivo P4 e automações/métricas P5;
- **Monitoramento** preserva canais, descobertas, aprovação e download.

A linguagem visual deriva do mockup `novo frontend desing .png`: fundo escuro,
hierarquia compacta, navegação lateral e acento verde. A pedido do usuário, a
interface não usa gradientes; profundidade vem de superfícies sólidas, bordas e
contraste.

Em telas estreitas, a barra lateral vira navegação inferior. O conteúdo,
formulários e editores passam a uma coluna sem ocultar os recursos P3–P5.

## Pesquisa aplicada às legendas

Fontes primárias consultadas:

- o [TikTok for Business](https://ads.tiktok.com/business/en/guides/video-advertising-guide)
  recomenda 9:16, 1080×1920 e conteúdo essencial dentro das safe zones da UI;
- a [documentação oficial do Google Ads](https://support.google.com/google-ads/answer/13547298)
  recomenda 1080×1920 e fornece uma zona segura universal para vídeos
  verticais, pois botões e chamadas variam por inventário;
- o [guia de timed text da Netflix](https://partnerhelp.netflixstudios.com/hc/en-us/articles/217350977-English-USA-Timed-Text-Style-Guide)
  limita legendas a duas linhas e recomenda quebra em pontos linguísticos
  naturais.

Essas recomendações viraram os seguintes parâmetros do ClipForge:

- agrupamento padrão de até 32 caracteres por cue, mantendo timestamps de
  palavras e separação por silêncio;
- fonte Arial bold equivalente a aproximadamente 55 px no quadro final
  1080×1920;
- margens laterais equivalentes a aproximadamente 90 px;
- posição inferior com aproximadamente 420 px reservados para UI das
  plataformas;
- contorno escuro fino e sombra mínima, sem caixa opaca pesada;
- até duas linhas no fluxo gerado automaticamente;
- preview P4 com a mesma proporção, posição e indicação da safe zone do FFmpeg.

O SRT continua sendo um artefato aberto e o documento de edição continua
preservando o texto integral do usuário. O redesign muda agrupamento e
apresentação, não a transcrição original nem revisões já persistidas.

## Verificação visual

O render de referência fica em `artifacts/subtitle-redesign.png`. Ele foi
produzido pelo mesmo filtro `subtitles`/libass usado no FFmpeg e confirma fonte,
contorno, largura e posição em 1080×1920. A captura antiga permanece em
`artifacts/subtitle-current.png` apenas para comparação local.
