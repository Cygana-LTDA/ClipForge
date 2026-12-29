import type { Operation } from '../base/sequenceAssembly'
import type { ReviewMode } from '../base/sequenceReviewApi'
import type { ToolIconName } from './toolIcons.ts'

/**
 * Everything Edição can do, in one place. The bar, the shelf, the search and the card that shows an example read from here, so a tool
 * without an icon, a name, a phrase or an example does not exist (tests/tools.test.ts and tests/toolCards.test.ts).
 */
export type Area = 'cuts' | 'edit' | 'color' | 'review'
export type ToolGroup = 'speech' | 'clips' | 'broll' | 'sound' | 'titles' | 'captions' | 'transition' | 'zoom' | 'fit' | 'color' | 'graphics' | 'versions' | 'project'
/** The panels with their own list of things to choose from. They open on the shelf, at the left. */
export type ShelfPanel = 'transcript' | 'broll' | 'music' | 'graphics' | 'history' | 'new-version' | 'source' | 'activity'
export type CutsPanel = 'renders' | 'candidates' | 'new-cut' | 'metrics'

/** The part of a long form that the tool is about: the rest stays in the form, closed. */
export type FormFocus = 'fit' | 'crop' | 'framing' | 'blur' | 'transition' | 'motion' | 'title' | 'caption-style' | 'highlight'
/** Which form opens, on the right, and what it already brings filled. */
export type FormOpening = {
  op: Operation['op']; focus?: FormFocus; words?: boolean; kind?: 'video' | 'audio'
  /** A ready choice of that form: a transition, a zoom or a way of entering the screen. */
  preset?: string
}
export type ToolOpening = { form: FormOpening } | { shelf: ShelfPanel } | { review: ReviewMode | 'context' | 'accounts' } | { cuts: CutsPanel } | { area: Area }
  /** Handled by the page itself. */
  | { act: 'undo' | 'redo' | 'search' }
  /** Done at once on the timeline (src/sequence/timeline/useGestures.ts). */
  | { act: GestureAct }
  /** A panel of the vertical ad on the screen (src/editing/ad). */
  | { ad: true }
/** What the timeline does without a form. */
export type GestureAct = 'split' | 'delete' | 'delete-space' | 'trim-start' | 'trim-end' | 'move-before' | 'move-after' | 'magnet'

export type Tool = {
  id: string; name: string; phrase: string; icon: ToolIconName
  /** Other words somebody may look for. */
  also?: string; shortcut?: string
  /** Where it is on the shelf. The ones without a group are in another area or on the top bar. */
  group?: ToolGroup
  opens: ToolOpening
}

export const areas: { id: Area; name: string; phrase: string; icon: ToolIconName; anchor: string }[] = [
  { id: 'cuts', name: 'Cortes', phrase: 'Vídeos curtos tirados desta gravação', icon: 'cuts', anchor: 'editing-renders' },
  { id: 'edit', name: 'Editar', phrase: 'Montar o vídeo na linha do tempo', icon: 'edit', anchor: 'editing-sequence' },
  { id: 'color', name: 'Cor', phrase: 'Corrigir a cor e dar um estilo', icon: 'color', anchor: 'editing-color' },
  { id: 'review', name: 'Revisar', phrase: 'Conferir, escutar e gerar o vídeo', icon: 'review', anchor: 'editing-review' },
]

