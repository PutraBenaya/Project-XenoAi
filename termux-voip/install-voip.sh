#!/usr/bin/env bash
set -euo pipefail
umask 077
# Run in Termux with the existing backend and WhatsApp bridge stopped.
if [[ -n "${XENO_DIR:-}" ]]; then
  cd "$XENO_DIR"
elif [[ ! -f .env.termux || ! -f webhook_xeno.py ]]; then
  matches=()
  for dir in "$HOME"/{XenoverseAI,xenoai,XenoAi,Project-XenoAi}; do
    if [[ -f "$dir/.env.termux" && -f "$dir/webhook_xeno.py" ]]; then
      matches+=("$dir")
    fi
  done
  if (( ${#matches[@]} != 1 )); then
    echo "Masuk ke folder backend yang berisi .env.termux lalu jalankan bash ~/xeno1931.sh"
    exit 1
  fi
  cd "${matches[0]}"
fi
for file in .env.termux webhook_xeno.py start_termux.sh; do
  [[ -f "$file" ]] || { echo "File $file tidak ada. Periksa folder dan versi V1.9.3.1."; exit 1; }
done
echo "Folder XenoverseAI: $PWD"
if [[ "$(uname -m)" != aarch64 ]]; then
  echo "Paket Termux memerlukan Android ARM64."
  exit 1
fi
if ! command -v node >/dev/null; then pkg install -y nodejs-lts; fi
if ! command -v npm >/dev/null; then pkg install -y npm; fi
if ! command -v ffmpeg >/dev/null; then pkg install -y ffmpeg; fi
if ! command -v sha256sum >/dev/null; then pkg install -y coreutils; fi
node -e 'if(process.platform !== "android" || process.arch !== "arm64" || !process.features.require_module) {console.error("Gunakan Termux ARM64 dengan Node.js LTS terbaru."); process.exit(1)}'
python -c 'import flask, requests' || { echo "Jalankan python -m pip install -r requirements.txt"; exit 1; }
stage=$(mktemp -d "$PWD/.voip-stage-XXXXXXXX")
trap 'if [[ -d "$stage" ]]; then python -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "$stage"; fi' EXIT
curl -fsSL https://github.com/PutraBenaya/Project-XenoAi/releases/download/v1.9.3.1/xeno-1931.zip -o "$stage/voip.zip"
(
  cd "$stage"
  echo '92b2f30e5898f723d03921efbdcee97188d0e9e705b0f495c3832a93d3362070  voip.zip' | sha256sum -c -
  python -m zipfile -e voip.zip .
  npm ci --include=optional --no-audit --no-fund
  node -e 'require("node-datachannel");require("baileys");require("baileys-voip")'
)
if ! python -c 'import socket; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(("127.0.0.1",5000))' 2>/dev/null; then
  echo "Hentikan backend lama dengan Ctrl+C sebelum pairing."
  exit 1
fi
python "$stage/pair.py"
bash "$stage/start.sh" --check
if [[ -e .xeno-voip ]]; then
  backup=$(mktemp -d "$PWD/.voip-backup-XXXXXXXX")
  mv .xeno-voip "$backup/previous"
fi
if ! mv "$stage" .xeno-voip; then
  if [[ -n "${backup:-}" ]]; then mv "$backup/previous" .xeno-voip; fi
  exit 1
fi
echo "Aktifkan Tailscale. Tunggu Xeno role phone standby (VM aktif)."
echo "Untuk menyalakan lagi dari $PWD jalankan bash .xeno-voip/start.sh"
exec bash .xeno-voip/start.sh
