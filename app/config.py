"""Configuração lida das variáveis de ambiente."""

import os
from pathlib import Path

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
LLM_CTX = int(os.getenv("LLM_CTX", "8192"))
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")
LANGUAGE = os.getenv("LANGUAGE", "pt")
MODELS_DIR = os.getenv("HF_HOME", "/models")
NOTES_DIR = Path(os.getenv("NOTES_DIR", "/data/notes"))
CONFIG_DIR = Path(os.getenv("CONFIG_DIR", "/data/config"))
GLOSSARY = os.getenv("GLOSSARY", "")
PRELOAD_WHISPER = os.getenv("PRELOAD_WHISPER", "1").lower() not in ("0", "false", "no")
MAX_AUDIO_BYTES = int(float(os.getenv("MAX_AUDIO_MB", "50")) * 1024 * 1024)
STATIC_DIR = Path(__file__).parent / "static"
