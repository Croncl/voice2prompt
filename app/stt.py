"""Transcrição de fala com faster-whisper."""

import logging
import threading

import config
import userconf

log = logging.getLogger("voice2prompt.stt")

_whisper = None
_whisper_lock = threading.Lock()
load_error: str | None = None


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


def is_ready() -> bool:
    return _whisper is not None


def preload_in_background() -> threading.Thread:
    """Carrega o modelo numa thread, para a primeira gravação não esperar o download."""

    def run():
        global load_error
        try:
            get_whisper()
            log.info("Whisper '%s' carregado.", config.WHISPER_MODEL)
        except Exception as exc:  # noqa: BLE001
            load_error = str(exc)
            log.exception("Falha ao carregar o Whisper")

    thread = threading.Thread(target=run, name="whisper-preload", daemon=True)
    thread.start()
    return thread


def transcribe_file(path: str) -> tuple[str, str | None]:
    """Devolve (texto, idioma). O idioma é o configurado ou, com SPEECH_LANGUAGE=auto, o detectado."""
    lang = None if config.LANGUAGE.lower() == "auto" else config.LANGUAGE
    terms = userconf.load_glossary()
    hints = ", ".join(terms) if terms else None
    segments, info = get_whisper().transcribe(
        path,
        language=lang,
        vad_filter=True,
        beam_size=5,
        initial_prompt=hints,
        hotwords=hints,
    )
    text = " ".join(s.text.strip() for s in segments).strip()
    return text, lang or getattr(info, "language", None)
