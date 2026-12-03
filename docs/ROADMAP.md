# Roadmap

Cada fase tem **entregáveis** e um **critério de saída** mensurável. Uma fase só começa quando a
anterior bateu o critério ou quando há uma decisão registrada de pular. Prazos são estimativas
para trabalho em meio período.

```
F0 Fundação ──► F1 Reconhecedor ──► (decisão)
     │
     └────────► F2 Worker + base ──► F3 Relações e sínteses ──► F4 Ferramentas e MCP
                                                         F5 LoRA (condicional, em lab/)
```

F1 e F2 correm em paralelo: F1 em `lab/` (scripts fora da imagem) e F2 no app/worker.

---

## F0 — Fundação (≈ 1 semana) — *código pronto em 02/12; falta a semana de uso*

Objetivo: parar de jogar dados fora e ter onde guardá-los.

- [x] Pacote `knowledge/` com o esquema SQLite (`utterances`, `records`, `jobs`) e migrações por `PRAGMA user_version`.
- [x] `KEEP_AUDIO=1` (padrão; `0` desliga): `/api/transcribe` guarda o áudio em `data/audio/` e cria a fala, com modelo, parâmetros e tempo do STT.
- [x] A UI envia o texto da caixa como `reviewed_text` (quando a caixa tem só aquela fala); ao salvar, liga as falas à nota e enfileira `process_record`.
- [x] `keep_for_training` por fala (API `PATCH /api/utterances/{id}`; sem botão na UI ainda) e `DELETE` que apaga também o áudio.
- [x] `python -m knowledge.export`: WAV 16 kHz + `manifesto.csv` ([DADOS](avaliacao/DADOS.md)).
- [x] Testes (esquema, API, falha da base sem afetar a Captura, exportação) e teste de ponta a ponta no container.
- [x] Ditado por atalho global (`desktop/ditar.sh`, KDE/Wayland): grava só quando acionado, salva com `source='desktop'`, guarda pendentes se o app estiver fora.
- [ ] Usar por 1 semana (página e atalho) e conferir o volume e a qualidade do que foi guardado.

**Saída:** 1 semana de uso normal gera falas com áudio e texto, exportáveis para `lab/`.

## F1 — Reconhecedor (≈ 1–2 semanas, em `lab/`)

Objetivo: escolher o melhor STT pronto, medindo na **sua** voz.

- [ ] `lab/`: leitor de manifesto, normalização de texto, WER, bootstrap pareado por fala, RTF e RAM.
- [ ] Tela ou script de revisão: ouvir cada fala e confirmar/corrigir a referência.
- [ ] Conjunto de teste novo segundo o [protocolo](avaliacao/PROTOCOLO_ASR.md): 150–300 falas reais, conferidas ouvindo e congeladas.
- [ ] Separar também um `dev` (≈ 100 falas) para ajustes. O `test` só é aberto na decisão.
- [ ] Benchmark no `dev`: `small`, `medium`, `large-v3-turbo` (int8) e Parakeet (se rodar em pt-BR).
- [ ] No melhor Whisper: medir `vad_filter` e `hotwords`/`initial_prompt` ligados e desligados, um por vez.
- [ ] Métricas: WER, acerto em termos do glossário, tempo por segundo de áudio, pico de RAM.
- [ ] Neste repo: `app/stt/` com interface `Transcriber` e backend escolhido por `STT_BACKEND`.

