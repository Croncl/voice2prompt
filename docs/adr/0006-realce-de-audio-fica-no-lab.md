# 0006 — Realce de áudio e treino ficam em `lab/`, fora do runtime

- **Status:** Aceita
- **Data:** 2026-12-02 (revista no mesmo dia: o laboratório é `lab/` neste repositório, não o projeto anterior)

## Contexto
O plano de 02/12 relata que uma U-Net de realce com mistura fraca (λ = 0,5) ganhou de 6 % a 12 % relativo
só em ruído branco/babble ≤ 10 dB, e que "realce antes de ASR moderno muitas vezes piora o WER". Esse
resultado veio de um projeto anterior com outro foco. Não reaproveitamos código nem medições de lá, só as
**bases de dados públicas** ([DADOS](../avaliacao/DADOS.md)).

Pôr realce no app exigiria PyTorch e o modelo no container, mais latência, e o ganho pode sumir com um
reconhecedor melhor.

## Decisão
- Avaliação e treino moram em `lab/`, neste repositório, com dependências próprias e fora da imagem Docker.
- O app recebe do laboratório só **artefatos já decididos**: nome ou caminho de um modelo STT (CTranslate2
  ou ONNX) e parâmetros de decodificação.
- Realce de áudio só entra se vencer no `test`, contra o reconhecedor escolhido, pelo critério do
  [protocolo](../avaliacao/PROTOCOLO_ASR.md).

## Consequências
- O container `app` continua leve.
- Fluxo: o app guarda (áudio, texto) → `python -m knowledge.export` → `lab/` mede e treina → ADR de decisão → config do app.
