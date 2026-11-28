from llm import parse_llm_output


def test_json_valido():
    raw = '{"title": " Ideia  nova. ", "draft": " texto ", "questions": ["Q1?", " ", "Q2?"]}'
    out = parse_llm_output(raw)
    assert out == {"title": "Ideia nova", "draft": "texto", "questions": ["Q1?", "Q2?"]}


def test_texto_que_nao_e_json_vira_rascunho():
    assert parse_llm_output("  só texto  ") == {"title": "", "draft": "só texto", "questions": []}


def test_json_que_nao_e_objeto_vira_rascunho():
    assert parse_llm_output('["a"]') == {"title": "", "draft": '["a"]', "questions": []}


def test_sem_perguntas_nem_titulo():
    assert parse_llm_output('{"draft": "t"}') == {"title": "", "draft": "t", "questions": []}


def test_titulo_longo_e_cortado():
    assert len(parse_llm_output('{"title": "' + "a" * 200 + '", "draft": "t"}')["title"]) == 80
