# 0005 — Ollama para LLM e embeddings

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
O Ollama já está no Compose com `qwen3:8b`. O processamento precisa também de embeddings multilíngues
bons em português.

## Decisão
- LLM: `qwen3:8b` (Q4) como padrão; modelos maiores (ex.: 14B) só em jobs de lote, configuráveis por tipo de job.
- Embeddings: `bge-m3` pelo próprio Ollama (`/api/embed`), 1024 dimensões.
- `OLLAMA_MAX_LOADED_MODELS=2` e `keep_alive` curto para devolver a RAM.

## Alternativas consideradas
- llama.cpp server / sentence-transformers diretos: mais um runtime e PyTorch no container.

## Consequências
- Um só serviço de modelos; trocar modelo é configuração.
- Velocidade em CPU (~5–10 tokens/s esperados no 8B; *medir*) só serve para trabalho assíncrono.
- Cada derivado registra `model` e `prompt_version` para comparação posterior.
