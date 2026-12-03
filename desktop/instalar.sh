#!/usr/bin/env bash
# Cria os lançadores do ditado no menu do KDE. Depois, em Configurações do Sistema → Atalhos →
# "Adicionar novo" → "Aplicativo", escolha "voice2prompt: ditar" e defina a tecla (ex.: Meta+H).
set -eu
DIR="$(cd "$(dirname "$0")" && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS"
mk() {  # mk <arquivo> <nome> <argumentos>
  cat >"$APPS/$1" <<DESK
[Desktop Entry]
Type=Application
Name=$2
Exec="$DIR/ditar.sh" $3
Icon=audio-input-microphone
NoDisplay=false
Categories=Utility;
DESK
}
mk voice2prompt-ditar.desktop "voice2prompt: ditar" ""
mk voice2prompt-descartar.desktop "voice2prompt: descartar gravação" "--descartar"
mk voice2prompt-pendentes.desktop "voice2prompt: enviar pendentes" "--pendentes"
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
echo "Lançadores criados em $APPS."
echo "Agora: Configurações do Sistema → Teclado → Atalhos → Adicionar novo → Aplicativo → 'voice2prompt: ditar'."
command -v wl-copy >/dev/null || echo "Opcional: sudo apt install wl-clipboard  (copia o texto para a área de transferência)"
