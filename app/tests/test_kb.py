"""Base de conhecimento na Captura (F0): falas, áudio, notas, fila e exportação."""

import csv
import json
import sqlite3
import time
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

import config
import main
import stt
from knowledge import capture, jobs
from knowledge.db import connect, migrate, new_id
from knowledge.export import export
from knowledge.schema import MIGRATIONS


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "NOTES_DIR", tmp_path / "notes")
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "config")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "kb")
    monkeypatch.setattr(config, "GLOSSARY", "")
    monkeypatch.setattr(config, "KEEP_AUDIO", True)
    tr = stt.Transcription(
        "olá mundo", "pt", duration_s=1.5, seconds=0.3, model="small", params={"beam_size": 5}
    )
    monkeypatch.setattr(stt, "transcribe_file", lambda path: tr)
    return TestClient(main.app)


def db(tmp_path) -> sqlite3.Connection:
    return connect(tmp_path / "kb" / "knowledge.db")


def gravar(client, nome="rec.webm", dados=b"x" * 100):
    r = client.post("/api/transcribe", files={"audio": (nome, dados, "audio/webm")})
    assert r.status_code == 200
    return r.json()["utterance_id"]


def test_ids_unicos_e_ordenados_no_tempo():
    ids = [new_id() for _ in range(50)]
    assert len(set(ids)) == 50 and all(len(i) == 26 for i in ids)
    time.sleep(0.002)  # dentro do mesmo milissegundo a ordem não é garantida
    assert new_id() > max(ids)


def test_migracao_idempotente(tmp_path):
    conn = connect(tmp_path / "k.db")
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
    migrate(conn)  # de novo: não faz nada
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)


def test_transcrever_guarda_fala_e_audio(client, tmp_path):
    uid = gravar(client, dados=b"audio-bytes" * 20)
    row = capture.get_utterance(db(tmp_path), uid)
    assert row["raw_text"] == "olá mundo"
    assert row["stt_model"] == "small" and row["stt_seconds"] == 0.3 and row["duration_s"] == 1.5
    assert json.loads(row["stt_params"]) == {"beam_size": 5}
    audio = tmp_path / "kb" / row["audio_path"]
    assert audio.read_bytes() == b"audio-bytes" * 20
    assert audio.suffix == ".webm"


def test_sem_keep_audio_guarda_so_o_texto(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "KEEP_AUDIO", False)
    uid = gravar(client)
    assert capture.get_utterance(db(tmp_path), uid)["audio_path"] is None
    assert not (tmp_path / "kb" / "audio").exists()


def test_extensao_estranha_vira_webm(client, tmp_path):
    uid = gravar(client, nome="x.ph%p")
    assert capture.get_utterance(db(tmp_path), uid)["audio_path"].endswith(".webm")


def test_fala_vazia_nao_e_guardada(client, tmp_path, monkeypatch):
    monkeypatch.setattr(stt, "transcribe_file", lambda path: stt.Transcription("", "pt"))
    r = client.post("/api/transcribe", files={"audio": ("rec.webm", b"x" * 100, "audio/webm")})
    assert r.json()["utterance_id"] is None


def test_base_quebrada_nao_impede_a_captura(client, tmp_path, monkeypatch):
    (tmp_path / "kb").mkdir()
    (tmp_path / "kb" / "knowledge.db").write_bytes(b"isto nao e um sqlite" * 100)
    r = client.post("/api/transcribe", files={"audio": ("rec.webm", b"x" * 100, "audio/webm")})
    assert r.status_code == 200 and r.json()["text"] == "olá mundo" and r.json()["utterance_id"] is None
    assert not list((tmp_path / "kb").glob("audio/**/*.webm"))  # sem registro, sem áudio órfão
    r = client.post("/api/save", json={"text": "nota", "name": "t"})
    assert r.status_code == 200 and r.json()["record_id"] is None
    assert (tmp_path / "notes" / r.json()["file"]).is_file()


def test_revisao_e_marca_de_treino(client, tmp_path):
    uid = gravar(client)
    assert client.patch(f"/api/utterances/{uid}", json={"reviewed_text": "Olá, mundo!"}).status_code == 200
    assert client.patch(f"/api/utterances/{uid}", json={"keep_for_training": False}).status_code == 200
    row = capture.get_utterance(db(tmp_path), uid)
    assert row["reviewed_text"] == "Olá, mundo!" and row["keep_for_training"] == 0
    assert client.patch("/api/utterances/nao-existe", json={"reviewed_text": "x"}).status_code == 404


def test_salvar_liga_falas_e_enfileira(client, tmp_path):
    u1, u2 = gravar(client), gravar(client)
    r = client.post(
        "/api/save",
        json={
            "text": "Nota final",
            "name": "Ideia",
            "mode": "topicos",
            "inputs": ["olá mundo"],
            "utterance_ids": [u1, u2],
        },
    )
    rid = r.json()["record_id"]
    conn = db(tmp_path)
    rec = conn.execute("SELECT * FROM records WHERE id = ?", (rid,)).fetchone()
    assert rec["final_text"] == "Nota final" and rec["note_file"] == r.json()["file"]
    assert json.loads(rec["inputs"]) == ["olá mundo"]
    assert {capture.get_utterance(conn, u)["record_id"] for u in (u1, u2)} == {rid}
    (job,) = jobs.pending(conn, "process_record")
    assert json.loads(job["payload"]) == {"record_id": rid}


