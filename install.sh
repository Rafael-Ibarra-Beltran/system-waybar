#!/bin/sh
# Instala o actualiza el módulo de Waybar para el usuario actual.
set -e
cd "$(dirname "$0")"
dest="${XDG_DATA_HOME:-$HOME/.local/share}/system-waybar"
install -Dm755 -t "$dest" src/system-waybar src/system-popup
install -Dm644 -t "$dest" src/system_stats.py
echo "Instalado en $dest."
echo "Si es la primera vez, añade el módulo a la config de Waybar (ver waybar/config.jsonc)."
echo "Si ya estaba en la barra, recarga Waybar: pkill -x -SIGUSR2 waybar"
