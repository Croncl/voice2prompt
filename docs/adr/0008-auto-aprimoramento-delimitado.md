# 0008 — Auto-aprimoramento só medido e aprovado

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
"Se auto aprimorar" pode significar desde sugerir um termo no glossário até um agente que reescreve os
próprios prompts ou código. O segundo é arriscado e não verificável.

## Decisão
São permitidos apenas ciclos com medição e aprovação humana:
1. Glossário sugerido a partir de `raw_text` × `reviewed_text`.
2. Pares de áudio/texto para teste e treino do STT (via `lab/`).
3. Avaliação 👍/👎 dos derivados para escolher a versão do prompt.
4. Lista de lacunas/perguntas abertas que **propõe** pesquisas.

## Consequências
- Nenhuma troca automática de modelo, prompt ou código.
- Toda melhoria deixa rastro (ADR, versão de prompt, avaliação).
