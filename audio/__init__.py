"""O som do ClipForge, todo por código. O que mora em cada pasta e quem pode usar o quê: docs/index.html#audio.

Quem é de fora usa só três portas: as funções daqui, `audio.oficina` (para escrever som) e os comandos, `python -m audio <comando>`.
Cada nome só abre o arquivo dele quando é pedido: ler o tempo de uma fala não carrega os motores de música."""
import importlib

_PORTA = {      # nome aqui -> pasta.arquivo, com «:nome de lá» quando o de lá não se explica sozinho do lado de fora
    "Erro": "base.erros",          # pedido recusado pela oficina e pelos comandos; as medidas levantam RuntimeError ou ValueError
    "SR": "base.sinal",            # amostras por segundo de todo som daqui
    "le_som": "base.ffmpeg",       # qualquer áudio, em amostras
    "util": "analisar.fala",       # onde a fala começa e acaba numa gravação
    "cortar": "editar.corte",      # um bloco de voz separado por fala

    # uma gravação, para medir a fala, e um arquivo de som que veio de fora, para tocar
    "SR_FALA": "base.gravacao", "wav_command": "base.gravacao", "extract_wav": "base.gravacao", "read_wav": "base.gravacao",
    "at_speech_rate": "base.gravacao", "wav_samples": "base.gravacao", "read_sound": "base.gravacao", "cut_sound": "base.gravacao",
    # o FFmpeg que morre junto com quem cancela
    "run_killable": "base.processo:run", "Cancelled": "base.processo", "install_signal_handlers": "base.processo", "probe_duration": "base.processo",
    # o nível e a fala
    "SILENT_PEAK_DB": "analisar.nivel", "peak_db": "analisar.nivel", "level_db": "analisar.nivel:db", "envelope": "analisar.nivel",
    "speech_edges": "analisar.fala", "speech_regions": "analisar.fala",
    "WINDOW_SECONDS": "analisar.janelas", "loudness_windows": "analisar.janelas", "speech_windows": "analisar.janelas",
    "BACKGROUND_MIN_WORDS": "analisar.voz_de_fundo", "word_levels": "analisar.voz_de_fundo",
    "background_flags": "analisar.voz_de_fundo",
    # o volume, e a música embaixo da voz
    "loudness_command": "analisar.volume", "loudness": "analisar.volume", "ebur128": "analisar.volume",
    "GAP_MIN": "analisar.folga", "momentary": "analisar.folga", "voice_music_gap": "analisar.folga", "render_buses": "analisar.folga",
    # em que ponto de uma gravação a outra entra
    "median_f0": "analisar.altura",
    "VOICE_HOP": "analisar.corte_na_fala:HOP", "voice_energy": "analisar.corte_na_fala:analyse", "voice_runs": "analisar.corte_na_fala:runs",
    "voice_run_at": "analisar.corte_na_fala", "cut_point": "analisar.corte_na_fala",
    "SYNC_STEP": "analisar.sincronia:STEP", "SYNC_MIN_CORR": "analisar.sincronia:MIN_CORR", "align_takes": "analisar.sincronia:align",
    # tratar a voz e misturar
    "voice_chain": "tratar.voz", "loudnorm": "tratar.voz",
    "bus_filter": "editar.mistura_ffmpeg", "fixed_length": "editar.mistura_ffmpeg", "measure_command": "editar.mistura_ffmpeg",
    "mix_command": "editar.mistura_ffmpeg", "mix_tracks": "editar.mistura_ffmpeg",
    # efeitos simples, pelo tipo escrito no anúncio
    "expand_effect": "compor.efeitos_simples:expand", "render_effects": "compor.efeitos_simples:render",
    # uma faixa de música: medir, a ficha, o catálogo da pasta, gerar por código e cortar com a virada no lugar
    "analyze_track": "analisar.batida:analyze", "medir": "analisar.batida", "abertura_fraca": "analisar.batida",
    "AUDIO_EXT": "acervo.catalogo", "CATALOG_NAME": "acervo.catalogo", "find_note": "acervo.catalogo", "parse_note": "acervo.catalogo",
    "load_catalog": "acervo.catalogo", "scan_tracks": "acervo.catalogo:scan",
    "generate_track": "comandos.climas:main", "trecho_com_virada": "editar.virada",
}
__all__ = list(_PORTA)


def __getattr__(nome):
    if nome not in _PORTA:
        raise AttributeError(f"audio não tem {nome!r}; a porta tem {', '.join(_PORTA)}")
    onde, _, la = _PORTA[nome].partition(":")
    return getattr(importlib.import_module(f"audio.{onde}"), la or nome)
