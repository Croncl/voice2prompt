# voice2prompt

Você fala → faster-whisper transcreve → um LLM (Ollama) organiza → você valida, complementa por voz/texto e salva em TXT.

Roda em Docker (Linux e Windows). O microfone é capturado pelo **navegador**, então não é preciso passar dispositivo de áudio para o container.

> Planejamento (base de conhecimento, processamento assíncrono, ferramentas, escolha do reconhecedor): [`docs/`](docs/README.md), começando por [Visão e escopo](docs/VISAO_E_ESCOPO.md) e [Roadmap](docs/ROADMAP.md).

## Subir

```bash
cp .env.example .env     # ajuste se quiser
docker compose up -d --build
```

Abra http://localhost:8000. Na primeira execução o `ollama-pull` baixa o LLM e o app baixa e carrega o Whisper logo ao iniciar (o estado aparece no topo da página); depois fica em cache nos volumes.

Os TXT aprovados ficam em `./notes/`. A base de conhecimento (falas, áudio, notas e fila de processamento) fica em `./data/`.

## Fluxo

1. **Gravar** → **Parar**: a fala é transcrita na caixa. Corrija o que precisar.
2. **Gerar rascunho**: o LLM monta o texto no formato escolhido. O app lista perguntas se faltar informação. (Para só guardar a fala corrigida, sem gerar rascunho, use **Salvar transcrição**.)
3. Complemente falando ou digitando: o texto novo é incorporado ao rascunho (o rascunho também é editável à mão).
4. Trocar o **Formato** e clicar em **Gerar rascunho** reescreve o rascunho atual (tópicos, prompt, resumido, completo, completo + sugestões).
5. O LLM sugere um **título** (editável), que vira o nome do arquivo. **Aprovar e salvar** grava o TXT; também há Copiar, Baixar e Ouvir (leitura em voz alta pelo navegador).

## Glossário

Nomes próprios, siglas e termos técnicos costumam sair errados na transcrição. Liste-os em `config/glossario.txt` (criado na primeira execução; um termo por linha ou separados por vírgula, `#` comenta) ou na variável `GLOSSARY` do `.env`. O Whisper recebe os termos como dica e o LLM corrige a grafia com eles. Mudanças no arquivo valem na próxima gravação, sem reiniciar.

## Formatos personalizados

Os formatos do seletor vêm de `config/modes.json` (criado na primeira execução com os 5 padrões). Cada item tem `id`, `label` (o nome no seletor) e `instruction` (o que o LLM deve fazer). Edite, remova ou acrescente formatos, por exemplo:

```json
{"id": "email", "label": "E-mail", "instruction": "Escreva um e-mail curto e cordial com o conteúdo."}
```

Recarregue a página para ver a mudança. Se o arquivo tiver erro, o app usa os padrões e avisa no log (`docker compose logs app`).

## Ditado por atalho (KDE)

Para gravar frases enquanto usa a máquina, sem abrir a página: um atalho global liga a gravação, o mesmo atalho para, e a fala é transcrita e salva na base (com o texto numa notificação). Só grava quando você aciona.

```bash
desktop/instalar.sh        # cria os lançadores no menu
```

Depois, em Configurações do Sistema → Teclado → Atalhos → Adicionar novo → Aplicativo, escolha **voice2prompt: ditar** e defina a tecla (ex.: Meta+H). Faça o mesmo com **descartar gravação** se quiser um atalho para jogar fora. Com `wl-clipboard` instalado, o texto também vai para a área de transferência (Ctrl+V). Se o app estiver fora do ar, a gravação fica guardada; `desktop/ditar.sh --pendentes` envia depois. O script usa a porta definida em `PORT` no `.env`.

## Áudio guardado e base de conhecimento

Com `KEEP_AUDIO=1` (padrão), cada gravação fica em `./data/audio/` e o texto (transcrição bruta, o texto corrigido da caixa, nota final) em `./data/knowledge.db`. Isso monta, com o uso, o conjunto de teste e treino do reconhecedor com a sua voz. Com `KEEP_AUDIO=0`, só o texto é guardado. Nada sai da máquina, e `./data` fica fora do Git.