export const groups: { id: ToolGroup; name: string; phrase: string; icon: ToolIconName }[] = [
  { id: 'speech', name: 'Fala', phrase: 'O que foi dito no vídeo. Clique numa frase para ir até ela.', icon: 'speech' },
  { id: 'clips', name: 'Trechos', phrase: 'Cortar, juntar e mudar a ordem.', icon: 'clips' },
  { id: 'broll', name: 'B-roll', phrase: 'Uma imagem ou outro vídeo por cima, enquanto a fala continua.', icon: 'broll' },
  { id: 'sound', name: 'Som', phrase: 'Voz, volume e música.', icon: 'music' },
  { id: 'titles', name: 'Títulos', phrase: 'Texto grande na tela.', icon: 'text' },
  { id: 'captions', name: 'Legenda', phrase: 'O texto do que está sendo falado.', icon: 'caption' },
  { id: 'transition', name: 'Transição', phrase: 'Como um trecho entra no lugar do outro.', icon: 'transition' },
  { id: 'zoom', name: 'Zoom', phrase: 'Chegar perto, afastar e mover a câmera.', icon: 'zoom' },
  { id: 'fit', name: 'Encaixe', phrase: 'Como a gravação ocupa a tela.', icon: 'frame' },
  { id: 'color', name: 'Cor', phrase: 'Corrigir a cor e dar um estilo.', icon: 'color' },
  { id: 'graphics', name: 'Gráficos', phrase: 'Animações feitas no ClipForge, por cima do vídeo.', icon: 'chart' },
  { id: 'versions', name: 'Versões', phrase: 'Tudo o que você gravou. Nenhuma versão se perde.', icon: 'history' },
  { id: 'project', name: 'Projeto', phrase: 'O vídeo original e o tempo de trabalho.', icon: 'project' },
]

