# 0004 — Fila em SQLite e worker próprio

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
O processamento é assíncrono, gradual e de baixa vazão (dezenas de jobs por dia, cada um de segundos a minutos).

## Decisão
Tabela `jobs` no mesmo SQLite, consumida por um processo `worker` (container próprio) que pega um job com
`UPDATE … RETURNING` e grava status, tentativas, erro e `run_after` (backoff). O agendamento periódico
(digest, lacunas) é um laço simples no próprio worker.

## Alternativas consideradas
- Redis + RQ/Celery: mais um serviço; vazão desnecessária.
- Tarefas em background do FastAPI: morrem com o processo web e disputam CPU com a gravação.

## Consequências
- Jobs sobrevivem a reinícios e podem ser reprocessados (ex.: novo prompt → refazer resumos).
- Um worker por vez basta; o LLM em CPU é o gargalo, não a fila.
- O worker consulta uma flag de "Captura ativa" para pausar.
