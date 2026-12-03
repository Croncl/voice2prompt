import httpx
import pytest
from fastapi.testclient import TestClient

import config
import llm
import main
import stt


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "NOTES_DIR", tmp_path / "notes")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "config")
    monkeypatch.setattr(config, "GLOSSARY", "")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "kb")
    return TestClient(main.app)


def test_organize_vazio_retorna_400(client):
    r = client.post("/api/organize", json={"notes": ["  "]})
    assert r.status_code == 400


def test_organize(client, monkeypatch):
    sent = {}

    async def fake(messages):
        sent["messages"] = messages
        return '{"title": "Prazo", "draft": "organizado", "questions": ["Qual prazo?"]}'

    monkeypatch.setattr(llm, "call_ollama", fake)
    r = client.post("/api/organize", json={"mode": "topicos", "notes": ["fala"]})
    assert r.status_code == 200
    assert r.json() == {"title": "Prazo", "draft": "organizado", "questions": ["Qual prazo?"]}
    assert sent["messages"][0]["role"] == "system"
    assert "fala" in sent["messages"][1]["content"]


def test_save(client):
    r = client.post("/api/save", json={"text": " conteúdo \n", "name": "teste"})
    assert r.status_code == 200
    path = config.NOTES_DIR / r.json()["file"]
    assert r.json()["file"].endswith("_teste.txt")
    assert path.read_text(encoding="utf-8") == "conteúdo\n"


def test_save_vazio(client):
    assert client.post("/api/save", json={"text": "  "}).status_code == 400


def test_transcribe_acima_do_limite(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_AUDIO_BYTES", 10)
    r = client.post("/api/transcribe", files={"audio": ("rec.webm", b"x" * 11, "audio/webm")})
    assert r.status_code == 413


def test_transcribe(client, monkeypatch):
    monkeypatch.setattr(stt, "transcribe_file", lambda path: stt.Transcription("olá", "pt"))
    r = client.post("/api/transcribe", files={"audio": ("rec.webm", b"x" * 100, "audio/webm")})
    assert r.status_code == 200
    body = r.json()
    assert (body["text"], body["language"]) == ("olá", "pt")
    assert len(body["utterance_id"]) == 26


def test_health_sem_ollama(client, monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("fora do ar")

    monkeypatch.setattr(httpx, "get", boom)
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ollama"] is False
    assert r.json()["model_ready"] is False


def test_health_informa_whisper(client, monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("x")))
    monkeypatch.setattr(stt, "_whisper", None)
    assert client.get("/api/health").json()["whisper_ready"] is False
    monkeypatch.setattr(stt, "_whisper", object())
    assert client.get("/api/health").json()["whisper_ready"] is True


def test_preload_registra_erro(monkeypatch):
    def falha():
        raise RuntimeError("sem rede")

    monkeypatch.setattr(stt, "get_whisper", falha)
    monkeypatch.setattr(stt, "load_error", None)
    stt.preload_in_background().join(timeout=5)
    assert stt.load_error == "sem rede"


def test_organize_envia_glossario(client, monkeypatch):
    monkeypatch.setattr(config, "GLOSSARY", "Kubernetes")
    sent = {}

    async def fake(messages):
        sent["user"] = messages[1]["content"]
        return '{"draft": "ok", "questions": []}'

    monkeypatch.setattr(llm, "call_ollama", fake)
    client.post("/api/organize", json={"notes": ["cubernetes"]})
    assert "Termos corretos" in sent["user"]
    assert "Kubernetes" in sent["user"]


def test_modes_lista_id_e_rotulo(client):
    r = client.get("/api/modes")
    assert r.status_code == 200
    assert r.json()[0] == {"id": "topicos", "label": "Tópicos"}


def test_organize_usa_modes_json(client, monkeypatch):
    config.CONFIG_DIR.mkdir(parents=True)
    (config.CONFIG_DIR / "modes.json").write_text(
        '[{"id": "ata", "label": "Ata", "instruction": "Escreva uma ata formal."}]', encoding="utf-8"
    )
    sent = {}

    async def fake(messages):
        sent["user"] = messages[1]["content"]
        return '{"draft": "ok", "questions": []}'

    monkeypatch.setattr(llm, "call_ollama", fake)
    client.post("/api/organize", json={"mode": "ata", "notes": ["x"]})
    assert "Escreva uma ata formal." in sent["user"]


def test_save_md(client):
    r = client.post("/api/save", json={"text": "# t", "name": "Minha ideia", "format": "md"})
    assert r.status_code == 200
    assert r.json()["file"].endswith("_Minha_ideia.md")


def test_save_formato_invalido(client):
    assert client.post("/api/save", json={"text": "t", "format": "exe"}).status_code == 422


def _capture_system(monkeypatch):
    sent = {}

    async def fake(messages):
        sent["system"] = messages[0]["content"]
        return '{"title": "", "draft": "ok", "questions": []}'

    monkeypatch.setattr(llm, "call_ollama", fake)
    return sent


def test_idioma_fixo_ignora_o_detectado(client, monkeypatch):
    monkeypatch.setattr(config, "LANGUAGE", "pt")
    sent = _capture_system(monkeypatch)
    client.post("/api/organize", json={"notes": ["x"], "language": "en"})
    assert "português do Brasil" in sent["system"]


def test_idioma_auto_usa_o_detectado(client, monkeypatch):
    monkeypatch.setattr(config, "LANGUAGE", "auto")
    sent = _capture_system(monkeypatch)
    client.post("/api/organize", json={"notes": ["x"], "language": "en"})
    assert "Responda em inglês" in sent["system"]
    client.post("/api/organize", json={"notes": ["x"]})
    assert "mesmo idioma em que o usuário falou" in sent["system"]


def test_notas_listar_ler_apagar(client):
    nome = client.post("/api/save", json={"text": "# oi", "name": "nota", "format": "md"}).json()["file"]
    lista = client.get("/api/notes").json()
    assert [n["file"] for n in lista] == [nome]
    assert client.get(f"/api/notes/{nome}").json()["text"] == "# oi\n"
    assert client.delete(f"/api/notes/{nome}").status_code == 200
    assert client.get("/api/notes").json() == []
    assert client.get(f"/api/notes/{nome}").status_code == 404


def test_notas_sem_pasta(client):
    assert client.get("/api/notes").json() == []


@pytest.mark.parametrize("nome", ["..%2Fsegredo.txt", "x.py", ".env", "a%20b.txt"])
def test_notas_nome_invalido(client, nome):
    (config.NOTES_DIR).mkdir(parents=True, exist_ok=True)
    assert client.get(f"/api/notes/{nome}").status_code == 404
    assert client.delete(f"/api/notes/{nome}").status_code == 404
