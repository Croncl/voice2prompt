"""voice2prompt: fala -> transcrição (faster-whisper) -> organização (LLM via Ollama) -> TXT."""

import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
import llm
import notes
import stt
import userconf
from prompts import OrganizeRequest, build_user_message, system_prompt


@asynccontextmanager
async def lifespan(_app: FastAPI):
    userconf.ensure_defaults()
    if config.PRELOAD_WHISPER:
        stt.preload_in_background()
    yield


app = FastAPI(title="voice2prompt", lifespan=lifespan)


@app.post("/api/transcribe")
def transcribe(audio: Annotated[UploadFile, File()]):
    data = audio.file.read(config.MAX_AUDIO_BYTES + 1)
    if len(data) > config.MAX_AUDIO_BYTES:
        raise HTTPException(413, f"Áudio maior que {config.MAX_AUDIO_BYTES // (1024 * 1024)} MB.")
    suffix = Path(audio.filename or "rec.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        text, language = stt.transcribe_file(path)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Falha na transcrição: {exc}") from exc
    finally:
        os.unlink(path)
    return {"text": text, "language": language}


@app.post("/api/organize")
def organize(req: OrganizeRequest):
    if not any(n.strip() for n in req.notes) and not req.draft:
        raise HTTPException(400, "Nada para organizar.")
    auto = config.LANGUAGE.lower() == "auto"
    language = req.language if auto else config.LANGUAGE
    modes = {m["id"]: m["instruction"] for m in userconf.load_modes()}
    message = build_user_message(req, userconf.load_glossary(), modes)
    content = llm.call_ollama(
        [
            {"role": "system", "content": system_prompt(language)},
            {"role": "user", "content": message},
        ]
    )
    return llm.parse_llm_output(content)


@app.get("/api/modes")
def modes():
    return [{"id": m["id"], "label": m["label"]} for m in userconf.load_modes()]


class SaveRequest(BaseModel):
    text: str
    name: str | None = None
    format: notes.Format = "txt"


@app.post("/api/save")
def save(req: SaveRequest):
    if not req.text.strip():
        raise HTTPException(400, "Texto vazio.")
    path = notes.save_note(req.text, req.name, req.format)
    return {"file": path.name, "path": str(path)}


@app.get("/api/health")
def health():
    info = {
        "llm_model": config.LLM_MODEL,
        "whisper_model": config.WHISPER_MODEL,
        "ollama": False,
        "model_ready": False,
        "whisper_ready": stt.is_ready(),
        "whisper_error": stt.load_error,
    }
    try:
        r = httpx.get(f"{config.OLLAMA_URL}/api/tags", timeout=5)
        info["ollama"] = r.status_code == 200
        names = [m.get("name", "") for m in r.json().get("models", [])]
        wanted = config.LLM_MODEL if ":" in config.LLM_MODEL else f"{config.LLM_MODEL}:latest"
        info["model_ready"] = wanted in names or config.LLM_MODEL in names
    except Exception:  # noqa: BLE001
        pass
    return info


@app.get("/")
def index():
    return FileResponse(config.STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