export const tools = [
  { id: 'transcript', group: 'speech', name: 'O que foi dito', phrase: 'Leia a fala e vá até uma frase', icon: 'speech', also: 'transcrição transcrever texto whisper retranscrever', opens: { shelf: 'transcript' } },
  { id: 'trim-words', group: 'speech', name: 'Aparar pela fala', phrase: 'Fica só da palavra que você escolher até outra', icon: 'trim', also: 'cortar texto palavras transcrição', opens: { form: { op: 'trim', words: true } } },

  { id: 'split', group: 'clips', name: 'Dividir', phrase: 'Corta em dois onde está a linha', icon: 'split', also: 'cortar separar tesoura', shortcut: 'Ctrl B', opens: { act: 'split' } },
  { id: 'delete', group: 'clips', name: 'Apagar', phrase: 'Tira o que está escolhido e fecha o espaço', icon: 'remove', also: 'excluir remover deletar', shortcut: 'Delete', opens: { act: 'delete' } },
  { id: 'trim-start', group: 'clips', name: 'Aparar o começo', phrase: 'Tira o que vem antes da linha', icon: 'trimStart', also: 'cortar início encurtar', shortcut: 'Q', opens: { act: 'trim-start' } },
  { id: 'trim-end', group: 'clips', name: 'Aparar o fim', phrase: 'Tira o que vem depois da linha', icon: 'trimEnd', also: 'cortar final encurtar', shortcut: 'W', opens: { act: 'trim-end' } },
  { id: 'delete-space', group: 'clips', name: 'Apagar e deixar o espaço', phrase: 'O resto do vídeo fica onde está', icon: 'space', also: 'vazio buraco lacuna excluir', shortcut: 'Shift Delete', opens: { act: 'delete-space' } },
  { id: 'move-before', group: 'clips', name: 'Levar para antes', phrase: 'Troca de lugar com o trecho anterior', icon: 'moveBefore', also: 'ordem mover esquerda', shortcut: 'Alt ←', opens: { act: 'move-before' } },
  { id: 'move-after', group: 'clips', name: 'Levar para depois', phrase: 'Troca de lugar com o trecho seguinte', icon: 'moveAfter', also: 'ordem mover direita', shortcut: 'Alt →', opens: { act: 'move-after' } },
  { id: 'magnet', group: 'clips', name: 'Ímã', phrase: 'A borda gruda na linha, nos cortes e nas palavras', icon: 'magnet', also: 'grudar encaixar alinhar', shortcut: 'N', opens: { act: 'magnet' } },
  { id: 'split-at', group: 'clips', name: 'Dividir num tempo exato', phrase: 'Você escreve o instante do corte', icon: 'split', also: 'cortar separar número', opens: { form: { op: 'split' } } },
  { id: 'trim', group: 'clips', name: 'Aparar num tempo exato', phrase: 'Você escreve onde começa e onde termina', icon: 'trim', also: 'cortar início fim encurtar número', opens: { form: { op: 'trim' } } },
  { id: 'move', group: 'clips', name: 'Mover para um tempo exato', phrase: 'Você escreve o novo começo do trecho', icon: 'move', also: 'ordem posição número', opens: { form: { op: 'move' } } },
  { id: 'delete-piece', group: 'clips', name: 'Apagar um trecho da lista', phrase: 'Você escolhe se o espaço fecha ou fica vazio', icon: 'remove', also: 'excluir remover', opens: { form: { op: 'delete' } } },
  { id: 'insert', group: 'clips', name: 'Inserir', phrase: 'Põe mais um pedaço da gravação', icon: 'insert', also: 'adicionar acrescentar corte trecho', opens: { form: { op: 'insert' } } },
  { id: 'pauses', group: 'clips', name: 'Tirar pausas', phrase: 'Acha os silêncios da fala para encurtar', icon: 'pauses', also: 'silêncio encurtar ritmo percepção', opens: { review: 'perception' } },
  { id: 'route', group: 'clips', name: 'Trocar de faixa', phrase: 'Muda a camada do trecho, ou esconde a imagem ou o som', icon: 'route', also: 'camada silenciar mudo esconder', opens: { form: { op: 'route' } } },
  { id: 'add-track', group: 'clips', name: 'Nova faixa', phrase: 'Mais uma camada de imagem ou de som', icon: 'track', also: 'camada trilha adicionar', opens: { form: { op: 'add-track' } } },
  { id: 'fast-fade', group: 'clips', name: 'Transparência rápida', phrase: 'Exporta mais depressa quando há transparência', icon: 'glass', also: 'velocidade exportar opacidade', opens: { form: { op: 'fast-fade' } } },

  { id: 'broll', group: 'broll', name: 'Cobrir a imagem', phrase: 'Outra imagem aparece e a fala continua', icon: 'broll', also: 'b-roll foto vídeo apoio sobrepor', opens: { shelf: 'broll' } },

  { id: 'music', group: 'sound', name: 'Música de fundo', phrase: 'Uma música embaixo da fala', icon: 'music', also: 'trilha som canção baixar ducking', opens: { shelf: 'music' } },
  { id: 'voice', group: 'sound', name: 'Voz do trecho', phrase: 'Limpa e ajusta a voz e o volume', icon: 'sound', also: 'ruído chiado volume balanço tratar áudio ganho', opens: { form: { op: 'finish-audio' } } },
  { id: 'mix-track', group: 'sound', name: 'Volume da faixa', phrase: 'Vale para todos os trechos da faixa', icon: 'mixer', also: 'mixagem mixar silenciar mudo voz áudio ganho', opens: { form: { op: 'mix-track' } } },
  { id: 'sound-fade', group: 'sound', name: 'Som entra e sai suave', phrase: 'O volume sobe no começo e desce no fim', icon: 'soften', also: 'fade áudio aparecer sumir', opens: { form: { op: 'fade', kind: 'audio' } } },
  { id: 'voice-comparison', group: 'sound', name: 'Voz: antes e depois', phrase: 'Escute a voz com e sem o ajuste', icon: 'compare', also: 'comparar escutar tratamento', opens: { review: 'voice-comparison' } },
  { id: 'audio-recovery', group: 'sound', name: 'Menos ruído: escutar', phrase: 'Teste a limpeza do barulho de fundo', icon: 'listen', also: 'chiado redução limpeza som', opens: { review: 'audio-recovery' } },

  { id: 'title', group: 'titles', name: 'Título na tela', phrase: 'Você escolhe quando entra e quando sai', icon: 'text', also: 'texto escrever letreiro cor linha', opens: { form: { op: 'put-title' } } },
  { id: 'segment-title', group: 'titles', name: 'Título do trecho', phrase: 'Fica na tela o trecho inteiro', icon: 'layers', also: 'texto letreiro', opens: { form: { op: 'finish-text', focus: 'title' } } },
  { id: 'delete-title', group: 'titles', name: 'Tirar título', phrase: 'Remove um título da tela', icon: 'remove', also: 'apagar excluir texto', opens: { form: { op: 'delete-title' } } },

  { id: 'word-captions', group: 'captions', name: 'Legendar pela fala', phrase: 'Faz a legenda no tempo de cada palavra', icon: 'caption', also: 'automática gerar transcrição palavra', opens: { form: { op: 'word-captions' } } },
  { id: 'caption-style', group: 'captions', name: 'Letra da legenda', phrase: 'Fonte, tamanho, cor e contorno', icon: 'text', also: 'estilo tipografia aparência', opens: { form: { op: 'finish-text', focus: 'caption-style' } } },
  { id: 'highlight', group: 'captions', name: 'Destacar a palavra', phrase: 'A palavra falada muda de cor ou ganha uma caixa', icon: 'highlight', also: 'karaokê caixa dinâmica', opens: { form: { op: 'finish-text', focus: 'highlight' } } },
  { id: 'put-caption', group: 'captions', name: 'Escrever ou corrigir', phrase: 'Muda o texto ou põe uma legenda à mão', icon: 'pen', also: 'editar erro nova legenda', opens: { form: { op: 'put-caption' } } },
  { id: 'layout-caption', group: 'captions', name: 'Lugar e quebra', phrase: 'Onde a legenda fica e onde muda de linha', icon: 'move2d', also: 'posição linha ajustar', opens: { form: { op: 'layout-caption' } } },
  { id: 'captions', group: 'captions', name: 'Mostrar ou esconder', phrase: 'Liga e desliga a legenda do trecho', icon: 'eye', also: 'ativar ocultar desligar', opens: { form: { op: 'captions' } } },
  { id: 'delete-caption', group: 'captions', name: 'Apagar legenda', phrase: 'Tira uma legenda do trecho', icon: 'remove', also: 'excluir remover', opens: { form: { op: 'delete-caption' } } },

  { id: 'cut', group: 'transition', name: 'Corte seco', phrase: 'Troca direto, sem efeito', icon: 'clips', also: 'sem transição tirar', opens: { form: { op: 'finish-video', focus: 'transition', preset: '' } } },
  { id: 'dissolve', group: 'transition', name: 'Dissolver', phrase: 'Uma imagem some na outra', icon: 'transition', also: 'dissolução misturar crossfade', opens: { form: { op: 'finish-video', focus: 'transition', preset: 'dissolve' } } },
  { id: 'slide-left', group: 'transition', name: 'Deslizar à esquerda', phrase: 'A nova empurra a antiga', icon: 'transition', also: 'empurrar', opens: { form: { op: 'finish-video', focus: 'transition', preset: 'slide-left' } } },
  { id: 'slide-right', group: 'transition', name: 'Deslizar à direita', phrase: 'O mesmo, para o outro lado', icon: 'transition', also: 'empurrar', opens: { form: { op: 'finish-video', focus: 'transition', preset: 'slide-right' } } },
  { id: 'dip-black', group: 'transition', name: 'Passar pelo preto', phrase: 'Escurece e volta', icon: 'transition', also: 'fade escuro', opens: { form: { op: 'finish-video', focus: 'transition', preset: 'dip-black' } } },
  { id: 'dip-white', group: 'transition', name: 'Passar pelo branco', phrase: 'Um clarão entre os dois', icon: 'transition', also: 'flash claro', opens: { form: { op: 'finish-video', focus: 'transition', preset: 'dip-white' } } },
  { id: 'image-fade', group: 'transition', name: 'Imagem entra e sai suave', phrase: 'Aparece no começo e some no fim', icon: 'soften', also: 'fade aparecer sumir', opens: { form: { op: 'fade', kind: 'video' } } },

  { id: 'zoom-in', group: 'zoom', name: 'Aproximar', phrase: 'Chega perto e fica', icon: 'zoom', also: 'zoom in perto', opens: { form: { op: 'zoom', preset: 'in' } } },
  { id: 'zoom-out', group: 'zoom', name: 'Afastar', phrase: 'Abre para mostrar mais', icon: 'zoomOut', also: 'zoom out longe', opens: { form: { op: 'zoom', preset: 'out' } } },
  { id: 'zoom-punch', group: 'zoom', name: 'Aproximar de uma vez', phrase: 'Pula para perto e volta, para dar ênfase', icon: 'zoom', also: 'punch-in corte ênfase', opens: { form: { op: 'zoom', preset: 'punch-in' } } },
  { id: 'zoom-slow', group: 'zoom', name: 'Aproximar devagar', phrase: 'Chega perto aos poucos, no tempo que você der', icon: 'zoom', also: 'progressivo lento', opens: { form: { op: 'zoom', preset: 'progressive' } } },
  { id: 'framing', group: 'zoom', name: 'Câmera que passeia', phrase: 'A janela anda pela gravação', icon: 'camera', also: 'enquadramento mover recorte pontos', opens: { form: { op: 'finish-video', focus: 'framing' } } },
  { id: 'reframing', group: 'zoom', name: 'Seguir a pessoa', phrase: 'Propõe um recorte que acompanha quem fala', icon: 'person', also: 'reenquadramento rosto automático', opens: { review: 'reframing' } },

  { id: 'blurred-fit', group: 'fit', name: 'Fundo desfocado', phrase: 'A imagem inteira aparece', icon: 'frame', also: 'encaixar borrado', opens: { form: { op: 'finish-video', focus: 'fit', preset: 'blurred-fit' } } },
  { id: 'full-screen', group: 'fit', name: 'Encher a tela', phrase: 'Ocupa tudo e corta a sobra', icon: 'frame', also: 'preencher cobrir', opens: { form: { op: 'finish-video', focus: 'fit', preset: 'full-screen' } } },
  { id: 'picture-in-picture', group: 'fit', name: 'Janela pequena', phrase: 'O trecho fica menor, num canto', icon: 'window', also: 'picture in picture sobreposta pip', opens: { form: { op: 'finish-video', focus: 'fit', preset: 'picture-in-picture' } } },
  { id: 'crop', group: 'fit', name: 'Cortar as bordas', phrase: 'Tira um pedaço dos lados, de cima ou de baixo', icon: 'crop', also: 'recorte recortar', opens: { form: { op: 'finish-video', focus: 'crop' } } },
  { id: 'motion', group: 'fit', name: 'Mover, girar e sumir', phrase: 'Muda lugar, tamanho e giro ao longo do tempo', icon: 'move2d', also: 'animação posição escala rotação opacidade movimento quadro-chave', opens: { form: { op: 'finish-video', focus: 'motion' } } },
  { id: 'blur', group: 'fit', name: 'Desfocar a imagem', phrase: 'Deixa o trecho borrado', icon: 'glass', also: 'borrar esconder', opens: { form: { op: 'finish-video', focus: 'blur' } } },

  { id: 'color-all', group: 'color', name: 'Cor do vídeo e dos trechos', phrase: 'Corrige, dá um estilo e compara', icon: 'color', also: 'correção estilo look luz contraste saturação', opens: { area: 'color' } },

  { id: 'graphics', group: 'graphics', name: 'Gráfico animado', phrase: 'Uma animação do ClipForge sobre o vídeo', icon: 'chart', also: 'animação motion sobreposição', opens: { shelf: 'graphics' } },

  { id: 'history', group: 'versions', name: 'Versões gravadas', phrase: 'Volte a qualquer uma', icon: 'history', also: 'histórico voltar restaurar anterior', opens: { shelf: 'history' } },
  { id: 'new-version', group: 'versions', name: 'Começar outra montagem', phrase: 'Do original inteiro ou dos cortes prontos', icon: 'layers', also: 'nova versão sequência fontes', opens: { shelf: 'new-version' } },

  { id: 'source', group: 'project', name: 'Espaço em disco', phrase: 'Guarda só os pedaços usados do original', icon: 'disk', also: 'original liberar apagar arquivo trechos', opens: { shelf: 'source' } },
  { id: 'activity', group: 'project', name: 'Tempo de edição', phrase: 'Quanto tempo você trabalhou aqui', icon: 'clock', also: 'atividade relatório', opens: { shelf: 'activity' } },

  { id: 'renders', name: 'Cortes prontos', phrase: 'Veja, edite e baixe cada corte', icon: 'cuts', also: 'vídeos curtos baixar mp4', opens: { cuts: 'renders' } },
  { id: 'candidates', name: 'Sugestões de cortes', phrase: 'Trechos escolhidos com ajuda da IA', icon: 'star', also: 'candidatos ideias pacote', opens: { cuts: 'candidates' } },
  { id: 'new-cut', name: 'Novo corte', phrase: 'Você diz o começo e o fim', icon: 'insert', also: 'criar vários lista', opens: { cuts: 'new-cut' } },
  { id: 'metrics', name: 'Resultados dos cortes', phrase: 'Números dos vídeos publicados', icon: 'chart', also: 'métricas automação aprovação', opens: { cuts: 'metrics' } },

  { id: 'segment', name: 'Assistir a um pedaço', phrase: 'Um vídeo rápido, já editado', icon: 'play', also: 'prévia ver trecho editado', opens: { review: 'segment' } },
  { id: 'frame', name: 'Ver um instante', phrase: 'Uma imagem parada do vídeo editado', icon: 'still', also: 'quadro foto prévia', opens: { review: 'frame' } },
  { id: 'board', name: 'Vários instantes', phrase: 'Uma folha com imagens do vídeo todo', icon: 'board', also: 'prancha quadros', opens: { review: 'board' } },
  { id: 'audio', name: 'Escutar o som', phrase: 'Só o áudio, já misturado', icon: 'listen', also: 'ouvir áudio mixagem', opens: { review: 'audio' } },
  { id: 'comparison', name: 'Comparar', phrase: 'Lado a lado com o original ou outra versão', icon: 'compare', also: 'antes depois', opens: { review: 'comparison' } },
  { id: 'text-legibility', name: 'Dá para ler?', phrase: 'Mede se a legenda cabe e fica tempo bastante', icon: 'caption', also: 'legibilidade legenda', opens: { review: 'text-legibility' } },
  { id: 'qc', name: 'Procurar defeitos', phrase: 'Tela preta, som estourado e falta de sincronia', icon: 'check', also: 'controle de qualidade erro', opens: { review: 'qc' } },
  { id: 'audio-level', name: 'Volume do vídeo pronto', phrase: 'Mede e acerta para as redes', icon: 'level', also: 'loudness lufs normalizar', opens: { review: 'audio-level' } },
  { id: 'export', name: 'Exportar', phrase: 'Gera o vídeo final para baixar', icon: 'export', also: 'mp4 baixar final render renderizar gerar', opens: { review: 'export' } },
  { id: 'accounts', name: 'Uma versão por conta', phrase: 'O mesmo vídeo, com pequenas diferenças', icon: 'accounts', also: 'variantes redes perfis', opens: { review: 'accounts' } },
  { id: 'context', name: 'Pacote para a IA', phrase: 'Um arquivo para pedir opinião sobre a edição', icon: 'package', also: 'contexto revisão gpt claude compacto', opens: { review: 'context' } },

  { id: 'undo', name: 'Desfazer', phrase: 'Volta a última mudança', icon: 'undo', also: 'voltar', shortcut: 'Ctrl Z', opens: { act: 'undo' } },
  { id: 'redo', name: 'Refazer', phrase: 'Traz de volta o que foi desfeito', icon: 'redo', also: 'repetir voltar', shortcut: 'Ctrl Shift Z', opens: { act: 'redo' } },
  { id: 'search', name: 'O que dá para fazer?', phrase: 'Mostra todas as ferramentas, com exemplo', icon: 'search', shortcut: 'Ctrl K', opens: { act: 'search' } },
] as const satisfies readonly Tool[]

