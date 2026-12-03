# 0001 — Separar Captura e Conhecimento

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
O objetivo junta duas coisas com exigências opostas: transcrever **com precisão e rápido** enquanto você
espera, e **processar com IA** (resumos, relações, pesquisa), o que é lento em CPU (minutos por nota) e pode errar.

## Decisão
Dois sistemas. A **Captura** (`app/`) é síncrona, produz Registros e não depende do processamento.
O **Conhecimento** (`worker/`, `knowledge/`) é assíncrono, lê Registros e escreve derivados. O contrato
entre eles é a tabela `records` ([ARQUITETURA](../ARQUITETURA.md#registro)).

## Alternativas consideradas
- Processar tudo na hora do "Salvar": trava a interface por minutos e falha junto com o LLM.
- Microsserviços com API entre eles: complexidade sem ganho para um usuário numa máquina.

## Consequências
- O worker pode cair, atrasar ou ser trocado sem afetar a gravação.
- O texto bruto do STT é preservado; o LLM só produz texto derivado.
- `knowledge/` precisa ser um pacote compartilhado para evitar esquemas divergentes.
