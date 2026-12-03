# 0009 — Treino na RTX 4050 local; ModelScope só com bases públicas

- **Status:** Aceita
- **Data:** 2026-12-02

## Contexto
O plano previa LoRA em CPU e considerava a Etapa B (LoRA também no encoder, a que mais ajuda com ruído)
provavelmente inviável: não há medição pública de LoRA do Whisper em CPU. Há agora duas opções de GPU:
- uma segunda máquina local: RTX 4050, i5 de 13ª geração, 16 GB DDR5, Debian 13;
- ModelScope, com cota de GPU gratuita (tempo e modelo de GPU **não verificados**).

## Decisão
- **Treino com a sua voz: só na RTX 4050.** Os áudios pessoais não saem de casa.
- **ModelScope: só com bases públicas** (CORAA, Common Voice, MLS), por exemplo para um pré-ajuste com
  ruído, cujo adaptador depois é refinado localmente com a sua voz. Respeitar as licenças (CORAA é NC-ND).
- A inferência continua em CPU na máquina principal (CTranslate2 int8).

## Estimativas (medir antes de confiar)
- A RTX 4050 de notebook tem 6 GB de VRAM. LoRA no Whisper `small` (244 M parâmetros) em fp16 cabe com folga.
  No `large-v3-turbo` (809 M), pesos em fp16 ocupam ~1,6 GB; com *gradient checkpointing* e lote pequeno,
  deve caber em 6 GB. *[estimativa]*
- 16 GB de RAM bastam se o áudio for lido em fluxo (sem carregar a base inteira na memória).
- Regra do plano mantida: cronometrar ~50 passos e extrapolar antes de qualquer corrida longa.

## Consequências
- A Etapa B passa de "provavelmente inviável" para "viável", e o atalho da Etapa A (encoder em cache) deixa
  de ser obrigatório.
- `lab/` precisa rodar nas duas máquinas: requisitos fixados e caminhos dos dados por variável de ambiente.
