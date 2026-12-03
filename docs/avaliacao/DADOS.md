# Dados para avaliação e treino do reconhecedor

## 1. A sua voz (principal)

Gerada pelo próprio app (F0, [ADR 0002](../adr/0002-guardar-audio-e-texto-revisado.md)). Com `KEEP_AUDIO=1`,
cada gravação fica em `data/audio/AAAA/MM/<id>.<ext>`, e o texto em `data/knowledge.db` (tabela `utterances`).

Exportar (com o app rodando):

```bash
docker compose exec app python -m knowledge.export --out /data/kb/export/$(date +%F)
# resultado em ./data/export/AAAA-MM-DD/  (wav/ + manifesto.csv)
```

Só entram falas com áudio e `keep_for_training = 1` (`--todas` inclui as outras).

### Formato do `manifesto.csv`

| Coluna | Conteúdo |
|---|---|
| `id` | `voice2prompt/<ULID>` |
| `dataset`, `speaker` | `voice2prompt`, `eu` |
| `split` | vazio; preenchido em `lab/` (por sessão) |
| `wav` | caminho relativo, WAV PCM 16 bits, 16 kHz, mono |
| `texto` | melhor referência disponível: a editada, se houver; senão a bruta |
| `texto_bruto` | saída original do STT |
| `ref_status` | `editado` ou `bruto` (bruto = ninguém conferiu) |
| `sessao` | nota a que a fala pertence (ou a data), para separar `dev`/`test` |
| `origem` | `app` (página web) ou `desktop` (atalho global, sempre `bruto`) |
| `dur_s`, `sr_orig` | duração e taxa original |
| `stt_model`, `stt_seconds` | modelo que transcreveu e tempo gasto |

As mesmas colunas (`id, dataset, split, speaker, wav, texto, dur_s, sr_orig`) servem para as bases públicas,
para que `lab/` leia tudo do mesmo jeito.

## 2. Bases públicas (podem ser reaproveitadas)

Cópias já baixadas ou preparadas em outros projetos podem ser usadas, apontando o caminho por variável
de ambiente em `lab/` (ex.: `LAB_DATASETS=/mnt/dados/...`). Não se importa código de outros projetos.

| Base | Tipo | Tamanho (aprox.) | Licença | Uso sugerido |
|---|---|---|---|---|
| CORAA ASR v1.1 | fala espontânea | ~290 h (inclui ~4,7 h de PT-PT) | CC BY-NC-ND 4.0 | treino; a mais parecida com ditado |
| Common Voice pt | frases lidas, muitas vozes | varia por versão | CC0 | treino (variedade de microfones) |
| MLS português | audiolivros | ~168–284 h | CC BY 4.0 | treino (parcial) |
| CETUC | leitura limpa | ~145 h | *não verificada* | treino; **fora** dos conjuntos de teste |
| LaPS BM | leitura | pequeno | — | **não usar para decidir** (frases em comum com o CETUC) |

Licenças "NC-ND": uso pessoal local tende a ser aceitável; distribuir um modelo treinado com elas pode não
ser. Não é aconselhamento jurídico.

## Regras

- Falas do `test` nunca entram em treino. A lista do `test` é versionada com hash.
- Ruído para treino: branco, marrom, babble e ruídos reais (ventilador, TV), SNR de −5 a 20 dB, mantendo
  ~25 % do áudio limpo.
- `data/` está fora do Git. Áudio da sua voz não vai para serviços externos ([ADR 0009](../adr/0009-treino-em-gpu-local.md)).
