from prompts import MODES, OrganizeRequest, build_user_message


def test_primeira_organizacao_lista_falas_e_ignora_vazias():
    msg = build_user_message(OrganizeRequest(mode="resumido", notes=["ideia A", "  ", "ideia B"]))
    assert MODES["resumido"] in msg
    assert "1. ideia A" in msg
    assert "3. ideia B" in msg
    assert "Texto atual" not in msg


def test_modo_invalido_cai_em_topicos():
    msg = build_user_message(OrganizeRequest(mode="nao-existe", notes=["x"]))
    assert MODES["topicos"] in msg


def test_ajuste_inclui_rascunho_e_adicao():
    req = OrganizeRequest(mode="prompt", notes=["x"], draft="rascunho", addition="mais isto")
    msg = build_user_message(req)
    assert "Texto atual:\nrascunho" in msg
    assert "mais isto" in msg


def test_ajuste_sem_adicao_pede_reescrita():
    msg = build_user_message(OrganizeRequest(notes=["x"], draft="rascunho", addition="  "))
    assert "Reescreva o texto atual" in msg


def test_glossario_entra_na_mensagem():
    msg = build_user_message(OrganizeRequest(notes=["x"]), ["FastAPI", "Ollama"])
    assert "Termos corretos" in msg and "FastAPI, Ollama" in msg
    assert "Termos corretos" not in build_user_message(OrganizeRequest(notes=["x"]), [])


def test_modos_personalizados():
    modes = {"email": "Escreva um e-mail."}
    assert "Escreva um e-mail." in build_user_message(OrganizeRequest(mode="email", notes=["x"]), modes=modes)
    # sem 'topicos' disponível, o modo inválido cai no primeiro
    assert "Escreva um e-mail." in build_user_message(OrganizeRequest(mode="?", notes=["x"]), modes=modes)


def test_regra_de_idioma():
    from prompts import language_rule, system_prompt

    assert language_rule("pt").startswith("Responda em português do Brasil")
    assert language_rule("en-US").startswith("Responda em inglês")
    assert "código 'ja'" in language_rule("ja")
    assert language_rule(None) == language_rule("auto") == "Responda no mesmo idioma em que o usuário falou."
    assert "{language_rule}" not in system_prompt("pt")