def test_apagar_fala_remove_audio(client, tmp_path):
    uid = gravar(client)
    audio = tmp_path / "kb" / capture.get_utterance(db(tmp_path), uid)["audio_path"]
    assert client.delete(f"/api/utterances/{uid}").status_code == 200
    assert not audio.exists() and capture.get_utterance(db(tmp_path), uid) is None
    assert client.delete(f"/api/utterances/{uid}").status_code == 404


def _wav(path, seconds=0.5, sr=48000):
    t = np.arange(int(seconds * sr)) / sr
    pcm = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def test_exportacao(tmp_path):
    data = tmp_path / "kb"
    conn = connect(data / "knowledge.db")
    _wav(data / "audio" / "a.wav")
    _wav(data / "audio" / "b.wav")
    a = capture.add_utterance(conn, raw_text="ola mundo", audio_path="audio/a.wav")
    capture.set_reviewed(conn, a, "olá mundo")
    b = capture.add_utterance(conn, raw_text="sem revisão", audio_path="audio/b.wav")
    c = capture.add_utterance(conn, raw_text="fora do treino", audio_path="audio/b.wav")
    capture.set_keep_for_training(conn, c, False)
    capture.add_utterance(conn, raw_text="sem áudio")

    assert export(data, tmp_path / "out") == 2
    rows = list(csv.DictReader(open(tmp_path / "out" / "manifesto.csv", encoding="utf-8")))
    by_id = {r["id"].split("/")[1]: r for r in rows}
    assert by_id[a]["texto"] == "olá mundo" and by_id[a]["ref_status"] == "editado"
    assert by_id[b]["texto"] == "sem revisão" and by_id[b]["ref_status"] == "bruto"
    assert by_id[a]["sr_orig"] == "48000" and abs(float(by_id[a]["dur_s"]) - 0.5) < 0.02
    with wave.open(str(tmp_path / "out" / by_id[a]["wav"])) as w:
        assert (w.getframerate(), w.getnchannels()) == (16000, 1)
    assert export(data, tmp_path / "out2", include_all=True) == 3


def test_origem_da_fala(client, tmp_path):
    u_app = gravar(client)
    r = client.post(
        "/api/transcribe",
        files={"audio": ("d.wav", b"x" * 100, "audio/wav")},
        data={"source": "desktop"},
    )
    conn = db(tmp_path)
    assert capture.get_utterance(conn, u_app)["source"] == "app"
    assert capture.get_utterance(conn, r.json()["utterance_id"])["source"] == "desktop"
    bad = client.post(
        "/api/transcribe", files={"audio": ("d.wav", b"x" * 100, "audio/wav")}, data={"source": "outro"}
    )
    assert bad.status_code == 422


def test_listar_falas_e_ouvir_audio(client):
    uid = gravar(client, dados=b"audio-de-teste" * 10)
    r = client.get("/api/utterances")
    assert r.status_code == 200
    item = next(u for u in r.json() if u["id"] == uid)
    assert item["raw_text"] == "olá mundo" and item["reviewed_text"] is None
    assert item["has_audio"] is True and item["keep_for_training"] is True
    a = client.get(f"/api/utterances/{uid}/audio")
    assert a.status_code == 200 and a.content == b"audio-de-teste" * 10
    assert a.headers["content-type"].startswith("audio/webm")
    assert client.get("/api/utterances/nao-existe/audio").status_code == 404


def test_corrigir_e_desfazer_revisao(client, tmp_path):
    uid = gravar(client)
    assert client.patch(f"/api/utterances/{uid}", json={"reviewed_text": " olá, mundo! "}).status_code == 200
    assert capture.get_utterance(db(tmp_path), uid)["reviewed_text"] == "olá, mundo!"
    client.patch(f"/api/utterances/{uid}", json={"reviewed_text": "  "})
    assert capture.get_utterance(db(tmp_path), uid)["reviewed_text"] is None


def test_audio_fora_da_base_nao_e_servido(client, tmp_path):
    uid = gravar(client)
    conn = db(tmp_path)
    with conn:
        conn.execute("UPDATE utterances SET audio_path = '../../etc/passwd' WHERE id = ?", (uid,))
    assert client.get(f"/api/utterances/{uid}/audio").status_code == 404


def test_salvar_de_novo_atualiza_a_mesma_nota(client, tmp_path):
    uid = gravar(client)
    r1 = client.post("/api/save", json={"text": "primeira", "name": "ideia", "utterance_ids": [uid]}).json()
    assert r1["updated"] is False
    r2 = client.post(
        "/api/save", json={"text": "corrigida", "name": "ideia", "replace": r1["file"], "format": "md"}
    ).json()
    assert r2["updated"] is True and r2["record_id"] == r1["record_id"]
    assert r2["file"] == r1["file"].replace(".txt", ".md")  # mesmo nome, só trocou o formato
    notas = sorted(p.name for p in (tmp_path / "notes").iterdir())
    assert notas == [r2["file"]]
    assert (tmp_path / "notes" / r2["file"]).read_text(encoding="utf-8") == "corrigida\n"
    conn = db(tmp_path)
    assert conn.execute("SELECT count(*) FROM records").fetchone()[0] == 1
    rec = conn.execute("SELECT final_text, note_file FROM records").fetchone()
    assert tuple(rec) == ("corrigida", r2["file"])


def test_replace_de_nota_inexistente_cria_nova(client, tmp_path):
    r = client.post("/api/save", json={"text": "x", "replace": "nao-existe.txt"}).json()
    assert r["updated"] is False and (tmp_path / "notes" / r["file"]).is_file()
    r = client.post("/api/save", json={"text": "y", "replace": "../../etc/passwd"}).json()
    assert r["updated"] is False
