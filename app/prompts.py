"""Instruções enviadas ao LLM."""

from pydantic import BaseModel

# Formatos padrão; o usuário pode trocar/estender em config/modes.json (ver userconf.py).
DEFAULT_MODES = [
    {
        "id": "topicos",
        "label": "Tópicos",
        "instruction": "Organize o conteúdo em uma estrutura hierárquica de tópicos e subtópicos, em markdown com '-' e indentação.",
    },
    {
        "id": "prompt",
        "label": "Prompt para IA",
        "instruction": "Transforme o conteúdo em um prompt claro e bem estruturado para enviar a uma IA, com objetivo, contexto, requisitos, restrições e formato de saída esperado. Inclua apenas o que foi dito.",
    },
    {
        "id": "resumido",
        "label": "Resumido",
        "instruction": "Escreva uma versão resumida e organizada: curta, mas com todas as informações principais.",
    },
    {
        "id": "completo",
        "label": "Completo",
        "instruction": "Escreva uma versão completa e bem organizada, em seções com títulos, preservando todos os detalhes ditos.",
    },
    {
        "id": "sugestoes",
        "label": "Completo + sugestões",
        "instruction": "Escreva uma versão organizada do que foi dito e, depois, acrescente uma seção separada '## Sugestões' com ideias e melhorias suas. As sugestões devem ficar claramente separadas do que o usuário disse.",
    },
]

MODES = {m["id"]: m["instruction"] for m in DEFAULT_MODES}

LANGUAGE_NAMES = {
    "pt": "português do Brasil",
    "en": "inglês",
    "es": "espanhol",
    "fr": "francês",
    "de": "alemão",
    "it": "italiano",
}

SYSTEM = """Você organiza ideias faladas por um usuário (transcritas por reconhecimento de voz).
Regras:
- {language_rule}
- NÃO invente fatos, requisitos ou detalhes que o usuário não disse (exceto na seção de sugestões, quando pedida).
- Corrija erros óbvios de transcrição e remova hesitações ("é...", "tipo", repetições).
- Preserve nomes, números, termos técnicos e a intenção original.
- Em "draft" coloque SOMENTE o texto organizado, sem comentários seus sobre a tarefa.
- Em "title" coloque um título curto (3 a 8 palavras) que resuma o assunto, sem aspas nem ponto final.
- Em "questions" liste de 0 a 5 perguntas curtas sobre informações importantes que estão ausentes ou ambíguas. Se estiver tudo claro, retorne lista vazia.
Formato de saída: JSON com as chaves "title" (string), "draft" (string) e "questions" (lista de strings)."""

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "draft": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "draft", "questions"],
}


def language_rule(language: str | None) -> str:
    code = (language or "").strip().lower().split("-")[0]
    if not code or code == "auto":
        return "Responda no mesmo idioma em que o usuário falou."
    name = LANGUAGE_NAMES.get(code, f"no idioma de código '{code}'")
    prefix = "Responda em " if code in LANGUAGE_NAMES else "Responda "
    return f"{prefix}{name} (o idioma em que o usuário falou), inclusive título e perguntas."


def system_prompt(language: str | None) -> str:
    return SYSTEM.replace("{language_rule}", language_rule(language))


class OrganizeRequest(BaseModel):
    mode: str = "topicos"
    language: str | None = None  # idioma detectado pelo Whisper (quando SPEECH_LANGUAGE=auto)
    notes: list[str] = []
    draft: str | None = None
    addition: str | None = None


def glossary_block(terms: list[str]) -> str:
    if not terms:
        return ""
    return "\n\nTermos corretos (a transcrição pode ter errado a grafia; use exatamente assim): " + ", ".join(
        terms
    )


def pick_instruction(mode: str, modes: dict[str, str]) -> str:
    """Instrução do modo pedido; se não existir, 'topicos' ou o primeiro disponível."""
    if mode in modes:
        return modes[mode]
    return modes.get("topicos") or next(iter(modes.values()))


def build_user_message(
    req: OrganizeRequest, glossary: list[str] | None = None, modes: dict[str, str] | None = None
) -> str:
    instruction = pick_instruction(req.mode, modes or MODES)
    notes = "\n".join(f"{i}. {n}" for i, n in enumerate(req.notes, 1) if n.strip())
    terms = glossary_block(glossary or [])
    if not req.draft:
        return f"Modo: {instruction}{terms}\n\nFalas do usuário, em ordem:\n{notes}"
    addition = (req.addition or "").strip() or (
        "Reescreva o texto atual no formato do modo selecionado, sem perder informações."
    )
    return (
        f"Modo: {instruction}{terms}\n\n"
        f"Texto atual:\n{req.draft}\n\n"
        f"Novo ajuste do usuário (incorpore ao texto, mantendo o que não foi contestado):\n{addition}\n\n"
        f"Histórico das falas, para contexto:\n{notes}"
    )
