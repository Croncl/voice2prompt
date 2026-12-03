# Protocolo de avaliação do reconhecedor

Regras para decidir troca de modelo, de decodificação ou adoção de LoRA. As medições rodam em `lab/`;
os dados estão descritos em [DADOS.md](DADOS.md).

## Conjuntos

| Conjunto | Tamanho | Uso | Regra |
|---|---|---|---|
| `dev` | ~100–150 falas | escolher parâmetros, early stopping, estimar o IC | pode abrir à vontade |
| `test` | 150–300 falas (ver "Tamanho") | **uma** execução por finalista, na decisão | congelado; lista de arquivos + SHA-256 versionada |
| `train` | o resto das falas com `keep_for_training` | LoRA (F5) | nunca contém falas de `dev`/`test` |
| bases públicas | ver DADOS | treino e checagem de regressão | **não** decidem sozinhas (não são o seu uso) |

## Como montar o `test`

- Ditado real: o tipo de fala que você usa no app (ideias, tarefas, termos técnicos).
- Condições: ~40 % quarto silencioso, ~30 % ventilador/ar, ~20 % TV ou vozes ao fundo, ~10 % celular a distância.
- Referência conferida **ouvindo o áudio**. O `texto` exportado (editado ou bruto) é só o ponto de partida:
  com "organizar ao terminar" ligado, ele não passou por revisão.
- Separar por **sessão** (coluna `sessao`), não por fala, para que o mesmo dia não caia em `dev` e em `test`.

## Métricas

- **WER** depois de normalizar os dois lados igualmente: minúsculas, sem pontuação, números por extenso
  (o Whisper escreve "26 mil", a referência pode dizer "vinte e seis mil": sem normalizar, isso conta como erro).
- **Acerto de termos:** % dos termos do glossário presentes na referência que saíram corretos.
- **Falas vazias:** quantas voltam sem texto.
- **RTF:** segundos de processamento por segundo de áudio, mediana e p95 (o app já grava `stt_seconds` e `duration_s`).
- **RAM:** pico do processo.
- **IC 95 %** da diferença por **bootstrap pareado por fala** (reamostrar falas, não palavras; mesmas falas nos dois sistemas).
- Medir com `temperature=0` (sem *fallback*), para o resultado não variar entre execuções.

## Critério de troca

### O que diz a literatura

Não há um limiar universal ("troque a partir de X %"). A prática estabelecida é testar se a diferença é
**estatisticamente distinguível** do acaso no mesmo conjunto:

- Gillick & Cox (1989), *Some statistical issues in the comparison of speech recognition algorithms*:
  teste pareado por segmento (MAPSSWE), o usado pelo `sc_stats` do NIST.
- Bisani & Ney (2004), *Bootstrap estimates for confidence intervals in ASR performance evaluation*:
  IC por bootstrap pareado, que é o que usamos.

O quanto dá para detectar depende de **três coisas**: número de palavras no `test`, nível de WER e quanto
os erros dos dois sistemas coincidem.

### Quanto o tamanho do teste permite ver *[estimativa; conferir no `dev`]*

Hipótese: falas de ~15 palavras, WER ~10 %, cerca de metade dos erros em comum aos dois sistemas e
correlação dentro da fala (que alarga o IC em ~1,5×).

Conta: com cada sistema errando 10 % e metade dos erros em comum, as palavras em que eles discordam
são ~10 %. Meia largura ≈ 1,96 × 1,5 × √(0,10 / palavras).

| Falas no `test` | Palavras | Meia largura do IC 95 % da diferença | Menor ganho detectável (WER 10 %) |
|---|---|---|---|
| 150 | ~2.250 | ~2,0 pontos | **~20 % relativo** |
| 300 | ~4.500 | ~1,4 ponto | ~14 % relativo |
| 600 | ~9.000 | ~1,0 ponto | ~10 % relativo |
| ~2.300 | ~35.000 | ~0,5 ponto | ~5 % relativo |

A largura cai com a raiz quadrada do tamanho: para dividir o IC por 2, é preciso 4× mais falas. Se os
dois sistemas errarem mais nas mesmas palavras, o IC fica mais estreito. Por isso vale medir no `dev`.

### Proposta

Os seus **5 %** fazem sentido como *ganho mínimo que importa*, mas um `test` de 150–300 falas só
confirma ganhos de ~15–20 %. Uma diferença desse tamanho fica dentro do ruído da medição. Por isso a regra tem
duas partes:

1. **Ganho real:** o IC 95 % da diferença de WER não cruza zero **e** a melhora é ≥ 5 % relativo.
2. **Custo:** RTF ≤ 1,5× o atual, RAM dentro do orçamento ([ARQUITETURA](../ARQUITETURA.md)) e acerto de termos sem piora.

Se a diferença não for distinguível, fica o **mais barato** (mais rápido, menos RAM).

Antes de congelar o `test`: medir no `dev` a largura real do IC entre `small` e o candidato. Se o ganho
esperado for menor que essa largura, aumentar o `test` para 300 falas ou mais. A gravação contínua da
F0 torna isso barato.

## Registro

Cada decisão vira uma ADR com: modelos comparados, parâmetros, tabela de métricas com IC, tamanho do
`test` e o commit de `lab/` que produziu os números.
