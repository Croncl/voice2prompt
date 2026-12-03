#!/usr/bin/env bash
# Ditado por atalho global: 1º toque começa a gravar, 2º para, transcreve e salva na base do voice2prompt.
#
#   ditar.sh              alterna gravar/parar
#   ditar.sh --descartar  para e joga fora a gravação em andamento
#   ditar.sh --pendentes  reenvia gravações que ficaram guardadas porque o app estava fora do ar
#
# Só grava quando você aciona. O texto aparece numa notificação e, se houver wl-copy, vai para a área de
# transferência. Precisa do app rodando (docker compose up -d). A porta vem do PORT do .env; V2P_URL sobrepõe.
set -u

# Porta: a mesma do .env do projeto (PORT=...), para não configurar em dois lugares.
ENV_FILE="$(cd "$(dirname "$0")/.." && pwd)/.env"
PORT="$(sed -n 's/^PORT=\([0-9]\+\).*/\1/p' "$ENV_FILE" 2>/dev/null | tail -1)"
URL="${V2P_URL:-http://127.0.0.1:${PORT:-8000}}"
RUN="${XDG_RUNTIME_DIR:-/tmp}/voice2prompt-ditar"
SPOOL="${XDG_DATA_HOME:-$HOME/.local/share}/voice2prompt/pendentes"
PIDF="$RUN/pid"
WAV="$RUN/gravando.wav"
NID="$RUN/notif"
mkdir -p "$RUN" "$SPOOL"

notify() {  # notify <título> <texto> [ms]: reaproveita a mesma notificação
  local args=(-a voice2prompt -t "${3:-4000}" -p)
  [ -s "$NID" ] && args+=(-r "$(cat "$NID")")
  notify-send "${args[@]}" "$1" "${2:-}" >"$NID.tmp" 2>/dev/null && mv "$NID.tmp" "$NID"
}

gravando() { [ -s "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; }

parar_gravacao() {
  local pid; pid="$(cat "$PIDF")"
  kill -INT "$pid" 2>/dev/null
  for _ in $(seq 50); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
  rm -f "$PIDF"
}

# enviar <wav>: transcreve e salva. 0 = ok; 1 = app fora do ar (o arquivo fica no spool); 2 = sem fala
enviar() {
  local f="$1" resp text
  resp="$(curl -sS --max-time 300 -F "audio=@$f;type=audio/wav" -F source=desktop "$URL/api/transcribe" 2>/dev/null)" \
    || return 1
  text="$(jq -er '.text // empty' <<<"$resp" 2>/dev/null)" || {
    jq -e '.detail' <<<"$resp" >/dev/null 2>&1 && { notify "voice2prompt: erro" "$(jq -r '.detail' <<<"$resp")" 8000; }
    return 2
  }
  command -v wl-copy >/dev/null && printf '%s' "$text" | wl-copy
  notify "Salvo" "$text" 8000
  return 0
}

case "${1:-}" in
  --descartar)
    if gravando; then parar_gravacao; rm -f "$WAV"; notify "Gravação descartada" "" 2000; fi
    exit 0 ;;
  --pendentes)
    n=0; for f in "$SPOOL"/*.wav; do
      [ -e "$f" ] || continue
      enviar "$f"; rc=$?
      [ $rc -eq 1 ] && { notify "voice2prompt fora do ar" "Pendentes continuam em $SPOOL" 6000; exit 1; }
      rm -f "$f"; n=$((n + 1))
    done
    notify "Pendentes enviados" "$n gravação(ões)" 4000
    exit 0 ;;
esac

if gravando; then
  parar_gravacao
  [ -s "$WAV" ] || { notify "Nada gravado" "" 2000; exit 0; }
  notify "Transcrevendo…" "" 60000
  enviar "$WAV"; rc=$?
  case $rc in
    0) rm -f "$WAV" ;;
    1) mv "$WAV" "$SPOOL/$(date +%Y%m%d_%H%M%S).wav"
       notify "voice2prompt fora do ar" "Gravação guardada. Depois rode: ditar.sh --pendentes" 8000 ;;
    2) rm -f "$WAV"; notify "Não ouvi nada" "" 3000 ;;
  esac
else
  rm -f "$WAV"
  # 16 kHz mono: é o que o Whisper usa; arquivo pequeno (~2 MB por minuto).
  pw-record --rate 16000 --channels 1 --format s16 "$WAV" &
  echo $! >"$PIDF"
  notify "● Gravando" "Atalho de novo para parar" 600000
fi
