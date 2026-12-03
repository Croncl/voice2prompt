# 0003 — Armazenamento: SQLite + sqlite-vec + FTS5 + tabela de arestas

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
A base precisa guardar conhecimento diverso (notas, páginas web, resumos, insights), ser recuperável
por palavra **e** por significado, mostrar relações entre assuntos e crescer. Volume esperado: uma pessoa,
de milhares a dezenas de milhares de notas, centenas de milhares de trechos. Orçamento de RAM apertado.

## Decisão
Um único SQLite (`data/knowledge.db`, modo WAL) com:
- **FTS5** para busca lexical (siglas, nomes, termos técnicos, que os vetores tratam mal);
- **sqlite-vec** para busca vetorial (embeddings de 1024 dimensões do `bge-m3`);
- **busca híbrida** com fusão por *Reciprocal Rank Fusion*;
- **grafo leve** nas tabelas `entities`, `mentions` e `links`, percorrido com `WITH RECURSIVE`.

## Alternativas consideradas
- **Chroma / Qdrant:** mais um serviço e mais RAM, e a busca lexical e as relações ficariam em outro lugar.
- **Neo4j / GraphRAG:** grafo explícito tem valor, mas a extração de grafo completo exige muitas chamadas de
  LLM por documento; com 8B em CPU, horas por lote e qualidade incerta. As relações úteis (similaridade,
  mesma entidade, continuação) cabem em tabelas.
- **Postgres + pgvector:** ótimo, mas é um servidor a mais. Fica como caminho de migração (esquema relacional igual).

## Consequências
- Backup = copiar um arquivo. Inspeção com qualquer cliente SQLite.
- Busca vetorial exata (força bruta) no sqlite-vec: rápida até ~1 milhão de vetores de 1024 dimensões em CPU *(estimativa; medir na F2)*.
- Trocar o modelo de embeddings exige recalcular `chunks_vec` (job `reembed`); o modelo vai registrado.
- Revisar esta ADR se: > 1 M trechos, busca > 500 ms, ou necessidade de consultas de grafo profundas.
