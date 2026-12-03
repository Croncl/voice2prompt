# Plano de melhoria (pesquisa de 02/12/2026) — registro original

> **Status:** insumo, não plano oficial. O que foi adotado, adiado ou descartado está em
> [`../ROADMAP.md`](../ROADMAP.md) e nas [ADRs](../adr/). Este arquivo guarda o texto (condensado,
> com todos os números e fontes) para rastrear de onde veio cada decisão. Não editar o bloco abaixo.
>
> **Correções feitas na análise (02/12):**
> - `vad_filter`, `hotwords` e `initial_prompt` **já estão** em `app/stt.py` (glossário). No item 3 da
>   seção 4, o trabalho é *medir* ligado vs. desligado, não implementar.
> - A U-Net e os resultados citados vieram de um projeto anterior, com outro foco. Aqui só se usam as
>   conclusões deste texto e as bases de dados públicas; código e medições são refeitos em `lab/`
>   ([ADR 0006](../adr/0006-realce-de-audio-fica-no-lab.md)).
> - "Parakeet TDT 0.6B v3 pt-BR": o v3 da NVIDIA é multilíngue (foco europeu). A qualidade em pt-BR
>   e a variante TAGARELA ONNX continuam **não verificadas**.

---

```
PLANO DE MELHORIA - VOICE TO PROMPT
Reconhecimento (Whisper/ASR) em PT-BR com ruido + servidor local de IA
Data: 02/12/2026
Premissas: treino SEM GPU (so CPU), tudo local, 42 GB de RAM na maquina,
alvo do projeto final: 16 a 20 GB de RAM. Falas curtas ditadas em PT-BR.

AVISO DE HONESTIDADE
- Nada foi executado. Isto e pesquisa em fontes publicas + o relatorio anterior.
- Numeros externos usam outros dados/ruidos; nao sao comparaveis com a sua tabela.
- Itens marcados [MINHA ESTIMATIVA] nao vem de fonte; valide medindo.
- Itens marcados [NAO VERIFICADO] eu nao consegui confirmar nas buscas.

1. RESUMO: AS 2 MELHORES POSSIBILIDADES

#1  TROCAR/COMPARAR O RECONHECEDOR, SEM TREINAR (fazer primeiro)
    Testar, todos em int8 e em CPU, sem filtro de audio:
      - Whisper small (base atual)
      - Whisper large-v3-turbo
      - Parakeet TDT 0.6B v3 pt-BR (ONNX int8, ~0,67 GB)
    + opcoes de decodificacao do faster-whisper: vad_filter, hotwords /
      initial_prompt com seus termos tecnicos.
    Criterio de troca (proposta): WER cair >= 15% relativo no SEU teste,
    com latencia aceitavel.

#2  AJUSTE FINO LoRA DO WHISPER COM RUIDO, EM CPU
    Evidencia (outro cenario, em GPU): em PT a 0 dB de babble, Whisper small
    foi de 73,4% para 50,2% de WER com ajuste fino com ruido (MuAViC).
    Parte desse ganho e adaptacao de dominio (limpo 17,1% -> 12,8%).

COMPLEMENTO BARATO: manter a U-Net com mistura fraca (0,5 deu 6% a 12%
relativo em branco/babble <= 10 dB). Refinar alpha e peso por confianca
so DEPOIS de escolher o modelo. Realce antes de ASR moderno muitas vezes
piora o WER.

2. BASES PT-BR
- CORAA ASR v1.1: ~290 h espontanea, CC BY-NC-ND 4.0 (github.com/nilc-nlp/CORAA)
- MLS portugues: ~168-284 h, leitura, CC BY 4.0
- Common Voice pt: CC0, horas variam por versao
- CETUC: ~145 h, leitura [licenca NAO VERIFICADA]
- Multilingual TEDx pt: ~164 h [licenca NAO VERIFICADA]
- LaPS BM: ja aberto; compartilha frases com CETUC; nao usar para decidir.
- Mistura para LoRA: CORAA + Common Voice + parte de MLS; 20-50 h;
  ruido -5 a 20 dB com ~25% limpo. O MAIS IMPORTANTE: 2-5 h das suas
  proprias gravacoes; separar 100-200 prompts como TESTE FINAL.

3. LoRA SO EM CPU
- Etapa A: encoder congelado, saidas do encoder em cache, LoRA (q,v; r16,
  a32) so no decoder. Corrige vocabulario/estilo, pouco a robustez acustica.
- Etapa B: LoRA no encoder tambem. Lento em CPU. Cronometrar 50 passos e
  extrapolar antes; se > 2-3 dias, reduzir. Early stopping; risco de
  alucinacao/repeticao.
- Pos-treino: fundir, ct2-transformers-converter int8, medir no faster-whisper.
- Plano B: treinar uma vez em GPU gratuita (Colab/Kaggle).

4. EXPERIMENTOS (ordem)
 1. Teste novo: 100-200 prompts reais com ruido, transcritos a mao. Congelar.
 2. Modelos prontos: small, large-v3-turbo, Parakeet. WER, termos, tempo, RAM.
 3. Decodificacao: vad_filter e hotwords, um por vez.
 4. LoRA A; se nao bastar, B.
 5. Mistura da U-Net no modelo escolhido.
 6. Decisao: finalistas uma vez no teste novo, bootstrap pareado.

5. SERVIDOR LOCAL
Audio -> ASR -> transcricao bruta (SEMPRE guardada) -> SQLite + embeddings
-> fila -> LLM local -> resultados com fontes.
- API FastAPI + fila simples; ASR int8; LLM llama.cpp/Ollama Q4_K_M
  (Qwen3 8B ~7 GB, 2-4 tok/s em CPU segundo fonte secundaria).
- Embeddings bge-m3 ou similar + sqlite-vec ou Chroma.
- Pesquisa web: SearxNG + extracao de texto; LLM resume so o recuperado e cita URL.
- RAM: ASR 1-2 + LLM ~7 (+1-2) + emb 1-2 + resto 2-3 = ~13-16 GB.
- Qualidade: responder so com trechos recuperados, marcar "com fonte" /
  "sem fonte", guardar transcricao bruta, nao confiar em correcao por LLM.

6. FASES
F0 teste novo + baseline; F1 modelos prontos; F2 servidor minimo;
F3 LoRA; F4 embeddings/relacoes/web; F5 mistura U-Net.

7. FONTES
CORAA arxiv 2110.15731; arxiv 2207.14418; arxiv 2210.07852; AWS ML Blog
(LoRA Whisper); MuAViC/mWhisper-Flamingo; Parakeet TDT 0.6B v3; Engadget;
HF community article (2026); PromptQuorum.
```

(Texto condensado sem perda das informações e números; a versão integral está na conversa de 02/12.)
