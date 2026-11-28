from datetime import datetime

from notes import safe_filename

NOW = datetime(2026, 1, 2, 3, 4, 5)


def test_sem_nome():
    assert safe_filename(None, NOW) == "2026-01-02_030405.txt"
    assert safe_filename("  ", NOW) == "2026-01-02_030405.txt"


def test_caracteres_especiais():
    assert safe_filename("Minha ideia/../x!", NOW) == "2026-01-02_030405_Minha_ideia_x.txt"


def test_limite_de_60():
    name = safe_filename("a" * 100, NOW)
    assert name == "2026-01-02_030405_" + "a" * 60 + ".txt"


def test_extensao_md():
    assert safe_filename("Ideia", NOW, "md") == "2026-01-02_030405_Ideia.md"
