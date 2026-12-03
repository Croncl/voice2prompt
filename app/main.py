"""voice2prompt: fala -> transcrição (faster-whisper) -> organização (LLM via Ollama) -> TXT."""

import asyncio
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
import kb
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
def transcribe(
    audio: Annotated[UploadFile, File()],
    source: Annotated[Literal["app", "desktop"], Form()] = "app",
):
    data = audio.file.read(config.MAX_AUDIO_BYTES + 1)
    if len(data) > config.MAX_AUDIO_BYTES:
        raise HTTPException(413, f"Áudio maior que {config.MAX_AUDIO_BYTES // (1024 * 1024)} MB.")
    suffix = Path(audio.filename or "rec.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        tr = stt.transcribe_file(path)
        # Grava a fala (e move o áudio para a base, se KEEP_AUDIO). Falas vazias não interessam.
        utterance_id = kb.record_utterance(path, suffix, tr, source) if tr.text else None
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Falha na transcrição: {exc}") from exc
    finally:
        if os.path.exists(path):
            os.unlink(path)
    return {"text": tr.text, "language": tr.language, "utterance_id": utterance_id}


AUDIO_TYPES = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".mp4": "audio/mp4",
    ".m4a": "audio/mp4",
}


@app.get("/api/utterances")
def list_utterances():
    return kb.list_utterances()


@app.get("/api/utterances/{utterance_id}/audio")
def utterance_audio(utterance_id: str):
    path = kb.audio_file(utterance_id)
    if path is None:
        raise HTTPException(404, "Áudio não encontrado.")
    return FileResponse(path, media_type=AUDIO_TYPES.get(path.suffix.lower(), "application/octet-stream"))


class UtterancePatch(BaseModel):
    reviewed_text: str | None = None
    keep_for_training: bool | None = None


@app.patch("/api/utterances/{utterance_id}")
def patch_utterance(utterance_id: str, req: UtterancePatch):
    ok = True
    if req.reviewed_text is not None:
        ok = kb.set_reviewed(utterance_id, req.reviewed_text) and ok
    if req.keep_for_training is not None:
        ok = kb.set_keep(utterance_id, req.keep_for_training) and ok
    if not ok:
        raise HTTPException(404, "Fala não encontrada.")
    return {"id": utterance_id}


@app.delete("/api/utterances/{utterance_id}")
def delete_utterance(utterance_id: str):
    if not kb.delete_utterance(utterance_id):
        raise HTTPException(404, "Fala não encontrada.")
    return {"deleted": utterance_id}


async def _cancel_on_disconnect(request: Request, coro):
    """Roda `coro`, mas cancela se o navegador desistir (botão Cancelar).

    Cancelar a tarefa fecha a conexão com o Ollama, que então para de gerar e libera a CPU.
    """
    task = asyncio.ensure_future(coro)
    while True:
        done, _ = await asyncio.wait({task}, timeout=0.5)
        if done:
            return task.result()
        if await request.is_disconnected():
            task.cancel()
            raise HTTPException(499, "Cancelado.")


@app.post("/api/organize")
async def organize(req: OrganizeRequest, request: Request):
    if not any(n.strip() for n in req.notes) and not req.draft:
        raise HTTPException(400, "Nada para organizar.")
    auto = config.LANGUAGE.lower() == "auto"
    language = req.language if auto else config.LANGUAGE
    modes = {m["id"]: m["instruction"] for m in userconf.load_modes()}
    message = build_user_message(req, userconf.load_glossary(), modes)
    content = await _cancel_on_disconnect(
        request,
        llm.call_ollama(
            [
                {"role": "system", "content": system_prompt(language)},
                {"role": "user", "content": message},
            ]
        ),
    )
    return llm.parse_llm_output(content)


@app.get("/api/modes")
def modes():
    return [{"id": m["id"], "label": m["label"]} for m in userconf.load_modes()]


class SaveRequest(BaseModel):
    text: str
    name: str | None = None
    format: notes.Format = "txt"
    # contexto da sessão, para a base de conhecimento (opcionais)
    mode: str | None = None
    inputs: list[str] = []
    utterance_ids: list[str] = []
    # nota já salva nesta sessão: atualiza esse arquivo em vez de criar outro
    replace: str | None = None


@app.post("/api/save")
def save(req: SaveRequest):
    if not req.text.strip():
        raise HTTPException(400, "Texto vazio.")
    path, updated = notes.save_note(req.text, req.name, req.format, replace=req.replace)
    record_id = kb.save_record(
        replace=req.replace if updated else None,
        final_text=req.text.strip(),
        note_file=path.name,
        title=req.name,
        mode=req.mode,
        inputs=req.inputs,
        utterance_ids=req.utterance_ids,
    )
    return {"file": path.name, "path": str(path), "record_id": record_id, "updated": updated}


@app.get("/api/notes")
def list_notes():
    return notes.list_notes()


@app.get("/api/notes/{name}")
def get_note(name: str):
    text = notes.read_note(name)
    if text is None:
        raise HTTPException(404, "Nota não encontrada.")
    return {"file": name, "text": text}


@app.delete("/api/notes/{name}")
def delete_note(name: str):
    if not notes.delete_note(name):
        raise HTTPException(404, "Nota não encontrada.")
    return {"deleted": name}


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
