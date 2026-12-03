# Registros de decisão (ADR)

Uma decisão por arquivo: contexto, decisão, alternativas e consequências. Para mudar uma decisão, crie
uma ADR nova que **substitui** a antiga e marque a antiga como `Substituída por NNNN`. Não reescreva a história.

| # | Decisão | Status |
|---|---|---|
| [0001](0001-separar-captura-e-conhecimento.md) | Separar Captura (síncrona) e Conhecimento (assíncrono), unidos pelo Registro | Aceita |
| [0002](0002-guardar-audio-e-texto-revisado.md) | Guardar áudio, transcrição bruta e texto revisado (opt-in) | Aceita |
| [0003](0003-armazenamento-sqlite-vetores-fts-arestas.md) | SQLite + sqlite-vec + FTS5 + tabela de arestas, sem banco de grafos | Aceita |
| [0004](0004-fila-em-sqlite-e-worker-proprio.md) | Fila em SQLite e worker próprio, sem Redis/Celery | Aceita |
| [0005](0005-ollama-para-llm-e-embeddings.md) | Ollama para LLM e embeddings (`qwen3:8b`, `bge-m3`) | Aceita |
| [0006](0006-realce-de-audio-fica-no-lab.md) | Realce de áudio e treino ficam em `lab/`, fora do runtime | Aceita |
| [0007](0007-ferramentas-com-fonte-e-mcp.md) | Ferramentas com citação obrigatória; base exposta por MCP | Aceita |
| [0008](0008-auto-aprimoramento-delimitado.md) | Auto-aprimoramento só medido e aprovado | Aceita |
| [0009](0009-treino-em-gpu-local.md) | Treino na RTX 4050 local; ModelScope só com bases públicas | Aceita |

Modelo para novas ADRs: [`0000-modelo.md`](0000-modelo.md).
