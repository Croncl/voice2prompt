import pytest

from config import _language


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("pt", "pt"),
        ("pt_BR", "pt"),
        ("pt-BR", "pt"),
        ("PT", "pt"),
        ("pt_BR.UTF-8", "pt"),
        ("auto", "auto"),
        ("Auto", "auto"),
        ("", "pt"),
        ("en", "en"),
    ],
)
def test_language(valor, esperado):
    assert _language(valor) == esperado
