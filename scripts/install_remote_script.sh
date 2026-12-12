#!/usr/bin/env bash
# Instala/actualiza el Remote Script AbletonMCP (v1.9.0 + extensión LiveRig)
# en la User Library de Ableton. Respalda la versión anterior antes de copiar.
#
# Uso:  ./scripts/install_remote_script.sh ["/ruta/a/User Library"]
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO/remote_script/AbletonMCP"
LIB="${1:-$HOME/Music/Ableton/User Library}"

if [ ! -d "$LIB" ]; then
  echo "No encuentro la User Library en: $LIB"
  echo "Mírala en Ableton: Preferences > Library > Location of User Library, y pásala como argumento."
  exit 1
fi

DEST_DIR="$LIB/Remote Scripts"
DEST="$DEST_DIR/AbletonMCP"
mkdir -p "$DEST_DIR"

if [ -d "$DEST" ]; then
  BACKUP="$REPO/backups/remote_script_$(date +%Y%m%d_%H%M%S)"
  mkdir -p "$BACKUP"
  cp -R "$DEST" "$BACKUP/"
  OLD=$(grep -m1 '^SCRIPT_VERSION' "$DEST"/*.py 2>/dev/null | head -1 || true)
  echo "Versión anterior respaldada en $BACKUP  (${OLD:-versión desconocida})"
  rm -rf "$DEST"
fi

mkdir -p "$DEST"
cp "$SRC"/*.py "$SRC/LICENSE.upstream" "$DEST/"
echo "Instalado en: $DEST"

# Copias viejas en la carpeta legacy confunden a Live: avisar.
for legacy in "$HOME/Library/Preferences/Ableton"/Live*/"User Remote Scripts"/AbletonMCP; do
  [ -d "$legacy" ] && echo "AVISO: hay una copia vieja en '$legacy'. Bórrala para que Live no cargue esa."
done
for app in /Applications/Ableton\ Live\ 11*.app; do
  old="$app/Contents/App-Resources/MIDI Remote Scripts/AbletonMCP"
  [ -d "$old" ] && echo "AVISO: hay una copia vieja dentro de la app: '$old'. Bórrala."
done

cat <<MSG

Listo. Ahora:
  1. Reinicia Ableton Live 11.
  2. Preferences > Link, Tempo & MIDI > Control Surface: AbletonMCP (Input/Output: None).
  3. Asegúrate de que el servidor MCP sea el actual (espera el script v1.9.0):
       uvx --refresh ableton-mcp   (o 'git pull' si lo corres desde ~/.ableton-mcp)
  4. Prueba:  python3 scripts/check_ableton.py
MSG
