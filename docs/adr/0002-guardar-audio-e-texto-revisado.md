# 0002 — Guardar áudio, transcrição bruta e texto revisado

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
Hoje `/api/transcribe` apaga o áudio logo depois de transcrever, e a correção que você faz na caixa de
texto se perde. A pesquisa de 02/12 aponta que 2–5 h da sua própria voz, transcritas, valem mais que
centenas de horas de bases públicas, tanto para **testar** modelos quanto para um eventual LoRA.

## Decisão
Com `KEEP_AUDIO=1` (opt-in), cada gravação guarda o áudio em `data/audio/` e o registro guarda
`raw_text`, `reviewed_text` e `final_text`. Uma marcação por gravação (`keep_for_training`) define se
ela pode ir para teste/treino.

## Alternativas consideradas
- Gravar um conjunto à parte só para teste: continua útil para completar o `test` (condições de ruído
  controladas), mas não captura o uso real nem gera volume.

## Consequências
- Cerca de 1 MB por minuto em Opus/WebM; 5 h ≈ 300 MB.
- Dado pessoal sensível: fora do Git, apagável pela interface, nunca enviado para fora.
- A diferença `raw_text` × `reviewed_text` também mede o WER do uso real e alimenta o glossário (ADR 0008).
