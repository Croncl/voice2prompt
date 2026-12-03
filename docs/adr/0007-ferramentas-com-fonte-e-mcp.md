# 0007 — Ferramentas com citação obrigatória; base exposta por MCP

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
O objetivo é produzir conhecimento com base comprovada, pesquisando na web e em URLs. Modelos de 8B
inventam, e páginas web podem conter instruções maliciosas.

## Decisão
- Ferramentas mínimas: `search_kb`, `get_document`, `related`, `web_search` (SearxNG local), `fetch_url`, `save_insight`.
- O job de pesquisa só responde com trechos recuperados; cada afirmação leva a fonte (nota ou URL) ou é marcada `sem fonte`.
- Conteúdo externo é tratado como dado: delimitado no prompt, sem ferramentas destrutivas disponíveis, limite de chamadas por job.
- As mesmas ferramentas (as de leitura e `save_insight`) são expostas por um **servidor MCP**, para que clientes mais
  capazes (ex.: Claude Code) usem a base quando você quiser.

## Alternativas consideradas
- API de busca paga: tira a pesquisa da máquina e custa. SearxNG mantém tudo local, exceto a consulta.
- Agente autônomo com laço aberto: imprevisível em CPU e difícil de auditar.

## Consequências
- Páginas baixadas viram `documents(kind='web')` e entram na busca, com URL e data.
- Pesquisas são rascunhos revisáveis, não verdades.
