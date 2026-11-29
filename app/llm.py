"""Chamada ao Ollama e leitura da resposta."""

import json

import httpx
from fastapi import HTTPException

import config
from prompts import SCHEMA


async def call_ollama(messages: list[dict]) -> str:
    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "stream": False,
        "format": SCHEMA,
        "think": False,  # sem "pensamento": só organizar, e mais rápido
        "options": {"temperature": 0.2, "num_ctx": config.LLM_CTX},
    }
    async with httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=10.0)) as client:
        try:
            resp = await client.post(f"{config.OLLAMA_URL}/api/chat", json=payload)
            if resp.status_code == 400 and "think" in resp.text.lower():
                payload.pop("think")
                resp = await client.post(f"{config.OLLAMA_URL}/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"Não consegui falar com o Ollama: {exc}") from exc
    if resp.status_code != 200:
        raise HTTPException(502, f"Ollama retornou {resp.status_code}: {resp.text[:300]}")
    return resp.json().get("message", {}).get("content", "")


def parse_llm_output(content: str) -> dict:
    """Extrai title, draft e questions do JSON do LLM; se não for JSON, usa o texto bruto."""
    try:
        data = json.loads(content)
        draft = str(data.get("draft", "")).strip()
        questions = [str(q).strip() for q in data.get("questions", []) if str(q).strip()]
        title = " ".join(str(data.get("title", "")).split()).strip(" .\"'")[:80]
    except (json.JSONDecodeError, AttributeError, TypeError):
        return {"title": "", "draft": content.strip(), "questions": []}
    return {"title": title, "draft": draft, "questions": questions}