/** What there is to do with a vertical ad. The ids are the words of the address (`?aba=`), which people already have in their links. */
export const adTools = [
  { id: 'escuta', name: 'Escuta', phrase: 'Ouça cada ponto e diga se a legenda confere', icon: 'listen', also: 'ouvir decidir conferir confere trocar corrigir legenda assistida revisar', opens: { ad: true } },
  { id: 'vozes', name: 'Vozes', phrase: 'Quem fala em cada momento da gravação', icon: 'speech', also: 'mapa fala apresentador ditado olhar volume transcrição', opens: { ad: true } },
  { id: 'trechos', name: 'Trechos', phrase: 'De que gravação saiu cada pedaço do anúncio', icon: 'clips', also: 'fontes gravações cortes enquadramento zoom arquivo', opens: { ad: true } },
  { id: 'trilha', name: 'Trilha', phrase: 'Escolha a música e gere outra versão com ela', icon: 'music', also: 'música som virada faixa licença versões', opens: { ad: true } },
  { id: 'previa', name: 'Quadros', phrase: 'Imagens do anúncio todo numa folha', icon: 'board', also: 'prévia prancha folha fotos conferir', opens: { ad: true } },
  { id: 'resumo', name: 'Resumo', phrase: 'A marca, as cores e o que já está pronto', icon: 'project', also: 'marca cores duração arquivo pasta detalhes', opens: { ad: true } },
] as const satisfies readonly Tool[]

