# Arquitetura

Estado atual: só a **Captura** existe (`app/`). O resto é a arquitetura-alvo. Cada peça entra numa fase
do [ROADMAP](ROADMAP.md); as escolhas estão justificadas nas [ADRs](adr/).

## Visão geral

```mermaid
flowchart LR
  subgraph Captura["Captura (síncrono) — app/"]
    UI[Navegador<br/>grava áudio] --> API[FastAPI]
    API --> STT[STT plugável<br/>faster-whisper / Parakeet]
    API --> ORG[Organizar com LLM<br/>formatos atuais]
  end

  API -- "grava Registro" --> DB[(SQLite<br/>data/knowledge.db)]
  API -- "áudio (opt-in)" --> FS[(data/audio/)]
  API -- "enfileira jobs" --> DB

  subgraph Conhecimento["Conhecimento (assíncrono) — worker/"]
    W[Worker<br/>consome a fila] --> LLM[Ollama<br/>qwen3:8b]
    W --> EMB[Ollama<br/>bge-m3]
    W --> TOOLS[Ferramentas<br/>busca web, ler URL]
    TOOLS --> SX[SearxNG]
  end

  DB <--> W
  DB --> MCP[Servidor MCP<br/>buscar / ler / relacionar]
  DB --> API
  FS -. "exporta pares áudio+texto" .-> LAB[lab/<br/>benchmark, LoRA]
  LAB -. "modelo escolhido (config)" .-> STT
```

## Componentes

| Componente | Onde | Tecnologia | Fase |
|---|---|---|---|
| Interface web | `app/static/` | HTML/JS (atual) | existe |
| Ditado por atalho | `desktop/` | bash + `pw-record` + `curl`; atalho global do KDE | 0 — feito |
| API de captura | `app/` | FastAPI (atual) | existe |
| STT plugável | `app/stt/` | faster-whisper; Parakeet via ONNX se vencer no teste | 1 |
| Registro + fila | `knowledge/` (biblioteca compartilhada) | SQLite (WAL) | **0 — feito** |
| Worker | `worker/` (container próprio) | Python, mesmo código de `knowledge/` | 2 |
| LLM | serviço `ollama` (atual) | `qwen3:8b` Q4 | existe |
| Embeddings | serviço `ollama` | `bge-m3` (multilíngue, ~1,2 GB) | 2 |
| Busca vetorial + textual | dentro do SQLite | `sqlite-vec` + FTS5 | 2 |
| Busca web | serviço `searxng` | SearxNG + extração de texto (trafilatura) | 4 |
| Servidor MCP | `mcp/` | SDK MCP oficial em Python, stdio e HTTP | 4 |
| Laboratório | `lab/` | scripts Python fora da imagem; treino na RTX 4050 (ADR 0009) | 1, 5 |

## Registro

Fronteira entre Captura e Conhecimento. São duas tabelas, porque uma nota pode juntar várias gravações
(a fala inicial e os complementos):

- **`utterances`** (uma por gravação): `audio_path` (só com `KEEP_AUDIO=1`), `raw_text` (saída do STT, **nunca
  alterada**), `reviewed_text` (o texto da caixa ao organizar, se a caixa tinha só essa fala), `stt_model`,
  `stt_params`, `stt_seconds`, `duration_s`, `language`, `keep_for_training`, `record_id`.
- **`records`** (uma por nota aprovada): `final_text`, `note_file`, `title`, `mode`, `inputs` (textos enviados ao LLM).

`reviewed_text` não é verdade de referência: com "organizar ao terminar" ligado, ninguém o conferiu. Para
teste e treino, a referência é confirmada ouvindo o áudio ([protocolo](avaliacao/PROTOCOLO_ASR.md)).

## Modelo de dados (SQLite)

Um arquivo, `data/knowledge.db`. As notas em `notes/` continuam sendo gravadas como hoje (legíveis
fora do app, compatíveis com Obsidian); o banco é a fonte para busca e derivados.

```sql
-- Captura (migração 1, F0 — implementada em knowledge/schema.py)
utterances(id PK, created_at, record_id FK, audio_path, duration_s, language,
           raw_text, reviewed_text, stt_model, stt_params JSON, stt_seconds, keep_for_training)
records(id PK, created_at, title, mode, inputs JSON, final_text, note_file)

-- Próximas fases (ainda não criadas)

-- Unidade de busca: trechos de notas OU de páginas web
documents(id PK, kind CHECK(kind IN ('record','web','derived')), source_id, url, title,
          fetched_at, text)
chunks(id PK, document_id FK, ord, text, tokens)
chunks_fts  -- FTS5 sobre chunks.text (busca por palavra)
chunks_vec  -- sqlite-vec vec0(embedding float[1024]) (busca por significado)

-- Derivados do LLM (sempre com origem e versão do prompt)
derived(id PK, kind CHECK(kind IN ('summary','keywords','insight','research','digest')),
        content, sources JSON, has_sources BOOL,
        model, prompt_version, created_at, rating NULL)

-- Grafo leve
entities(id PK, name, type, aliases JSON)          -- pessoa, projeto, tecnologia, conceito
mentions(entity_id FK, document_id FK, chunk_id FK)
links(src_id, dst_id, kind, score, reason, created_by, created_at)
  -- kind: 'similar' | 'mentions_same' | 'continues' | 'contradicts' | 'cites'

-- Fila (migração 1, F0)
jobs(id PK, kind, payload JSON, status, priority, attempts,
     run_after, locked_by, locked_at, error, created_at, finished_at)
```