**Saída (decisão):** trocar de modelo se o IC 95 % da diferença não cruzar zero, o ganho for **≥ 5 %
relativo**, o RTF ficar ≤ 1,5× o atual e o acerto de termos não piorar
([protocolo](avaliacao/PROTOCOLO_ASR.md#critério-de-troca)). Medir a largura do IC no `dev` antes de fixar
o tamanho do `test`. Registrar em ADR.

## F2 — Worker e base mínima (≈ 2 semanas)

Objetivo: cada nota aprovada vira algo pesquisável e resumido, sem atrasar a gravação.

- [ ] Serviço `worker` no Compose; fila em SQLite com `attempts`, `run_after` e lock.
- [ ] Jobs: `chunk`, `embed` (`bge-m3` via Ollama), `summarize`, `keywords`.
- [ ] `documents`, `chunks`, FTS5 e `sqlite-vec`; busca híbrida (RRF).
- [ ] Importar as notas antigas de `notes/` como registros sem áudio.
- [ ] UI: aba **Base** com busca e, em cada nota, resumo e palavras-chave.
- [ ] Prompts versionados em `config/prompts/` (o `prompt_version` vai em cada derivado).
- [ ] O worker pausa enquanto a Captura está em uso.

**Saída:** nota salva → resumo e busca disponíveis em ≤ 5 min; gravar e transcrever não ficam mais
lentos do que hoje (medir antes e depois).

## F3 — Relações e sínteses (≈ 2 semanas)

Objetivo: a base começa a "conversar" consigo mesma.

- [ ] `entities` e `mentions` (extração pelo LLM, com normalização de nomes pelo glossário).
- [ ] `links`: `similar` (vizinhos por vetor acima de um limiar) e `mentions_same`; o LLM explica o vínculo em uma frase.
- [ ] Jobs agendados: `digest` semanal (temas, ideias soltas, perguntas abertas) e `find_gaps`.
- [ ] Avaliação 👍/👎 nos derivados; relatório de utilidade por `prompt_version`.
- [ ] Sugestão de termos para o glossário a partir das correções (`raw_text` vs `reviewed_text`).

**Saída:** em 20 notas suas, ≥ 70 % das relações sugeridas avaliadas como úteis.

## F4 — Ferramentas e MCP (≈ 2 semanas)

Objetivo: pesquisar fora da base, com fonte, e abrir a base para outros clientes.

- [ ] Serviço `searxng` no Compose; `web_search` e `fetch_url` (trafilatura) com cache em `documents(kind='web')`.
- [ ] Job `research(pergunta)`: laço de ferramentas com limite de chamadas; resposta só com trechos recuperados, cada afirmação marcada "com fonte"/"sem fonte".
- [ ] Servidor MCP (`mcp/`) com `search_kb`, `get_document`, `related`, `save_insight` (e `research` opcional).
- [ ] Testes com páginas que tentam injeção de prompt.

**Saída:** 10 pesquisas de exemplo com todas as afirmações rastreáveis a uma URL ou nota; a base é
consultável pelo Claude Code via MCP.

## F5 — LoRA (condicional, em `lab/`, treino na RTX 4050)

Só começa se **as duas** condições valerem:
1. Depois da F1 ainda há erro relevante (ex.: termos técnicos ou ruído que incomodam no uso);
2. Há **≥ 2 h** de pares (áudio, texto revisado) da F0 com `keep_for_training`.

- [ ] Preparar `lab/` na máquina da RTX 4050 (Debian 13, 16 GB): requisitos fixados, dados por caminho configurável.
- [ ] Opcional: pré-ajuste com ruído em bases públicas no ModelScope ([ADR 0009](adr/0009-treino-em-gpu-local.md)); a sua voz só na 4050.
- [ ] Cronometrar ~50 passos e extrapolar antes de qualquer corrida longa.
- [ ] LoRA no decoder e no encoder (com GPU, a Etapa B deixa de ser o último recurso); early stopping no `dev`.
- [ ] Fundir, converter para CTranslate2 int8, comparar no `test` com o mesmo critério da F1.

A mistura da U-Net (λ, α, peso por confiança) também é refinada aqui, contra o modelo final, e só entra
no produto se vencer no `test` ([ADR 0006](adr/0006-realce-de-audio-fica-no-lab.md)).

---

## Riscos

| Risco | Mitigação |
|---|---|
| LLM de 8B inventa relações e fatos | derivados marcados com fonte; avaliação 👍/👎; nada substitui o `raw_text` |
| Worker disputa CPU com a gravação | pausa quando a Captura está ativa; jobs em horário ocioso |
| Contaminação do teste | `test` congelado e com hash; nunca entra em treino |
| Referência "bruta" tomada como verdade | `ref_status` no manifesto; o `test` é conferido ouvindo |
| Áudio guardado é dado sensível | opt-in, pasta fora do Git, botão para apagar o registro com o áudio |
| Escopo cresce sem fim | só entra no backlog o que tem fase e critério de saída |
