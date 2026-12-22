"""Base de referência da voz clonada: roteiro de gravação, preparo, medição e escolha às cegas.

Como funciona e o que mede: docs/index.html#animacao-voz; passos de operação:
skills/clipforge-narration-producer/references/voice-base.md. Uso: `python -m worker.narration.voicebase`.

Tudo aqui é local. A voz do usuário fica em voices/ (ignorada pelo Git): nenhum módulo do pacote envia
áudio ou texto para fora da máquina, apaga ou altera um original, ou grava uma aprovação.
"""
