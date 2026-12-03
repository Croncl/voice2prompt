# lab/ — avaliação e treino do reconhecedor

Fora do runtime: nada daqui entra na imagem Docker ([ADR 0006](../docs/adr/0006-realce-de-audio-fica-no-lab.md)).
Roda na máquina principal (CPU) e na da RTX 4050 ([ADR 0009](../docs/adr/0009-treino-em-gpu-local.md)).

Entradas: manifestos no formato de [DADOS.md](../docs/avaliacao/DADOS.md), vindos de
`python -m knowledge.export` (a sua voz) ou de bases públicas (`LAB_DATASETS=<pasta>`).

Planejado para a F1 ([ROADMAP](../docs/ROADMAP.md#f1--reconhecedor--12-semanas-em-lab)):

| Arquivo | O quê |
|---|---|
| `requirements.txt` | dependências fixadas (separadas das do app) |
| `normalizar.py` | normalização de texto para o WER |
| `benchmark.py` | WER, acerto de termos, falas vazias, RTF, RAM; bootstrap pareado por fala |
| `revisar.py` | ouvir cada fala e confirmar/corrigir a referência |
| `splits.py` | `dev`/`test` por sessão; lista do `test` com SHA-256 |
| `resultados/` | resumos versionados (as transcrições fala a fala ficam fora do Git) |
