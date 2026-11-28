"""Transcrição de fala com faster-whisper."""

import threading

import config

_whisper = None
_whisper_lock = threading.Lock()


def get_whisper():
    """Carrega o modelo na primeira chamada (o download só acontece uma vez)."""
    global _whisper
    with _whisper_lock:
        if _whisper is None:
            from faster_whisper import WhisperModel

            _whisper = WhisperModel(
                config.WHISPER_MODEL,
                device=config.WHISPER_DEVICE,
                compute_type=config.WHISPER_COMPUTE,
                download_root=config.MODELS_DIR,
            )
        return _whisper


def transcribe_file(path: str) -> str:
    lang = None if config.LANGUAGE.lower() == "auto" else config.LANGUAGE
    segments, _info = get_whisper().transcribe(path, language=lang, vad_filter=True, beam_size=5)
    return " ".join(s.text.strip() for s in segments).strip()
