from llm import parse_llm_output


def test_json_valido():
    draft, qs = parse_llm_output('{"draft": " texto ", "questions": ["Q1?", " ", "Q2?"]}')
    assert draft == "texto"
    assert qs == ["Q1?", "Q2?"]


def test_texto_que_nao_e_json_vira_rascunho():
    assert parse_llm_output("  só texto  ") == ("só texto", [])


def test_json_que_nao_e_objeto_vira_rascunho():
    assert parse_llm_output('["a"]') == ('["a"]', [])


def test_sem_perguntas():
    assert parse_llm_output('{"draft": "t"}') == ("t", [])
