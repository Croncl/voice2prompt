"""Arquivos editáveis pelo usuário em CONFIG_DIR: glossario.txt e modes.json."""

import json
import logging

import config
from prompts import DEFAULT_MODES

log = logging.getLogger("voice2prompt.userconf")

GLOSSARY_FILE = "glossario.txt"
MODES_FILE = "modes.json"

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


def _valid_modes(data) -> list[dict]:
    if not isinstance(data, list):
        raise ValueError("o arquivo deve ser uma lista de formatos")
    modes, seen = [], set()
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("cada formato deve ser um objeto")
        mode_id = str(item.get("id", "")).strip()
        instruction = str(item.get("instruction", "")).strip()
        if not mode_id or not instruction:
            raise ValueError("cada formato precisa de 'id' e 'instruction'")
        if mode_id in seen:
            continue
        seen.add(mode_id)
        modes.append({"id": mode_id, "label": str(item.get("label") or mode_id), "instruction": instruction})
    if not modes:
        raise ValueError("nenhum formato definido")
    return modes


def load_modes() -> list[dict]:
    """Formatos de config/modes.json; se faltar ou estiver inválido, os padrões."""
    path = config.CONFIG_DIR / MODES_FILE
    try:
        return _valid_modes(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:  # JSONDecodeError é ValueError
        log.warning("Ignorando %s (%s); usando os formatos padrão.", path, exc)
    return [dict(m) for m in DEFAULT_MODES]


def ensure_defaults() -> None:
    """Cria os arquivos de exemplo em CONFIG_DIR se ainda não existirem."""
    try:
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        path = config.CONFIG_DIR / GLOSSARY_FILE
        if not path.exists():
            path.write_text(GLOSSARY_TEMPLATE, encoding="utf-8")
        path = config.CONFIG_DIR / MODES_FILE
        if not path.exists():
            text = json.dumps(DEFAULT_MODES, ensure_ascii=False, indent=2)
            path.write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        log.warning("Não consegui criar os arquivos em %s: %s", config.CONFIG_DIR, exc)
