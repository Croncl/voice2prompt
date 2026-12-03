"""Transcrição de fala com faster-whisper."""

import logging
import threading
import time
from dataclasses import dataclass, field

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


@dataclass
class Transcription:
    text: str
    language: str | None
    duration_s: float | None = None
    seconds: float | None = None  # tempo de processamento
    model: str = ""
    params: dict = field(default_factory=dict)


def transcribe_file(path: str) -> Transcription:
    """Transcreve. O idioma é o configurado ou, com SPEECH_LANGUAGE=auto, o detectado."""
    lang = None if config.LANGUAGE.lower() == "auto" else config.LANGUAGE
    terms = userconf.load_glossary()
    hints = ", ".join(terms) if terms else None
    params = {
        "language": lang,
        "vad_filter": True,
        "beam_size": 5,
        "initial_prompt": hints,
        "hotwords": hints,
    }
    t0 = time.perf_counter()
    segments, info = get_whisper().transcribe(path, **params)
    text = " ".join(s.text.strip() for s in segments).strip()  # o trabalho acontece aqui (gerador)
    return Transcription(
        text=text,
        language=lang or getattr(info, "language", None),
        duration_s=getattr(info, "duration", None),
        seconds=round(time.perf_counter() - t0, 3),
        model=config.WHISPER_MODEL,
        params={k: v for k, v in params.items() if k not in ("initial_prompt", "hotwords")}
        | {"glossary_terms": len(terms), "compute": config.WHISPER_COMPUTE},
    )
