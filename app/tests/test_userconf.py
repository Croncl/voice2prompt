import pytest

import config
import userconf


@pytest.fixture(autouse=True)
def conf_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path / "config")
    monkeypatch.setattr(config, "GLOSSARY", "")
    return tmp_path / "config"


def test_sem_glossario():
    assert userconf.load_glossary() == []


def test_glossario_do_env_e_do_arquivo(conf_dir, monkeypatch):
    monkeypatch.setattr(config, "GLOSSARY", "FastAPI, Ollama")
    conf_dir.mkdir()
    (conf_dir / "glossario.txt").write_text(
        "# comentário, ignorado\n\nKubernetes, Ollama\n  Maria Eduarda  \n", encoding="utf-8"
    )
    assert userconf.load_glossary() == ["FastAPI", "Ollama", "Kubernetes", "Maria Eduarda"]


def test_ensure_defaults_cria_modelo_sem_termos(conf_dir):
    userconf.ensure_defaults()
    assert (conf_dir / "glossario.txt").exists()
    assert userconf.load_glossary() == []


def test_ensure_defaults_nao_sobrescreve(conf_dir):
    conf_dir.mkdir()
    (conf_dir / "glossario.txt").write_text("Meu Termo\n", encoding="utf-8")
    userconf.ensure_defaults()
    assert userconf.load_glossary() == ["Meu Termo"]
