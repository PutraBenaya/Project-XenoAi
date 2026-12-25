#!/usr/bin/env bash
set -euo pipefail
umask 077
bridge=$(cd "$(dirname "$0")" && pwd)
cd "$bridge/.."
[[ -f .env.termux && -f webhook_xeno.py ]] || { echo "Folder backend tidak ditemukan."; exit 1; }
set -a
source <(tr -d '\r' < .env.termux)
set +a
export XENO_AI_PROVIDER="${XENO_AI_PROVIDER:-gemini}"
if [[ "$XENO_AI_PROVIDER" != gemini || -z "${XENO_AI_API_KEY:-${GEMINI_API_KEY:-}}" || "${XENO_AI_API_KEY:-}" == isi-api-key-kamu ]]; then
  echo "Isi provider Gemini dan kunci Gemini di .env.termux untuk panggilan."
  exit 1
fi
if [[ "${XENO_PORT:-5000}" != 5000 ]]; then
  echo "Bridge memerlukan XENO_PORT=5000 di .env.termux."
  exit 1
fi
export XENO_WA_BRIDGE_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(32))')"
[[ -n "$XENO_WA_BRIDGE_TOKEN" ]] || exit 1
if [[ "${1:-}" != --check && "${XENO_ROLE:-}" == phone && -z "${XENO_PAIR_KEY:-}" ]]; then
  echo "Kode pasangan belum tersedia."
  exit 1
fi
exec python "$bridge/supervise.py" "$@"
