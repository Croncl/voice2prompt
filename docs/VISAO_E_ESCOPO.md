# Visão e escopo

## Em uma frase

Falar ideias e tê-las **transcritas com precisão** (sistema síncrono) e depois **transformadas aos poucos
em conhecimento útil** (sistema assíncrono): resumos, relações entre assuntos, insights e pesquisas com fonte.

## Os dois sistemas (e o laboratório)

| | **Captura** | **Conhecimento** | **Laboratório** |
|---|---|---|---|
| O quê | voz → texto fiel, revisado por você | texto → resumos, ligações, insights, pesquisas | escolher/treinar o reconhecedor |
| Tempo | síncrono, segundos | assíncrono, minutos a horas, em fila | offline, dias |
| Pode errar? | o mínimo possível; você revisa | sim; tudo é rascunho com fonte marcada | é o lugar de errar |
| Onde | `app/` (já existe) | `worker/` + `knowledge/` | `lab/` (fora do runtime; não entra na imagem) |

A fronteira entre eles é o **Registro** ([ARQUITETURA.md](ARQUITETURA.md#registro)): áudio + transcrição bruta +
texto revisado + metadados. A Captura só escreve Registros; o Conhecimento só lê Registros e escreve derivados.
Um nunca bloqueia o outro.

## Avaliação de viabilidade (02/12/2026)

| Parte | Veredito | Por quê |
|---|---|---|
| Comparar reconhecedores prontos | **Viável, fazer já** | custo baixo; não exige treino, só um script de benchmark com bootstrap |
| VAD + hotwords | **Já feito** | está em `app/stt.py`; falta só medir o efeito |
| Guardar áudio + texto revisado | **Viável, fazer já** | é o que gera o conjunto de teste e o de treino com a sua voz |
| Resumo/tags/embeddings em fila | **Viável** | Ollama já está na stack; em CPU leva ~1 min por nota, o que é aceitável fora da hora |
| Base de conhecimento (busca semântica + relações) | **Viável** | SQLite + sqlite-vec + FTS5 aguenta centenas de milhares de trechos numa máquina |
| Ferramentas (busca web, ler URL) com citação | **Viável** | SearxNG local + extração de texto; o LLM de 8B erra, então a saída é rascunho |
| Expor a base via MCP | **Viável e barato** | permite consultar a base pelo Claude Code ou por outro cliente |
| Banco de grafos dedicado / GraphRAG | **Adiar** | custo alto para um LLM de 8B em CPU; ligações em tabela SQLite resolvem 90% ([ADR 0003](adr/0003-armazenamento-sqlite-vetores-fts-arestas.md)) |
| LoRA no decoder (Etapa A), CPU | **Condicional** | só se a Fase 1 mostrar lacuna e houver ≥ 2 h da sua voz revisada |
| LoRA no encoder (Etapa B) | **Viável com a RTX 4050**; em CPU, provavelmente não | ver [ADR 0009](adr/0009-treino-em-gpu-local.md) |
| U-Net antes do ASR no produto | **Não, por ora** | o ganho relatado é pequeno (6–12 % só em ruído forte) e "realce antes de ASR moderno muitas vezes piora o WER"; puxaria PyTorch para o container ([ADR 0006](adr/0006-realce-de-audio-fica-no-lab.md)) |
| "Auto-aprimoramento" | **Só na forma delimitada abaixo** | IA que altera o próprio código ou prompts sem revisão não entra |

## Dentro do escopo

1. Transcrição local em pt-BR com ruído doméstico, com o melhor modelo que caiba no orçamento de RAM.
2. Guardar, com sua permissão, áudio + transcrição bruta + texto revisado de cada gravação.
3. Processamento assíncrono de cada Registro: resumo, palavras-chave, entidades e embeddings.
4. Busca na base (por palavra e por significado) e notas relacionadas, com o motivo da relação.
5. Sínteses periódicas ("o que você pensou esta semana", "temas que voltam", "ideias soltas que se conectam").
6. Pesquisa sob demanda: busca web e leitura de URL, com resposta citando cada fonte.
7. Servidor MCP que expõe a base (buscar, ler, relacionar) para outros clientes.

## Fora do escopo (por enquanto)

- Banco de grafos dedicado (Neo4j etc.) e GraphRAG completo.
- Agentes autônomos em laço longo, sem você pedir.
- Corrigir a transcrição com o LLM (há casos em que o WER aumenta). O LLM só produz texto **derivado**.
- Multiusuário, nuvem, sincronização entre dispositivos.
- Treino de modelos fora de `lab/` (o app só recebe o modelo já escolhido).

## "Auto-aprimoramento": o que significa aqui

Só melhorias **medidas e revisáveis**:

- **Glossário sugerido:** quando você corrige uma palavra na transcrição, o sistema sugere incluí-la no glossário. Você aprova.
- **Dados para o reconhecedor:** os pares (áudio, texto revisado) alimentam o teste e um eventual LoRA em `lab/`.
- **Avaliação dos derivados:** você marca resumos/insights como úteis ou não; isso decide qual versão de prompt fica.
- **Lacunas de conhecimento:** o sistema lista perguntas abertas das suas notas e propõe pesquisas. Você decide quais rodar.

Nada disso troca modelo, prompt ou código sozinho: toda troca passa por um conjunto de teste e por você.

## Restrições

- Tudo local. Áudio e textos não saem da máquina; a busca web envia apenas a consulta.
- Máquina principal: 16 núcleos, 42 GB de RAM, sem GPU. Treino opcional numa segunda máquina com RTX 4050 e 16 GB (ADR 0009). Alvo do produto: **16–20 GB** em uso simultâneo.
- Docker Compose, Linux e Windows (WSL2).
