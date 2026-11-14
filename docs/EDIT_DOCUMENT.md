# Documento de edição — P4

`clipforge.edit-document` schema 1 é persistido em `EditRevision` imutável. Um
`Clip` aponta para a revisão atual; salvar cria um novo nó com
`ParentRevisionId`, e undo/redo apenas move o ponteiro entre revisões existentes.
O corte legado e a transcrição Whisper não são sobrescritos.

O documento contém:

- início e fim absolutos no vídeo original;
- crop normalizado, escala e posição no canvas 1080×1920;
- volume de 0 a 2 e fades simples;
- habilitação e cues de legenda com tempos relativos ao corte.

O editor visual e o FFmpeg leem o mesmo documento. O preview aplica corte,
enquadramento, volume, fades e cues no navegador; a renderização materializa o
documento com filtros FFmpeg e SRT derivado dos cues, não da transcrição após a
edição.

Cada `Job` de render fixa `EditRevisionId`. Se a edição mudar durante a
renderização, o arquivo histórico não substitui a saída da revisão atual. Uma
nova edição invalida apenas o ponteiro para o render anterior; arquivos de
revisões passadas permanecem em diretórios próprios.

A timeline possui playhead, waveform local gerada por FFmpeg, zoom e região de
corte ajustável. Cues podem ser corrigidos, adicionados ou removidos sem alterar
o JSON/SRT original do Whisper.
