"""Arquivos editáveis pelo usuário em CONFIG_DIR (glossário e formatos)."""

import logging

import config

log = logging.getLogger("voice2prompt.userconf")

GLOSSARY_FILE = "glossario.txt"

GLOSSARY_TEMPLATE = """\
# Glossário do voice2prompt: um termo por linha (ou vários separados por vírgula).
# Nomes próprios, siglas e termos técnicos escritos do jeito certo.
# O Whisper usa esta lista como dica e o LLM corrige a grafia com ela.
# Linhas que começam com # são ignoradas. Não precisa reiniciar o app.
#
# Exemplos:
# Kubernetes, FastAPI, Ollama
# Maria Eduarda
"""


def _split_terms(text: str) -> list[str]:
    terms = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        terms.extend(t.strip() for t in line.split(","))
    return [t for t in terms if t]


def load_glossary() -> list[str]:
    """Termos do .env (GLOSSARY) + do arquivo glossario.txt, sem repetição, na ordem."""
    terms = _split_terms(config.GLOSSARY)
    path = config.CONFIG_DIR / GLOSSARY_FILE
    try:
        terms += _split_terms(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        pass
    except OSError as exc:
        log.warning("Não consegui ler %s: %s", path, exc)
    return list(dict.fromkeys(terms))


def ensure_defaults() -> None:
    """Cria os arquivos de exemplo em CONFIG_DIR se ainda não existirem."""
    try:
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        path = config.CONFIG_DIR / GLOSSARY_FILE
        if not path.exists():
            path.write_text(GLOSSARY_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        log.warning("Não consegui criar os arquivos em %s: %s", config.CONFIG_DIR, exc)