Exportar as falas (WAV 16 kHz + `manifesto.csv`) para avaliação em `lab/`:

```bash
docker compose exec app python -m knowledge.export --out /data/kb/export/$(date +%F)
```

Formato e regras: [docs/avaliacao/DADOS.md](docs/avaliacao/DADOS.md). Uma fala pode ser apagada (com o áudio) por `DELETE /api/utterances/{id}`.

## Modelos

| Variável | Padrão | Observação |
|---|---|---|
| `LLM_MODEL` | `qwen3:8b` | leve. Para o MoE: `hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_XL` (~22 GB de RAM) |
| `WHISPER_MODEL` | `small` | `medium`/`large-v3` melhoram a precisão, mas são mais lentos em CPU |
| `WHISPER_DEVICE` / `WHISPER_COMPUTE` | `auto` / `int8` | com GPU: `cuda` + `float16` |
| `LLM_CTX` | `8192` | suficiente para textos falados |
| `SPEECH_LANGUAGE` | `pt` | idioma falado (`pt`, `en`, … ou `pt-BR`/`pt_BR`, que vira `pt`); com `auto` o Whisper detecta e o LLM responde no idioma detectado |

Ao trocar `LLM_MODEL`, rode `docker compose up -d` de novo para o `ollama-pull` baixar o novo modelo.

## GPU NVIDIA

Instale o `nvidia-container-toolkit` e descomente o bloco `deploy` do serviço `ollama` no `docker-compose.yml`. Para o Whisper na GPU o container `app` também precisa de GPU e de uma imagem base com CUDA; por simplicidade o MVP deixa o Whisper em CPU (o `small` é rápido o bastante).

## Windows

Docker Desktop com WSL2. A RAM do WSL2 é limitada por padrão: para modelos grandes, crie `%UserProfile%\.wslconfig` com

```
[wsl2]
memory=40GB
```

e rode `wsl --shutdown`.

## Usar do celular (preparação para o Android)

A mesma interface web funciona no navegador do celular. Duas condições:

- `BIND=0.0.0.0` no `.env` para expor na rede local;
- o navegador só libera o microfone em **HTTPS** (ou localhost). O caminho mais simples é o Tailscale com `tailscale serve`, que dá HTTPS ao PC.

## Portas

Só o app abre porta, e só em `127.0.0.1` (`PORT`, padrão 8000). O Ollama do Compose não expõe porta, então não conflita com outro Ollama instalado na máquina (11434). Se outro projeto usar a 8000, mude `PORT` no `.env` (ex.: `PORT=8765`) e rode `docker compose up -d`; o atalho de ditado acompanha.

## Privacidade

Tudo roda localmente: áudio, transcrição e LLM não saem da máquina. Por padrão a porta só escuta em `127.0.0.1`.

## Desenvolvimento

```bash
cd app
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest           # testes (não precisam de Ollama nem do Whisper)
.venv/bin/ruff check . ../knowledge     # lint
.venv/bin/ruff format . ../knowledge    # formatação
```

Organização do código em `app/`:

| Arquivo | O quê |
|---|---|
| `main.py` | rotas FastAPI |
| `config.py` | variáveis de ambiente |
| `stt.py` | transcrição (faster-whisper) |
| `prompts.py` | formatos e instruções do LLM |
| `llm.py` | chamada ao Ollama e leitura da resposta |
| `notes.py` | gravação dos TXT |
| `userconf.py` | arquivos editáveis em `config/` (glossário e formatos) |
| `kb.py` | ponte com a base de conhecimento; falhas dela não interrompem a Captura |

Fora de `app/`: `knowledge/` (pacote compartilhado: esquema SQLite, falas e notas, fila, exportação) e `lab/` (avaliação e treino do reconhecedor; não entra na imagem). A imagem é construída a partir da raiz do repositório (`docker compose build app`).

O container roda com o usuário `UID`/`GID` do `.env` (padrão 1000), então os arquivos em `./notes` ficam com o seu usuário como dono.
