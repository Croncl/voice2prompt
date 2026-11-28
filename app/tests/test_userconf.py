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


def test_sem_modes_json_usa_padrao():
    ids = [m["id"] for m in userconf.load_modes()]
    assert ids == ["topicos", "prompt", "resumido", "completo", "sugestoes"]


def test_modes_json_personalizado(conf_dir):
    conf_dir.mkdir()
    (conf_dir / "modes.json").write_text(
        '[{"id": "email", "label": "E-mail", "instruction": "Escreva um e-mail."},'
        ' {"id": "ata", "instruction": "Escreva uma ata."},'
        ' {"id": "email", "label": "repetido", "instruction": "x"}]',
        encoding="utf-8",
    )
    assert userconf.load_modes() == [
        {"id": "email", "label": "E-mail", "instruction": "Escreva um e-mail."},
        {"id": "ata", "label": "ata", "instruction": "Escreva uma ata."},
    ]


@pytest.mark.parametrize("conteudo", ["{nao é json", "{}", "[]", '[{"id": "x"}]', '["texto"]'])
def test_modes_json_invalido_usa_padrao(conf_dir, conteudo):
    conf_dir.mkdir()
    (conf_dir / "modes.json").write_text(conteudo, encoding="utf-8")
    assert userconf.load_modes()[0]["id"] == "topicos"


def test_ensure_defaults_cria_modes_json_valido(conf_dir):
    userconf.ensure_defaults()
    assert (conf_dir / "modes.json").exists()
    assert len(userconf.load_modes()) == 5