### Por que não um banco vetorial ou de grafos separado

Resumo da [ADR 0003](adr/0003-armazenamento-sqlite-vetores-fts-arestas.md): o volume esperado (uma pessoa,
milhares de notas, centenas de milhares de trechos) cabe com folga em SQLite. Um arquivo só é fácil de
copiar, versionar e inspecionar. A **busca híbrida** (FTS5 + vetores, fundidos por RRF) recupera melhor
que só vetores, sobretudo com siglas e termos técnicos. As **relações** são linhas em `links` e `mentions`
e dá para percorrer o grafo com `WITH RECURSIVE`. Se um dia não bastar, a migração para Postgres + pgvector
é direta, porque o esquema é relacional.

## Fluxos

### 1. Gravar e aprovar (síncrono, como hoje)
1. `POST /api/transcribe` → STT → cria a `utterance` (e guarda o áudio) → devolve texto e `utterance_id`.
2. Ao organizar, se a caixa tinha só aquela fala, a UI manda o texto como `reviewed_text` (`PATCH /api/utterances/{id}`).
3. `POST /api/organize` (como hoje).
4. `POST /api/save` → grava o TXT/MD, cria o `record`, liga as falas da sessão e **enfileira** `process_record`.

Se o banco falhar, a transcrição e o TXT seguem normalmente (o erro vai para o log).

### 2. Processar um Registro (assíncrono)
`process_record` → `chunk` → `embed` → `summarize` + `keywords` + `entities` → `link_similar`.
Cada etapa é um job; se uma falha, só ela é refeita.

### 3. Sínteses periódicas
Agendador do worker (ex.: diário, 3h) enfileira `digest` e `find_gaps`. Vale só para o que mudou desde a última execução.

### 4. Pesquisa sob demanda
Você pede pela UI ou via MCP → job `research(pergunta)` → laço curto de ferramentas (máx. N chamadas):
`search_kb` → `web_search` → `fetch_url` → salva páginas como `documents(kind='web')` → resposta que
**só usa trechos recuperados** e cita cada um.

## Ferramentas do agente

Mesmo conjunto usado pelo worker e exposto pelo MCP:

| Ferramenta | Faz | Efeito colateral |
|---|---|---|
| `search_kb(query, k)` | busca híbrida nas notas e páginas salvas | nenhum |
| `get_document(id)` | lê nota/página inteira | nenhum |
| `related(id)` | vizinhos no grafo + motivo | nenhum |
| `web_search(query)` | SearxNG, top N resultados | envia a consulta à web |
| `fetch_url(url)` | baixa e extrai o texto principal | grava `documents(kind='web')` |
| `save_insight(text, sources)` | grava um derivado | escreve no banco |

Regras: sem ferramenta que execute código ou apague dados; limite de chamadas por job; todo conteúdo
vindo da web é **dado, não instrução** (proteção contra injeção de prompt).

## Orçamento de RAM (alvo 16–20 GB)

| Peça | Estimativa | Observação |
|---|---|---|
| STT `small` int8 | ~1 GB | `large-v3-turbo` int8: ~2 GB *(medir)* |
| `qwen3:8b` Q4 + contexto 8k | ~6–7 GB | Ollama descarrega após `keep_alive` |
| `bge-m3` | ~1,2 GB | |
| SearxNG | ~0,3 GB | |
| App + worker + SQLite + SO | ~2–3 GB | |
| **Total** | **~11–14 GB** | sobra para modelos maiores em lote |

Regra de convivência: o worker **pausa** quando há transcrição ou organização em andamento
(a Captura tem prioridade). `OLLAMA_MAX_LOADED_MODELS=2` (LLM + embeddings).

## Estrutura de pastas (alvo)

```
voice2prompt/
├── app/                 # Captura (FastAPI + UI) — existe
│   └── stt/             # backends de STT (whisper, parakeet)
├── knowledge/           # biblioteca: esquema, repositórios, busca, fila, ferramentas
├── worker/              # processo assíncrono (consome jobs)
├── mcp/                 # servidor MCP sobre knowledge/
├── lab/                 # avaliação e treino do STT (não entra na imagem)
├── config/              # glossário, formatos, prompts versionados (do usuário)
├── data/                # knowledge.db, audio/, export/  (fora do Git)
├── notes/               # TXT/MD aprovados (fora do Git)
├── docs/                # este material
└── docker-compose.yml
```

`knowledge/` é um pacote Python instalado em `app`, `worker` e `mcp`, para que os três usem o mesmo
esquema e as mesmas consultas.
