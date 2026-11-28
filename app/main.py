"""voice2prompt: fala -> transcrição (faster-whisper) -> organização (LLM via Ollama) -> TXT."""
import json
import os
import re
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen3:8b")
LLM_CTX = int(os.getenv("LLM_CTX", "8192"))
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "auto")
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")
LANGUAGE = os.getenv("LANGUAGE", "pt")
NOTES_DIR = Path(os.getenv("NOTES_DIR", "/data/notes"))
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="voice2prompt")

# ---------------------------------------------------------------- Whisper

_whisper = None
_whisper_lock = threading.Lock()


def get_whisper():
    """Carrega o modelo na primeira chamada (o download só acontece uma vez)."""
    global _whisper
    with _whisper_lock:
        if _whisper is None:
            from faster_whisper import WhisperModel

            _whisper = WhisperModel(
                WHISPER_MODEL,
                device=WHISPER_DEVICE,
                compute_type=WHISPER_COMPUTE,
                download_root=os.getenv("HF_HOME", "/models"),
            )
        return _whisper


@app.post("/api/transcribe")
def transcribe(audio: UploadFile = File(...)):
    suffix = Path(audio.filename or "rec.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio.file.read())
        path = tmp.name
    try:
        lang = None if LANGUAGE.lower() == "auto" else LANGUAGE
        segments, _info = get_whisper().transcribe(
            path, language=lang, vad_filter=True, beam_size=5
        )
        text = " ".join(s.text.strip() for s in segments).strip()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Falha na transcrição: {exc}") from exc
    finally:
        os.unlink(path)
    return {"text": text}


# ---------------------------------------------------------------- LLM

MODES = {
    "prompt": (
        "Transforme o conteúdo em um prompt claro e bem estruturado para enviar a uma IA, "
        "com objetivo, contexto, requisitos, restrições e formato de saída esperado. "
        "Inclua apenas o que foi dito."
    ),
    "topicos": (
        "Organize o conteúdo em uma estrutura hierárquica de tópicos e subtópicos, "
        "em markdown com '-' e indentação."
    ),
    "resumido": (
        "Escreva uma versão resumida e organizada: curta, mas com todas as informações principais."
    ),
    "completo": (
        "Escreva uma versão completa e bem organizada, em seções com títulos, "
        "preservando todos os detalhes ditos."
    ),
    "sugestoes": (
        "Escreva uma versão organizada do que foi dito e, depois, acrescente uma seção "
        "separada '## Sugestões' com ideias e melhorias suas. As sugestões devem ficar "
        "claramente separadas do que o usuário disse."
    ),
}

SYSTEM = """Você organiza ideias faladas por um usuário (transcritas por reconhecimento de voz).
Regras:
- Responda em português do Brasil, a menos que o usuário fale em outro idioma.
- NÃO invente fatos, requisitos ou detalhes que o usuário não disse (exceto na seção de sugestões, quando pedida).
- Corrija erros óbvios de transcrição e remova hesitações ("é...", "tipo", repetições).
- Preserve nomes, números, termos técnicos e a intenção original.
- Em "draft" coloque SOMENTE o texto organizado, sem comentários seus sobre a tarefa.
- Em "questions" liste de 0 a 5 perguntas curtas sobre informações importantes que estão ausentes ou ambíguas. Se estiver tudo claro, retorne lista vazia.
Formato de saída: JSON com as chaves "draft" (string) e "questions" (lista de strings)."""

SCHEMA = {
    "type": "object",
    "properties": {
        "draft": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["draft", "questions"],
}


class OrganizeRequest(BaseModel):
    mode: str = "topicos"
    notes: list[str] = []
    draft: str | None = None
    addition: str | None = None


def build_user_message(req: OrganizeRequest) -> str:
    instruction = MODES.get(req.mode, MODES["topicos"])
    notes = "\n".join(f"{i}. {n}" for i, n in enumerate(req.notes, 1) if n.strip())
    if not req.draft:
        return f"Modo: {instruction}\n\nFalas do usuário, em ordem:\n{notes}"
    addition = (req.addition or "").strip() or (
        "Reescreva o texto atual no formato do modo selecionado, sem perder informações."
    )
    return (
        f"Modo: {instruction}\n\n"
        f"Texto atual:\n{req.draft}\n\n"
        f"Novo ajuste do usuário (incorpore ao texto, mantendo o que não foi contestado):\n{addition}\n\n"
        f"Histórico das falas, para contexto:\n{notes}"
    )


def call_ollama(messages: list[dict]) -> str:
    payload = {
        "model": LLM_MODEL,
        "messages": messages,
        "stream": False,
        "format": SCHEMA,
        "think": False,  # sem "pensamento": só organizar, e mais rápido
        "options": {"temperature": 0.2, "num_ctx": LLM_CTX},
    }
    with httpx.Client(timeout=httpx.Timeout(600.0, connect=10.0)) as client:
        try:
            resp = client.post(f"{OLLAMA_URL}/api/chat", json=payload)
            if resp.status_code == 400 and "think" in resp.text.lower():
                payload.pop("think")
                resp = client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"Não consegui falar com o Ollama: {exc}") from exc
    if resp.status_code != 200:
        raise HTTPException(502, f"Ollama retornou {resp.status_code}: {resp.text[:300]}")
    return resp.json().get("message", {}).get("content", "")


@app.post("/api/organize")
def organize(req: OrganizeRequest):
    if not any(n.strip() for n in req.notes) and not req.draft:
        raise HTTPException(400, "Nada para organizar.")
    content = call_ollama(
        [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": build_user_message(req)},
        ]
    )
    try:
        data = json.loads(content)
        draft = str(data.get("draft", "")).strip()
        questions = [str(q).strip() for q in data.get("questions", []) if str(q).strip()]
    except (json.JSONDecodeError, AttributeError):
        draft, questions = content.strip(), []
    return {"draft": draft, "questions": questions}


# ---------------------------------------------------------------- Salvar

class SaveRequest(BaseModel):
    text: str
    name: str | None = None


@app.post("/api/save")
def save(req: SaveRequest):
    if not req.text.strip():
        raise HTTPException(400, "Texto vazio.")
    stem = re.sub(r"[^\w\-]+", "_", (req.name or "").strip())[:60].strip("_")
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    filename = f"{stamp}_{stem}.txt" if stem else f"{stamp}.txt"
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    (NOTES_DIR / filename).write_text(req.text.strip() + "\n", encoding="utf-8")
    return {"file": filename, "path": str(NOTES_DIR / filename)}


# ---------------------------------------------------------------- Status / UI

@app.get("/api/health")
def health():
    info = {"llm_model": LLM_MODEL, "whisper_model": WHISPER_MODEL, "ollama": False, "model_ready": False}
    try:
        r = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        info["ollama"] = r.status_code == 200
        names = [m.get("name", "") for m in r.json().get("models", [])]
        wanted = LLM_MODEL if ":" in LLM_MODEL else f"{LLM_MODEL}:latest"
        info["model_ready"] = wanted in names or LLM_MODEL in names
    except Exception:  # noqa: BLE001
        pass
    return info


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