export type AdToolId = (typeof adTools)[number]['id']
export type ToolId = (typeof tools)[number]['id'] | AdToolId
const byId = new Map<string, Tool>([...tools, ...adTools].map(tool => [tool.id, tool]))
export const toolOf = (id: string) => byId.get(id)
export const toolsOf = (group: ToolGroup): readonly Tool[] => (tools as readonly Tool[]).filter(tool => tool.group === group)
/** The checks of the review, in the order of the screen. The ones that have a place on the shelf are here too. */
export const reviewTools: readonly Tool[] = ['segment', 'export', 'frame', 'board', 'audio', 'comparison', 'pauses', 'reframing', 'text-legibility', 'qc',
  'audio-level', 'voice-comparison', 'audio-recovery', 'accounts', 'context'].map(id => byId.get(id)!)
export const cutsTools: readonly Tool[] = (tools as readonly Tool[]).filter(tool => 'cuts' in tool.opens)

const plain = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
/** The tools that have every word typed, the ones with it in the name first. `among`: the ones of what is open. */
export function findTools(typed: string, among: readonly Tool[] = tools): readonly Tool[] {
  const words = plain(typed).split(/\s+/).filter(Boolean)
  const groupName = (tool: Tool) => groups.find(group => group.id === tool.group)?.name ?? ''
  const found = among.filter(tool => {
    const text = plain([tool.name, tool.phrase, tool.also, groupName(tool)].join(' '))
    return words.every(word => text.includes(word))
  })
  const named = (tool: Tool) => Number(words.length > 0 && words.every(word => plain(tool.name).includes(word)))
  return found.sort((a, b) => named(b) - named(a))
}
