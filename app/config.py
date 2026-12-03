"""Configuração lida das variáveis de ambiente."""

import os
import re
from pathlib import Path

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
LLM_CTX = int(os.getenv("LLM_CTX", "8192"))
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")


def _language(value: str) -> str:
    """'pt_BR', 'pt-BR' ou 'PT' viram 'pt' (o Whisper só aceita o código curto); 'auto' fica."""
    value = value.strip().lower() or "pt"
    return value if value == "auto" else re.split(r"[_\-.:]", value)[0]


# Não é LANGUAGE: essa é uma variável de locale do sistema (ex.: LANGUAGE=pt_BR no terminal)
# e o docker compose daria prioridade a ela sobre o .env.
LANGUAGE = _language(os.getenv("SPEECH_LANGUAGE", "pt"))
MODELS_DIR = os.getenv("HF_HOME", "/models")
NOTES_DIR = Path(os.getenv("NOTES_DIR", "/data/notes"))
CONFIG_DIR = Path(os.getenv("CONFIG_DIR", "/data/config"))
# Base de conhecimento: knowledge.db e audio/ (docs/ARQUITETURA.md)
DATA_DIR = Path(os.getenv("DATA_DIR", "/data/kb"))
# Guardar o áudio de cada gravação (para testar e treinar o reconhecedor; ADR 0002)
KEEP_AUDIO = os.getenv("KEEP_AUDIO", "1").lower() not in ("0", "false", "no")
GLOSSARY = os.getenv("GLOSSARY", "")
PRELOAD_WHISPER = os.getenv("PRELOAD_WHISPER", "1").lower() not in ("0", "false", "no")
MAX_AUDIO_BYTES = int(float(os.getenv("MAX_AUDIO_MB", "50")) * 1024 * 1024)
STATIC_DIR = Path(__file__).parent / "static"
