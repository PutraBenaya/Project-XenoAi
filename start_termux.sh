#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Muat konfigurasi lokal jika ada (aman meskipun diedit di Windows CRLF)
if [ -f ".env.termux" ]; then
  tmp_env="$(mktemp)"
  tr -d '\r' < ".env.termux" > "$tmp_env"
  set -a
  # shellcheck disable=SC1090
  . "$tmp_env"
  set +a
  rm -f "$tmp_env"
fi

export XENO_AI_PROVIDER="${XENO_AI_PROVIDER:-gemini}"
export XENO_PORT="${XENO_PORT:-5000}"

if command -v termux-wake-lock >/dev/null 2>&1; then
  termux-wake-lock
  trap 'termux-wake-unlock >/dev/null 2>&1 || true' EXIT
fi

echo "Menjalankan XenoverseAI (provider: $XENO_AI_PROVIDER, port: $XENO_PORT)..."
echo "Buka http://127.0.0.1:$XENO_PORT di browser HP."
python webhook_xeno.py
